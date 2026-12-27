"""Tag a PDF from a hand-made layout, for pages automatic tagging gets wrong.

A layout lists, for every page, the regions in the order they should be read:
  {"pages": [[{"type": "H1", "box": [left, top, right, bottom]},
              {"type": "Figure", "box": [...], "alt": "Map of ..."},
              {"type": "Table", "box": [...], "cols": [x, ...], "rows": [y, ...], "headers": "row"},
              {"type": "Artifact", "box": [...]}], ...]}
Boxes are in points from the page's top-left corner. "cols" and "rows" are the inner
dividing lines; "spans": [[row, column, rows, columns], ...] marks merged cells, counting
from 0. Form fields join the region they sit in. Neighbouring "LI" regions become one list. Lines and backgrounds that
no Figure covers are hidden from screen readers; text no region covers is an error.
"""
import pdfplumber
import pikepdf
from pikepdf import Array, Dictionary, Name, Operator, String

import tags

SHOW = {"Tj", "TJ", "'", '"'}
PATH = {"m", "l", "c", "v", "y", "h", "re"}
PAINT = {"S", "s", "f", "F", "f*", "B", "B*", "b", "b*", "n"}
TYPES = set(tags.HEADINGS) | {"P", "LI", "Figure", "Table", "Caption", "Artifact"}


def units(page):
    """Split a page into pieces: (instructions, number or None). Numbers are temporary MCIDs."""
    out, path, n = [], [], 0
    for ins in pikepdf.parse_content_stream(page):
        op = "INLINE" if isinstance(ins, pikepdf.ContentStreamInlineImage) else str(ins.operator)
        if op in PATH or (path and op in ("W", "W*")):
            path.append(ins)
        elif op in PAINT:
            path.append(ins)
            if op == "n":  # invisible, only sets clipping
                out.append((path, None))
            else:
                out.append((path, n))
                n += 1
            path = []
        elif op in SHOW or op in ("Do", "sh", "INLINE"):
            out.append(([ins], n))
            n += 1
        else:
            out.append(([ins], None))
    if path:
        out.append((path, None))
    return out


def hide_loose_shapes(pdf, page):
    """Mark untagged lines and backgrounds as decoration. Untagged text and pictures are left alone."""
    out, depth, count = [], 0, 0
    for block, n in units(page):
        op = "INLINE" if isinstance(block[0], pikepdf.ContentStreamInlineImage) else str(block[-1].operator)
        if n is None:
            depth += (op in ("BDC", "BMC")) - (op == "EMC")
        if n is not None and depth <= 0 and (op in PAINT or op == "sh"):
            out.append(pikepdf.ContentStreamInstruction([Name.Artifact], Operator("BMC")))
            out += block
            out.append(pikepdf.ContentStreamInstruction([], Operator("EMC")))
            count += 1
        else:
            out += block
    if count:
        page.obj.Contents = pdf.make_stream(pikepdf.unparse_content_stream(out))
    return count


def write(pdf, page, pieces, name_for):
    out = []
    for block, n in pieces:
        if n is None:
            out += block
            continue
        tag, mcid = name_for(n)
        out.append(pikepdf.ContentStreamInstruction([Name("/" + tag)], Operator("BMC")) if mcid is None
                   else pikepdf.ContentStreamInstruction([Name("/" + tag), Dictionary(MCID=mcid)], Operator("BDC")))
        out += block
        out.append(pikepdf.ContentStreamInstruction([], Operator("EMC")))
    page.obj.Contents = pdf.make_stream(pikepdf.unparse_content_stream(out))


def locate(path):
    """Per page: {number: [has_text, x0, top, x1, bottom, text, font]}"""
    pages = []
    with pdfplumber.open(path) as doc:
        for page in doc.pages:
            found = {}
            for kind in ("char", "image", "rect", "line", "curve"):
                for o in page.objects.get(kind, []):
                    if o.get("mcid") is None:
                        continue
                    seen = kind == "char" and bool(o["text"].strip())
                    f = found.setdefault(o["mcid"], [False, o["x0"], o["top"], o["x1"], o["bottom"], "", o.get("fontname", "")])
                    f[0] |= seen
                    f[1:5] = [min(f[1], o["x0"]), min(f[2], o["top"]), max(f[3], o["x1"]), max(f[4], o["bottom"])]
                    f[5] += o.get("text", "") if kind == "char" else ""
            pages.append(found)
            page.close()
    return pages


def inside(box, x, y):
    return box[0] <= x <= box[2] and box[1] <= y <= box[3]


