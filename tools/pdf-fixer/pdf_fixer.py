#!/usr/bin/env python3
"""Check PDFs for accessibility problems and make a first-pass fix, using free tools.

    python pdf_fixer.py check FILE_OR_FOLDER...
    python pdf_fixer.py fix FILE.pdf --title "Water Rates 2026" [--lang en-US] [--out DIR]

Needs Java. The veraPDF checker is downloaded from Maven Central on first use.
A clean report is NOT proof of accessibility: a person still has to check image
descriptions, headings, tables and reading order (the "review" list).
"""
import argparse
import subprocess
import sys
import tempfile
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

import pikepdf

VERA_VERSION = "1.28.2"
VERA_URL = ("https://repo1.maven.org/maven2/org/verapdf/apps/greenfield-apps/"
            f"{VERA_VERSION}/greenfield-apps-{VERA_VERSION}.jar")
VERA_JAR = Path.home() / ".cache" / "pdf-fixer" / f"verapdf-{VERA_VERSION}.jar"


def vera_jar():
    if not VERA_JAR.exists():
        VERA_JAR.parent.mkdir(parents=True, exist_ok=True)
        part = VERA_JAR.with_suffix(".part")
        urllib.request.urlretrieve(VERA_URL, part)
        part.replace(VERA_JAR)
    return VERA_JAR


def failed_rules(pdf):
    """PDF/UA-1 rules the file breaks, as [(clause, times, description)]."""
    run = subprocess.run(
        ["java", "-cp", str(vera_jar()), "org.verapdf.apps.GreenfieldCliWrapper",
         "-f", "ua1", "--format", "xml", str(Path(pdf).resolve())],
        capture_output=True, text=True, timeout=300)
    try:
        root = ET.fromstring(run.stdout)
    except ET.ParseError:
        raise RuntimeError(f"veraPDF gave no report: {run.stderr[-300:]}")
    if root.find(".//validationReport") is None:
        raise RuntimeError("veraPDF could not read this file")
    return [(r.get("clause"), int(r.get("failedChecks", 0)),
             " ".join((r.findtext("description") or "").split()))
            for r in root.iter("rule") if r.get("status") == "failed"]


def struct_elements(pdf):
    """Every structure element (heading, table, figure...) in the tag tree."""
    tree = pdf.Root.get("/StructTreeRoot")
    stack = [tree.get("/K")] if tree is not None else []
    while stack:
        node = stack.pop()
        if isinstance(node, pikepdf.Array):
            stack.extend(node)
        elif isinstance(node, pikepdf.Dictionary):
            if "/S" in node:
                yield node
            if "/K" in node:
                stack.append(node.K)


def summary(path):
    with pikepdf.open(path) as pdf:
        tags = Counter(str(e.S)[1:] for e in struct_elements(pdf))
        # A page with images but no fonts is almost certainly a scan needing OCR.
        scans = 0
        for page in pdf.pages:
            res = page.obj.get("/Resources", pikepdf.Dictionary())
            if not res.get("/Font") and res.get("/XObject"):
                scans += 1
        return {"pages": len(pdf.pages), "tags": tags, "scans": scans,
                "forms": len(pdf.Root.get("/AcroForm", {}).get("/Fields", []))}


def check(path):
    info = summary(path)
    fails = failed_rules(path)
    print(f"\n{path}: {info['pages']} pages, "
          f"{'tagged' if info['tags'] else 'NOT TAGGED'}, {len(fails)} rules failed")
    for clause, count, text in fails:
        print(f"  - [{clause}] x{count}: {text[:130]}")
    return info, fails


def fix(path, title, lang, out):
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"{path.stem}_fixed.pdf"
    before = summary(path)
    if before["scans"]:
        print(f"WARNING: {before['scans']} page(s) look scanned and need OCR first.")
    if before["forms"]:
        print(f"WARNING: has {before['forms']} form fields; label them by hand.")
    with tempfile.TemporaryDirectory() as tmp:
        source = path
        if not before["tags"]:  # never replace tags that a person already made
            run = subprocess.run(
                [str(Path(sys.executable).with_name("opendataloader-pdf")),
                 "-f", "tagged-pdf", "-o", tmp, str(path)],
                capture_output=True, text=True, timeout=600)
            made = list(Path(tmp).glob("*_tagged.pdf"))
            if not made:
                raise RuntimeError(f"auto-tagging failed: {(run.stderr or run.stdout)[-300:]}")
            source = made[0]
        with pikepdf.open(source) as pdf:
            pdf.Root.Lang = pikepdf.String(lang)
            if "/ViewerPreferences" not in pdf.Root:
                pdf.Root.ViewerPreferences = pikepdf.Dictionary()
            pdf.Root.ViewerPreferences.DisplayDocTitle = True
            for page in pdf.pages:
                if "/Annots" in page.obj:
                    page.obj.Tabs = pikepdf.Name.S  # tab key follows the tag order
            # Deliberately no PDF/UA claim here: that is for a person to add after review.
            with pdf.open_metadata() as meta:
                meta["dc:title"] = title
                meta["dc:language"] = [lang]
            pdf.save(target)
    info, _ = check(target)
    t = info["tags"]
    print("Review by hand:")
    print(f"  - {t['Figure']} image tags: write a real description, or mark as decoration")
    print(f"  - {t['Table']} tables: right header cells, and is it really a table?")
    print(f"  - {sum(t[h] for h in ('H', 'H1', 'H2', 'H3', 'H4', 'H5', 'H6'))} headings: right text and level?")
    print("  - reading order on every page, with a screen reader")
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
    a = ap.parse_args()
    if a.cmd == "fix":
        print("Saved", fix(a.path, a.title, a.lang, a.out))
        return 0
    bad = 0
    for p in a.paths:
        for pdf in sorted(p.rglob("*.pdf")) if p.is_dir() else [p]:
            try:
                check(pdf)
            except Exception as e:  # one broken file must not stop a batch
                bad += 1
                print(f"\n{pdf}: could not check ({e})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
