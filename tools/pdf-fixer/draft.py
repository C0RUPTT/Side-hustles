"""Suggest a layout file (see layout.py) and draw it on the pages, for a person to correct."""
import json
import re
from collections import Counter
from pathlib import Path

import pdfplumber
from PIL import ImageDraw

import layout
from layout import is_bullet

ITEM = re.compile(r"(\(?([A-Za-z]|\d{1,2}|[ivx]{1,4})[.)]|[-\u2013])\s+\S")  # "A. ", "3) ", "- "
PAGE_NO = re.compile(r"(page\s+)?\d+(\s+of\s+\d+)?|page \d+ of \d+.*", re.I)
BOLD = ("bold", "black", "heavy", "semibold")


def lines_of(page):
    words = page.extract_words(x_tolerance=2, extra_attrs=["size", "fontname"], keep_blank_chars=False)
    rows = []
    for w in sorted(words, key=lambda w: (round(w["bottom"]), w["x0"])):
        w["bullet"] = is_bullet(w["text"], w["fontname"])
        for r in reversed(rows[-12:]):
            size = max(w["size"], r["size"])
            overlap = min(w["bottom"], r["bottom"]) - max(w["top"], r["top"])
            if overlap > .5 * min(w["bottom"] - w["top"], r["bottom"] - r["top"]) and -1 <= w["x0"] - r["x1"] < size * 1.6 \
                    and not w["bullet"]:
                r.update(x1=max(r["x1"], w["x1"]), top=min(r["top"], w["top"]), bottom=max(r["bottom"], w["bottom"]),
                         text=r["text"] + " " + w["text"], size=max(size, 0) if not r["bullet"] else w["size"])
                r["bold"] &= any(b in w["fontname"].lower() for b in BOLD) or r["text"].strip() == ""
                break
        else:
            rows.append({k: w[k] for k in ("x0", "x1", "top", "bottom", "text", "size", "bullet")}
                        | {"bold": w["bullet"] or any(b in w["fontname"].lower() for b in BOLD)})
    return rows


def join(rows):
    """Merge lines into paragraphs, headings and list items."""
    blocks = []
    for r in sorted(rows, key=lambda r: (r["top"], r["x0"])):
        r["item"] = r["bullet"] or bool(ITEM.match(r["text"]))
        for b in reversed(blocks):
            last = b["last"]
            gap = r["top"] - last["bottom"]
            wide = min(r["x1"], b["x1"]) - max(r["x0"], b["x0"])
            if -r["size"] * .5 < gap < r["size"] * .55 and wide > 0 and abs(r["size"] - last["size"]) < 1 \
                    and r["bold"] == last["bold"] and not r["item"] and not (b["bullet"] and r["x0"] <= b["x0"] + 1):
                b.update(x0=min(b["x0"], r["x0"]), x1=max(b["x1"], r["x1"]), bottom=r["bottom"], text=b["text"] + " " + r["text"], last=r)
                break
        else:
            blocks.append(dict(r, last=r))
    return blocks


def in_order(blocks):
    """Read columns top to bottom, left to right, splitting at the widest empty gap."""
    if len(blocks) < 2:
        return blocks

    def gaps(lo, hi):
        spans, best, end = sorted((b[lo], b[hi]) for b in blocks), (0, None), None
        for a, z in spans:
            if end is not None and a - end > best[0]:
                best = (a - end, (a + end) / 2)
            end = z if end is None else max(end, z)
        return best

    (tall, y), (wide, x) = gaps("top", "bottom"), gaps("x0", "x1")
    if x is not None and wide >= 6 and (y is None or wide * 1.5 >= tall):
        a, b = [k for k in blocks if k["x1"] <= x], [k for k in blocks if k["x1"] > x]
    elif y is not None and tall > 0:
        a, b = [k for k in blocks if k["bottom"] <= y], [k for k in blocks if k["bottom"] > y]
    else:
        return sorted(blocks, key=lambda k: (round(k["top"] / 4), k["x0"]))
    return in_order(a) + in_order(b)


