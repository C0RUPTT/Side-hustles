#!/usr/bin/env python3
"""Check, fix, review and finish accessible PDFs with free tools.

    python pdf_fixer.py check  FILE_OR_FOLDER...
    python pdf_fixer.py fix    FILE.pdf --title "Water Rates 2026" [--retag]
    python pdf_fixer.py draft  FILE.pdf                    # suggests a layout to correct
    python pdf_fixer.py fix    FILE.pdf --title "..." --layout layout.json   # see layout.py
    python pdf_fixer.py review FILE_fixed.pdf              # makes a page to open in a browser
    python pdf_fixer.py apply  FILE_fixed.pdf decisions.json

Needs Java. Scanned pages also need Tesseract and Ghostscript.
"""
import re
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

import pikepdf
import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c
from pikepdf import Array, Dictionary, Name, String
from PIL import ImageChops

import draft
import fonts
import layout
import review
import tags

VERA_VERSION = "1.28.2"
VERA_URL = ("https://repo1.maven.org/maven2/org/verapdf/apps/greenfield-apps/"
            f"{VERA_VERSION}/greenfield-apps-{VERA_VERSION}.jar")
VERA_JAR = Path.home() / ".cache" / "pdf-fixer" / f"verapdf-{VERA_VERSION}.jar"
DOTS = re.compile(r"\s*(?:\.\s?){4,}")  # the dots between a name and its number
LABEL_RULE = "5"  # "file says it is PDF/UA": only added after a person reviews it
UA = "http://www.aiim.org/pdfua/ns/id/"


def vera_jar():
    if not VERA_JAR.exists():
        VERA_JAR.parent.mkdir(parents=True, exist_ok=True)
        part = VERA_JAR.with_suffix(".part")
        urllib.request.urlretrieve(VERA_URL, part)
        part.replace(VERA_JAR)
    return VERA_JAR


def failed_rules(path):
    """PDF/UA-1 rules the file breaks, as [(clause, times, description)]."""
    run = subprocess.run(
        ["java", "-cp", str(vera_jar()), "org.verapdf.apps.GreenfieldCliWrapper",
         "-f", "ua1", "--format", "xml", str(Path(path).resolve())],
        capture_output=True, text=True, timeout=600)
    try:
        root = ET.fromstring(run.stdout)
    except ET.ParseError:
        raise RuntimeError(f"veraPDF gave no report: {run.stderr[-300:]}")
    if root.find(".//validationReport") is None:
        raise RuntimeError("veraPDF could not read this file")
    return [(r.get("clause"), int(r.get("failedChecks", 0)),
             " ".join((r.findtext("description") or "").split()))
            for r in root.iter("rule") if r.get("status") == "failed"]


def scanned_pages(path):
    """Page numbers that show a picture but contain almost no real text."""
    found = []
    doc = pdfium.PdfDocument(path)
    for n, page in enumerate(doc, 1):
        if len(page.get_textpage().get_text_bounded().strip()) < 10 and any(
                True for _ in page.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE])):
            found.append(n)
    doc.close()
    return found


def document_words(path):
    doc = pdfium.PdfDocument(path)
    text = " ".join(p.get_textpage().get_text_bounded() for p in doc)
    doc.close()
    return review.page_words(text)


def form_fields(pdf):
    """Every field in page order. Some files don't list all of them in the form itself."""
    out, seen = [], set()
    for page in pdf.pages:
        for a in page.obj.get("/Annots", []):
            if a.get("/Subtype") != Name.Widget:
                continue
            while "/T" not in a and "/Parent" in a:  # radio buttons share one field
                a = a.Parent
            if a.objgen not in seen:
                seen.add(a.objgen)
                out.append(a)
    return out