def assign(found, regions):
    """Which region holds each piece of the page: ({number: region}, [numbers of text in no region])."""
    owner, missed = {}, []
    for n, (has_text, x0, top, x1, bottom, text, _) in found.items():
        x, y = (x0 + x1) / 2, (top + bottom) / 2
        hits = [r for r, reg in enumerate(regions) if inside(reg["box"], x, y)]
        best = min(hits, default=None, key=lambda r: (regions[r]["box"][2] - regions[r]["box"][0]) * (regions[r]["box"][3] - regions[r]["box"][1]))
        if best is None:
            if has_text:
                missed.append(n)
        elif regions[best]["type"] == "Figure" or (text and regions[best]["type"] != "Artifact"):
            owner[n] = best  # spaces drawn on their own count too, or words run together
    real = {r for n, r in owner.items() if found[n][0] or regions[r]["type"] == "Figure"}
    owner = {n: r for n, r in owner.items() if r in real}
    return owner, missed


def mark_pieces(source, tmp):
    """Save a copy where every drawn piece has its own number, and locate them."""
    with pikepdf.open(source) as pdf:
        tags.strip_tags(pdf)
        for page in pdf.pages:
            write(pdf, page, units(page), lambda n: ("Span", n))
        pdf.save(tmp)
    return locate(tmp)


def is_bullet(text, font):
    return len(text) == 1 and (text in "\u2022\u25aa\u25ab\u25a0\u25a1\u25cf\u25cb\u25e6\u2023\u2043\u00b7\u27a2\u2756\u2713\u2714*"
                               or 0xF000 <= ord(text) <= 0xF0FF
                               or any(w in font.lower() for w in ("dingbat", "wingding", "webding", "symbol")))


def validate(layout, count):
    if len(layout.get("pages", [])) != count:
        raise ValueError(f"layout has {len(layout.get('pages', []))} pages, the PDF has {count}")
    for p, regions in enumerate(layout["pages"], 1):
        for r in regions:
            if r.get("type") not in TYPES:
                raise ValueError(f"page {p}: unknown type {r.get('type')!r}")
            b = r.get("box", [])
            if len(b) != 4 or b[0] >= b[2] or b[1] >= b[3]:
                raise ValueError(f"page {p}: bad box {b}")
            if r["type"] == "Figure" and tags.is_junk_alt(r.get("alt")):
                raise ValueError(f"page {p}: a Figure needs a real description")