def pictures(page):
    boxes = []
    for i in page.images:
        w, h = i["x1"] - i["x0"], i["bottom"] - i["top"]
        if w * h > 250 and w * h < .7 * float(page.width) * float(page.height):
            boxes.append([i["x0"], i["top"], i["x1"], i["bottom"]])
    return merge(boxes)


def merge(boxes, pad=0):
    """Join overlapping boxes. Each box may carry a count as a fifth value."""
    boxes = [list(b) + [1] * (5 - len(b)) for b in boxes]
    again = True
    while again:
        again, out = False, []
        for b in boxes:
            for a in out:
                if min(a[2], b[2]) + pad > max(a[0], b[0]) and min(a[3], b[3]) + pad > max(a[1], b[1]):
                    a[:] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]), a[4] + b[4]]
                    again = True
                    break
            else:
                out.append(b)
        boxes = out
    return boxes


def drawings(page):
    """Maps, charts and logos made of many drawn shapes."""
    w, h = float(page.width), float(page.height)
    shapes = [(max(c["x0"], 0), max(c["top"], 0), min(c["x1"], w), min(c["bottom"], h)) for c in page.curves]
    shapes = [s for s in shapes if s[2] > s[0] and s[3] > s[1] and (s[2] - s[0]) * (s[3] - s[1]) < .1 * w * h]
    if len(shapes) > 6000:
        return []  # a technical drawing: too much to sort out automatically
    return [b[:4] for b in merge(shapes, 1) if b[4] >= 25 and 5000 < (b[2] - b[0]) * (b[3] - b[1]) < .6 * w * h]


def is_table(t, page):
    """Boxes drawn around ordinary text are not tables."""
    if len(t.rows) < 2 or len(t.columns) < 2:
        return False
    cells = [c for r in t.extract() for c in r]
    full = sum(bool(c and c.strip()) for c in cells)
    box = t.bbox
    big = (box[2] - box[0]) * (box[3] - box[1]) > .5 * float(page.width) * float(page.height)
    return full >= 4 and full >= .5 * len(cells) and not (big and len(cells) < 12)