def human_problems(path):
    """Problems the official checker misses or can be fooled about."""
    out = []
    scans = scanned_pages(path)
    if scans:
        out.append(f"{len(scans)} scanned page(s) with no real text: {scans[:10]}")
    with pikepdf.open(path) as pdf:
        elems = tags.elements(pdf)
        if not elems:
            return out + ["not tagged at all"]
        c = Counter(tags.kind(e) for e in elems)
        bad = sum(tags.kind(e) == "Figure" and "/ActualText" not in e
                  and tags.is_junk_alt(e.get("/Alt")) for e in elems)
        if bad:
            out.append(f"{bad} of {c['Figure']} images have no useful description")
        if len(pdf.pages) >= 3 and not any(c[h] for h in tags.HEADINGS + ("H",)):
            out.append("no headings in a document of 3+ pages")
        plain = sum(tags.kind(e) == "Table" and not any(
            tags.kind(x) == "TH" for r in tags.table_rows(e) for x in r) for e in elems)
        if plain:
            out.append(f"{plain} of {c['Table']} tables have no header cells")
        unnamed = sum("/TU" not in f for f in form_fields(pdf))
        if unnamed:
            out.append(f"{unnamed} form fields have no label")
        fields = form_fields(pdf)
        words = document_words(path) if fields else ()
        glued = sum(review.is_glued(f.get("/TU"), words) for f in fields)
        if glued:
            out.append(f"{glued} form field labels have no spaces between words")
        loose = sum(a.get("/Subtype") == Name.Link and "/StructParent" not in a
                    for p in pdf.pages for a in p.obj.get("/Annots", []))
        if loose:
            out.append(f"{loose} links are not in the tag tree")
    glued = sum(i["glued"] for i in review.collect(path))
    if glued:
        out.append(f"{glued} places where words run together when read aloud")
    messy = review.jumbled(path)
    if messy:
        out.append(f"page(s) {messy[:15]} look jumbled: separate blocks of text are mixed together. "
                   "Check them in review; use --layout if they read badly")
    return out


def check(path):
    rules, human = failed_rules(path), human_problems(path)
    real = [r for r in rules if r[0] != LABEL_RULE]
    print(f"\n{path}: {len(real)} rules failed, {len(human)} other problems")
    for clause, count, text in real:
        print(f"  rule  [{clause}] x{count}: {text[:130]}")
    for h in human:
        print(f"  other {h}")
    if any("marked as Artifact or tagged" in r[2] for r in real):
        print("  tip   some text is missing from the tags; compare with --retag")
    return rules, human


def same_look(a, b, allow=0.0001):
    """Raise if any page of b looks different from a, or says something different."""
    da, db = pdfium.PdfDocument(a), pdfium.PdfDocument(b)
    try:
        if len(da) != len(db):
            raise RuntimeError("page count changed")
        for n, (pa, pb) in enumerate(zip(da, db), 1):
            ia, ib = (p.render(scale=0.7).to_pil().convert("L") for p in (pa, pb))
            if ia.size != ib.size:
                raise RuntimeError(f"page {n} changed size")
            # Rounding can shift edge pixels a little; count only clearly visible changes.
            changed = sum(ImageChops.difference(ia, ib).histogram()[48:])
            if changed > ia.width * ia.height * allow:
                raise RuntimeError(f"page {n} looks different after the fix ({changed} pixels)")
            ta, tb = ("".join(p.get_textpage().get_text_bounded().split()) for p in (pa, pb))
            if ta != tb:  # spacing is guessed by the reader, so it is ignored
                raise RuntimeError(f"text on page {n} changed after the fix")
    finally:
        da.close()
        db.close()


def save_checked(pdf, target, original, allow=0.0001):
    """Save, but only keep the result if it still looks like the original."""
    part = target.with_suffix(".part")
    pdf.save(part)
    try:
        same_look(original, part, allow)
        part.replace(target)
    finally:
        part.unlink(missing_ok=True)


def ocr(path, out):
    missing = [t for t in ("tesseract", "gs") if not shutil.which(t)]
    if missing:
        raise RuntimeError(f"has scanned pages; install {' and '.join(missing)} first (free)")
    subprocess.run([sys.executable, "-m", "ocrmypdf", "--mode", "skip", "--output-type", "pdf",
                    "--optimize", "0", "-q", str(path), str(out)], check=True, timeout=1800)