def tag(source, layout, target, tmp):
    """Write source to target with tags built from the layout."""
    with pikepdf.open(source) as pdf:
        validate(layout, len(pdf.pages))
        tags.strip_tags(pdf)
        pieces = []
        for page in pdf.pages:
            pieces.append(units(page))
            write(pdf, page, pieces[-1], lambda n: ("Span", n))
        pdf.save(tmp)
        where = locate(tmp)

        tree = pdf.make_indirect(Dictionary(Type=Name.StructTreeRoot))
        root = pdf.make_indirect(Dictionary(Type=Name.StructElem, S=Name.Document, P=tree, K=Array()))
        tree.K = Array([root])
        nums, extra, missed = Array(), [], []

        def new(kind, parent, page):
            e = pdf.make_indirect(Dictionary(Type=Name.StructElem, S=Name("/" + kind), P=parent, Pg=page.obj, K=Array()))
            parent.K.append(e)
            return e

        for p, page in enumerate(pdf.pages):
            regions, found = layout["pages"][p], where[p]
            owner, uncovered = assign(found, regions)
            missed += [f"page {p + 1} at ({found[n][1]:.0f},{found[n][2]:.0f}): {found[n][5].strip()[:40]!r}" for n in uncovered]
            members = [[n for n, r in owner.items() if r == i] for i in range(len(regions))]
            links = [a for a in page.obj.get("/Annots", []) if a.get("/Subtype") == Name.Link and "/Rect" in a]
            page_h = float(page.cropbox[3])
            left = float(page.cropbox[0])
            real, parents, linked = {}, Array(), set()  # final MCIDs, assigned in reading order

            def add(elem, n):
                real[n] = len(parents)
                parents.append(elem)
                elem.K.append(real[n])

            def fill(elem, ns):
                """Group into lines, read left to right, and wrap linked text in Link tags."""
                ns = sorted(ns, key=lambda n: (found[n][2] + found[n][4]) / 2)
                lines, base = [], None
                for n in ns:
                    mid, height = (found[n][2] + found[n][4]) / 2, found[n][4] - found[n][2]
                    if base is None or mid - base > max(height * .5, 2):
                        lines.append([])
                        base = mid
                    lines[-1].append(n)
                current = {}
                for n in (n for ln in lines for n in sorted(ln, key=lambda n: found[n][1])):
                    x, y = (found[n][1] + found[n][3]) / 2, (found[n][2] + found[n][4]) / 2
                    hit = None
                    for li, a in enumerate(links):
                        r = [float(v) for v in a.Rect]
                        if inside([min(r[0], r[2]) - left, page_h - max(r[1], r[3]), max(r[0], r[2]) - left, page_h - min(r[1], r[3])], x, y):
                            hit = li
                    if hit is None:
                        add(elem, n)
                        continue
                    if hit not in current:
                        current[hit] = new("Link", elem, page)
                        if hit not in linked:
                            linked.add(hit)
                            current[hit].K.append(Dictionary(Type=Name.OBJR, Obj=links[hit], Pg=page.obj))
                            extra.append((links[hit], current[hit]))
                    add(current[hit], n)

            fields = [a for a in page.obj.get("/Annots", []) if a.get("/Subtype") == Name.Widget and "/Rect" in a]

            def add_fields(elem, box):
                for a in list(fields):
                    q = [float(v) for v in a.Rect]
                    if box is None or inside(box, (q[0] + q[2]) / 2 - left, page_h - (q[1] + q[3]) / 2):
                        fields.remove(a)
                        f = new("Form", elem, page)
                        f.K.append(Dictionary(Type=Name.OBJR, Obj=a, Pg=page.obj))
                        extra.append((a, f))

            lst = None
            for r, reg in enumerate(regions):
                kind, ns = reg["type"], members[r]
                if kind != "LI":
                    lst = None
                if kind == "Artifact":
                    continue
                if not ns:
                    raise ValueError(f"page {p + 1}: nothing found inside the {kind} at {reg['box']}")
                if kind == "LI":
                    lst = lst if lst is not None else new("L", root, page)
                    item = new("LI", lst, page)
                    top = min((found[n][2] for n in ns if found[n][0]), default=0)
                    first = min((n for n in ns if found[n][0] and found[n][2] < top + 5), default=ns[0], key=lambda n: found[n][1])
                    if len(ns) > 1 and is_bullet(found[first][5].strip(), found[first][6]):
                        label = new("Lbl", item, page)
                        label.ActualText = String("\u2022")  # symbol fonts read as stray letters
                        add(label, first)
                        ns = [n for n in ns if n != first]
                    text = new("LBody", item, page)
                    fill(text, ns)
                    add_fields(text, reg["box"])
                elif kind == "Table":
                    table = new("Table", root, page)
                    cols, rows = sorted(reg.get("cols", [])), sorted(reg.get("rows", []))
                    grid = {}
                    for n in ns:
                        c = sum((found[n][1] + found[n][3]) / 2 > v for v in cols)
                        w = sum((found[n][2] + found[n][4]) / 2 > v for v in rows)
                        grid.setdefault((w, c), []).append(n)
                    spans = {(a, b): (d, x) for a, b, d, x in reg.get("spans", [])}
                    covered = {(a + i, b + j): (a, b) for (a, b), (d, x) in spans.items() for i in range(d) for j in range(x)}
                    for spot, home in covered.items():
                        if spot != home:
                            grid.setdefault(home, []).extend(grid.pop(spot, []))
                    for w in range(len(rows) + 1):
                        tr = new("TR", table, page)
                        for c in range(len(cols) + 1):
                            if covered.get((w, c), (w, c)) != (w, c):
                                continue
                            cell = new("TD", tr, page)
                            if (w, c) in spans:
                                cell.A = Dictionary(O=Name.Table, RowSpan=spans[w, c][0], ColSpan=spans[w, c][1])
                            fill(cell, grid.get((w, c), []))
                    tags.set_table_headers(table, reg.get("headers", "row"))
                else:
                    e = new(kind, root, page)
                    if kind == "Figure":
                        e.Alt = String(reg["alt"].strip())
                        b = reg["box"]
                        e.A = Dictionary(O=Name.Layout, Placement=Name.Block, BBox=Array([b[0] + left, page_h - b[3], b[2] + left, page_h - b[1]]))
                        for n in ns:
                            add(e, n)
                    else:
                        fill(e, ns)
                        add_fields(e, reg["box"])
            add_fields(root, None)
            for li, a in enumerate(links):
                if li not in linked:  # keep the link usable even when it sits on a picture
                    e = new("Link", root, page)
                    e.K.append(Dictionary(Type=Name.OBJR, Obj=a, Pg=page.obj))
                    extra.append((a, e))
            names = {n: regions[r]["type"] for n, r in owner.items()}
            write(pdf, page, pieces[p], lambda n: (
                "Artifact" if n not in real else {"Table": "TD", "LI": "LBody"}.get(names[n], names[n]), real.get(n)))
            page.obj.StructParents = p
            nums.append(p)
            nums.append(pdf.make_indirect(parents))
        if missed:
            raise ValueError("text not covered by any region:\n  " + "\n  ".join(missed[:15]))
        key = len(pdf.pages)
        for annot, elem in extra:
            annot.StructParent = key
            nums.append(key)
            nums.append(elem)
            key += 1
        tree.ParentTree = pdf.make_indirect(Dictionary(Nums=nums))
        tree.ParentTreeNextKey = key
        pdf.Root.StructTreeRoot = tree
        pdf.Root.MarkInfo = Dictionary(Marked=True)
        pdf.save(target)