def build(path, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    raw = []
    with pdfplumber.open(path) as doc:
        for page in doc.pages:
            tables = [t for t in page.find_tables() if is_table(t, page)]
            figs, art, rows = [f[:4] for f in pictures(page)], drawings(page), []

            def held(r, box):
                return box[0] <= (r["x0"] + r["x1"]) / 2 <= box[2] and box[1] <= (r["top"] + r["bottom"]) / 2 <= box[3]

            figs = [f for f in figs if not any(held(dict(x0=f[0], x1=f[2], top=f[1], bottom=f[3]), t.bbox) for t in tables)]
            art = [f for f in art if not any(held(dict(x0=f[0], x1=f[2], top=f[1], bottom=f[3]), t.bbox) for t in tables)]
            for r in lines_of(page):
                if not any(held(r, b) for b in art + [t.bbox for t in tables]):  # text over a photo stays readable
                    rows.append(r)
            raw.append((float(page.width), float(page.height), rows, [f[:4] for f in merge(figs + art)], [
                {"type": "Table", "box": list(t.bbox), "cols": sorted({c[0] for r in t.rows for c in r.cells if c})[1:],
                 "rows": sorted({r.bbox[1] for r in t.rows})[1:], "headers": "row"} for t in tables]))
            page.close()
    sizes = Counter()
    edges = Counter()
    for w, h, rows, _, _ in raw:
        for r in rows:
            sizes[round(r["size"])] += len(r["text"])
        edges.update({"".join(c for c in r["text"] if not c.isdigit()) for r in rows if r["top"] < h * .08 or r["bottom"] > h * .92})
    body = sizes.most_common(1)[0][0] if sizes else 10
    big = sorted({s for s in sizes if s >= body * 1.15}, reverse=True)
    levels = {s: min(i + 1, 4) for i, s in enumerate(big)}
    pages = []
    for n, (w, h, rows, figs, tables) in enumerate(raw):
        found = []
        for r in rows:
            key = "".join(c for c in r["text"] if not c.isdigit())
            edge = r["top"] < h * .08 or r["bottom"] > h * .92
            r["running"] = edge and bool(PAGE_NO.fullmatch(r["text"].strip())) or len(raw) > 2 and edges[key] >= max(2, len(raw) * .4) and (r["top"] < h * .08 or r["bottom"] > h * .92)
        for b in join([r for r in rows if not r["running"]]):
            text = b["text"].strip()
            level = levels.get(round(b["size"]))
            kind = "LI" if b["bullet"] else f"H{level}" if level and len(text) < 150 else "LI" if b["item"] else "P"
            if kind == "P" and b["bold"] and len(text) < 90 and not text.endswith((".", ":", ",")):
                kind = f"H{min(len(set(levels.values())) + 1, 6)}"
            found.append(dict(b, type=kind))
        found += [dict(x0=f[0], top=f[1], x1=f[2], bottom=f[3], type="Figure", alt="TODO") for f in figs]
        found += [dict(x0=t["box"][0], top=t["box"][1], x1=t["box"][2], bottom=t["box"][3], **t) for t in tables]
        regions = []
        for b in in_order(found):
            r = {"type": b["type"], "box": [round(b["x0"] - 1, 1), round(b["top"] - 1, 1), round(b["x1"] + 1, 1), round(b["bottom"] + 1, 1)]}
            r |= {k: [round(v, 1) for v in b[k]] for k in ("cols", "rows") if k in b}
            r |= {k: b[k] for k in ("alt", "headers") if k in b}
            if "text" in b:
                r["note"] = b["text"][:60]
            regions.append(r)
        regions += [{"type": "Artifact", "box": [round(r["x0"] - 1, 1), round(r["top"] - 1, 1), round(r["x1"] + 1, 1), round(r["bottom"] + 1, 1)],
                     "note": r["text"][:60]} for r in rows if r["running"]]
        pages.append(regions)
    # Match the tagger exactly: drop regions that would hold nothing, add ones for text left over.
    marked = out / "marked.tmp.pdf"
    for regions, found in zip(pages, layout.mark_pieces(path, marked)):
        owner, missed = layout.assign(found, regions)
        used = set(owner.values())
        regions[:] = [r for i, r in enumerate(regions) if i in used or r["type"] == "Artifact"]
        for n in missed:
            f = found[n]
            regions.append({"type": "P", "box": [round(f[1] - 1, 1), round(f[2] - 1, 1), round(f[3] + 1, 1), round(f[4] + 1, 1)],
                            "note": "LEFT OVER, please place: " + f[5].strip()[:40]})
    marked.unlink()
    target = out / "layout.json"
    # one region per line, so it is easy to read and edit
    target.write_text('{"pages": [\n' + ",\n".join("[\n " + ",\n ".join(json.dumps(r) for r in p) + "\n]" for p in pages) + "\n]}\n")
    draw(path, pages, out)
    return target


def draw(path, pages, out):
    """Pictures of each page with the numbered regions on top."""
    import pypdfium2 as pdfium
    colors = {"P": "#0b62c4", "LI": "#00796b", "Figure": "#b3261e", "Table": "#7b1fa2", "Artifact": "#888888"}
    doc = pdfium.PdfDocument(path)
    for n, page in enumerate(doc):
        k = 1.4
        img = page.render(scale=k).to_pil().convert("RGB")
        d = ImageDraw.Draw(img)
        for i, r in enumerate(pages[n], 1):
            color = colors.get(r["type"], "#d35400")
            b = [v * k for v in r["box"]]
            d.rectangle(b, outline=color, width=2)
            tag = f"{i} {r['type']}"
            d.rectangle([b[0], b[1] - 11, b[0] + 6.2 * len(tag) + 4, b[1] + 1], fill=color)
            d.text((b[0] + 2, b[1] - 11), tag, fill="white")
        img.save(out / f"page{n + 1}.png")
    doc.close()