def repair(pdf, title, lang):
    """Fixes that are safe to make without a person deciding anything."""
    root, done = pdf.Root, Counter()
    root.Lang = String(lang)
    if "/ViewerPreferences" not in root:
        root.ViewerPreferences = pikepdf.Dictionary()
    root.ViewerPreferences.DisplayDocTitle = True
    with pdf.open_metadata() as meta:
        meta["dc:title"] = title
        meta["dc:language"] = [lang]
    for obj in pdf.objects:  # an optional list that is often wrong; without it files are valid
        if isinstance(obj, pikepdf.Dictionary) and obj.get("/Type") == Name.FontDescriptor \
                and "/CIDSet" in obj:
            del obj["/CIDSet"]
            done["font lists removed"] += 1
    for page in pdf.pages:
        for a in page.obj.get("/Annots", []):
            page.obj.Tabs = Name.S
            if a.get("/Subtype") == Name.Link and "/Contents" not in a:
                uri = a.get("/A", {}).get("/URI")
                a.Contents = String(f"Link to {uri}" if uri is not None else "Link within this document")
                done["links described"] += 1
    layers = pdf.Root.get("/OCProperties", Dictionary())
    for i, config in enumerate([layers.get("/D")] + list(layers.get("/Configs", []))):
        if config is not None and not str(config.get("/Name", "")):
            config.Name = String(f"Layers {i + 1}")
            done["layer lists named"] += 1
    every = [f for f in pdf.objects if isinstance(f, Dictionary)]
    every += [d for f in every for d in f.get("/DescendantFonts", [])]
    for font in every:
        if isinstance(font, Dictionary) and font.get("/Subtype") == Name.CIDFontType2 and "/CIDToGIDMap" not in font \
                and "/FontFile2" in font.get("/FontDescriptor", {}):
            font.CIDToGIDMap = Name.Identity  # what viewers already assume when it is missing
            done["font maps added"] += 1
    for f in form_fields(pdf):
        clean = " ".join(str(f.get("/TU", "")).split())
        if clean and clean != str(f.TU):
            f.TU = String(clean)
            done["messy field labels cleaned"] += 1
    done["lines and shapes hidden from screen readers"] = sum(layout.hide_loose_shapes(pdf, p) for p in pdf.pages)
    elems = tags.elements(pdf)
    done["nesting mistakes"] = tags.tidy_structure(pdf, elems)
    elems = tags.elements(pdf)
    done["heading levels corrected"] = tags.fix_heading_levels(elems)
    for e in elems:
        if tags.kind(e) == "Figure" and "/Alt" in e and tags.is_junk_alt(e.Alt):
            del e["/Alt"]  # an honest failure beats "image 12" passing as a description
            done["fake image descriptions removed"] += 1
        if tags.kind(e) == "Table":
            for r, row in enumerate(tags.table_rows(e)):
                for cell in row:
                    if tags.kind(cell) == "TH" and not tags.has_scope(cell):
                        tags.set_scope(cell, "Column" if r == 0 else "Row")
                        done["table headers linked"] += 1
    return done


def adopt_loose(pdf, path):
    """Give links and form fields that no tag mentions a place next to the text they cover."""
    elems = tags.elements(pdf)
    loose = [(n, p, a) for n, p in enumerate(pdf.pages) for a in p.obj.get("/Annots", [])
             if a.get("/Subtype") in (Name.Link, Name.Widget) and "/StructParent" not in a and "/Rect" in a]
    if not loose or not elems:
        return 0
    text = review.page_text(path)
    number = {p.obj.objgen: n for n, p in enumerate(pdf.pages)}
    owner = {(number.get(pg.objgen), m): e for e in elems for pg, m, stm in tags.content_refs(e) if pg is not None and not stm}
    for n, page, a in loose:
        r, top, left = [float(v) for v in a.Rect], float(page.cropbox[3]), float(page.cropbox[0])
        x, y = (r[0] + r[2]) / 2 - left, top - (r[1] + r[3]) / 2
        near = sorted((max(b[1] - x, 0, x - b[3]) + 3 * max(b[2] - y, 0, y - b[4]), m) for (pn, m), b in text.items() if pn == n and (n, m) in owner)
        parent = owner[n, near[0][1]] if near else elems[0]
        while tags.kind(parent) in ("Link", "Lbl", "Figure") and tags.is_elem(parent.P):
            parent = parent.P
        tags.adopt(pdf, page, a, "Link" if a.Subtype == Name.Link else "Form", parent)
    return len(loose)


def clear_speech(pdf, path):
    """Add spaces the page only shows as gaps, and drop rows of dots, in what is read aloud."""
    text, nums, count = review.page_text(path), tags.parent_nums(pdf), 0
    number = {p.obj.objgen: n for n, p in enumerate(pdf.pages)}
    owners = {int(nums[i]): nums[i + 1] for i in range(0, len(nums) - 1, 2)}
    for e in tags.elements(pdf):
        if tags.kind(e) == "Figure" or "/ActualText" in e:
            continue
        out, last = [], None
        for k in tags.kids(e):
            page = e.get("/Pg")
            hit = text.get((number.get(page.objgen), int(k))) if isinstance(k, int) and page is not None else None
            if hit is None:
                out.append(k)
                last = None if tags.is_elem(k) else last
                continue
            said = DOTS.sub(" ", hit[0])
            if hit[0].strip() in ("n", "l", "\u00a7") and layout.is_bullet(hit[0].strip(), hit[5]["fontname"]):
                said = "\u2022 "  # square and round bullets in symbol fonts
            if last and review.runs_together(last, hit):
                said = " " + said
            owner = owners.get(int(page.get("/StructParents", -1)))
            if said != hit[0] and isinstance(owner, Array) and int(k) < len(owner):
                k_ = pdf.make_indirect(Dictionary(Type=Name.StructElem, S=Name.Span, P=e, Pg=page,
                                                  K=Array([int(k)]), ActualText=String(said)))
                owner[int(k)] = k_
                k = k_
                count += 1
            out.append(k)
            last = hit
        e.K = Array(out)
    return count


def fix(path, title, lang, out, retag=False, plan=None):
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"{path.stem}_fixed.pdf"
    with tempfile.TemporaryDirectory() as tmp:
        source = path
        if scanned_pages(path):
            print("Reading scanned pages (OCR). Proofread the text afterwards.")
            source = Path(tmp) / f"{path.stem}.pdf"
            ocr(path, source)
        look = source
        with pikepdf.open(source) as pdf:
            tagged = bool(tags.elements(pdf))
            if tagged and retag and not plan:
                tags.strip_tags(pdf)
                source = Path(tmp) / f"{path.stem}_bare.pdf"
                pdf.save(source)
        if plan:
            source_in, source = source, Path(tmp) / f"{path.stem}_laid.pdf"
            layout.tag(source_in, json.loads(Path(plan).read_text()), source, Path(tmp) / "marks.pdf")
        elif retag or not tagged:
            run = subprocess.run(
                [str(Path(sys.executable).with_name("opendataloader-pdf")),
                 "-f", "tagged-pdf", "-o", tmp, str(source)],
                capture_output=True, text=True, timeout=900)
            made = list(Path(tmp).glob("*_tagged.pdf"))
            if not made:
                raise RuntimeError(f"auto-tagging failed: {(run.stderr or run.stdout)[-300:]}")
            source = made[0]
        with pikepdf.open(source) as pdf:
            done = repair(pdf, title, lang)
            done["spots made clearer to listen to"] = clear_speech(pdf, source)
            done["links and fields added to the tags"] = adopt_loose(pdf, source)
            save_checked(pdf, target, look)
        with pikepdf.open(target) as pdf:
            done["fonts embedded"], missing = fonts.embed(pdf)
            if done["fonts embedded"]:
                # Viewers were already swapping these fonts, so letter edges may shift slightly.
                save_checked(pdf, target, look, allow=0.03)
                print("  NOTE: missing fonts were replaced by same-width free ones. Compare the look.")
        if missing:
            print(f"  could not embed: {', '.join(missing)}")
    for what, n in done.items():
        if n:
            print(f"  fixed {n} {what}")
    check(target)
    print(f"Saved {target}\nNext: python pdf_fixer.py review {target}")
    return target


def apply(path, decisions, out=None):
    """Write a person's review decisions into the PDF."""
    data = json.loads(Path(decisions).read_text())
    if data.get("sha256") != hashlib.sha256(path.read_bytes()).hexdigest():
        raise RuntimeError("these decisions were made for a different version of this file")
    target = out or path.with_name(path.stem.removesuffix("_fixed") + "_final.pdf")
    with pikepdf.open(path) as pdf:
        elems = tags.elements(pdf)
        for ids in data.get("order", []):
            tags.reorder([elems[int(i)] for i in ids])
        labels = form_fields(pdf)
        for i, label in data.get("fields", {}).items():
            if str(label).strip():
                labels[int(i)].TU = String(str(label).strip())
        hide = []
        for i, d in data.get("items", {}).items():
            e = elems[int(i)]
            if d.get("type"):
                if d["type"] not in tags.HEADINGS + ("P",):
                    raise ValueError(f"unknown type {d['type']!r}")
                e.S = Name("/" + d["type"])
            if d.get("alt"):
                if tags.is_junk_alt(d["alt"]):
                    raise ValueError(f"item {i}: {d['alt']!r} is not a useful description")
                e.Alt = String(d["alt"].strip())
            if d.get("headers"):
                tags.set_table_headers(e, d["headers"])
            if d.get("decorative"):
                hide.append(e)
        for e in hide:
            tags.make_decorative(pdf, e)
        save_checked(pdf, target, path)
    rules, human = check(target)
    if any(r[0] != LABEL_RULE for r in rules) or human:
        print("Not finished: fix the problems above. No PDF/UA label added.")
    elif not data.get("confirmed"):
        print("Checks pass, but the screen reader box was not ticked. No PDF/UA label added.")
    else:
        with pikepdf.open(target, allow_overwriting_input=True) as pdf:
            with pdf.open_metadata() as meta:
                meta.register_xml_namespace(UA, "pdfuaid")
                meta["pdfuaid:part"] = "1"
            pdf.save(target)
        left = failed_rules(target)
        print("Finished: passes every PDF/UA-1 machine check." if not left else f"Still failing: {left}")
    print(f"Saved {target}")
    return target


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("paths", nargs="+", type=Path)
    f = sub.add_parser("fix")
    f.add_argument("path", type=Path)
    f.add_argument("--title", required=True)
    f.add_argument("--lang", default="en-US")
    f.add_argument("--out", type=Path, default=Path("fixed"))
    f.add_argument("--retag", action="store_true", help="throw away bad existing tags and start over")
    f.add_argument("--layout", type=Path, help="tag from a hand-made layout file instead")
    g = sub.add_parser("draft")
    g.add_argument("path", type=Path)
    r = sub.add_parser("review")
    r.add_argument("path", type=Path)
    d = sub.add_parser("apply")
    d.add_argument("path", type=Path)
    d.add_argument("decisions", type=Path)
    a = ap.parse_args()
    if a.cmd == "check":
        bad = 0
        for p in a.paths:
            for pdf in sorted(p.rglob("*.pdf")) if p.is_dir() else [p]:
                try:
                    check(pdf)
                except Exception as e:  # one broken file must not stop a batch
                    bad += 1
                    print(f"\n{pdf}: could not check ({e})")
        return 1 if bad else 0
    try:
        if a.cmd == "fix":
            fix(a.path, a.title, a.lang, a.out, a.retag, a.layout)
        elif a.cmd == "draft":
            print("Correct this file, using the page pictures beside it:",
                  draft.build(a.path, a.path.with_name(a.path.stem + "_layout")))
        elif a.cmd == "review":
            print("Open this in a browser:", review.build(a.path))
        else:
            apply(a.path, a.decisions)
    except (RuntimeError, ValueError, IndexError, pikepdf.PdfError, subprocess.SubprocessError) as e:
        print(f"Stopped: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
