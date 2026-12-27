"""Read and change a PDF's tag tree (the hidden structure screen readers use)."""
import re

import pikepdf
from pikepdf import Array, Dictionary, Name, Operator, String

HEADINGS = ("H1", "H2", "H3", "H4", "H5", "H6")
# Descriptions that satisfy a checker but tell a blind reader nothing.
JUNK_ALT = re.compile(
    r"\s*((image|picture|figure|graphic|photo|img|logo|icon|chart|untitled)[\s_\-#]*\d*"
    r"|todo.*|\S+\.(png|jpe?g|gif|tiff?|bmp|emf|wmf|svg)|[\W\d_]*)\s*", re.I)


def is_junk_alt(text):
    return bool(JUNK_ALT.fullmatch(str(text or "")))


def kids(node):
    k = node.get("/K")
    if k is None:
        return []
    return list(k) if isinstance(k, Array) else [k]


def is_elem(node):
    return isinstance(node, Dictionary) and "/S" in node


def kind(elem):
    return str(elem.S)[1:]


def elements(pdf):
    """Every structure element in reading order. An element's position is its id."""
    tree = pdf.Root.get("/StructTreeRoot")
    if tree is None:
        return []
    out, seen = [], set()
    stack = kids(tree)[::-1]
    while stack:
        node = stack.pop()
        if not is_elem(node):
            continue
        if node.is_indirect:
            if node.objgen in seen:  # damaged files can contain loops
                continue
            seen.add(node.objgen)
        out.append(node)
        stack.extend(reversed(kids(node)))
    return out


def content_refs(elem, among=None):
    """[(page object or None, mcid, inside_embedded_graphic)] directly under elem."""
    refs = []
    for k in kids(elem) if among is None else among:
        if isinstance(k, int):
            refs.append((elem.get("/Pg"), int(k), False))
        elif isinstance(k, Dictionary) and "/MCID" in k and "/S" not in k:
            refs.append((k.get("/Pg", elem.get("/Pg")), int(k.MCID), "/Stm" in k))
    return refs


def set_scope(cell, scope):
    attr = Dictionary(O=Name.Table, Scope=Name("/" + scope))
    old = cell.get("/A")
    keep = []
    for a in (list(old) if isinstance(old, Array) else [old] if old is not None else []):
        if isinstance(a, Dictionary) and a.get("/O") == Name.Table:
            for key, value in a.items():
                if key not in ("/O", "/Scope"):
                    attr[key] = value
        elif isinstance(a, Dictionary):  # drops revision numbers, which are optional
            keep.append(a)
    cell.A = Array(keep + [attr]) if keep else attr


def has_scope(cell):
    a = cell.get("/A")
    return any(isinstance(x, Dictionary) and "/Scope" in x
               for x in (list(a) if isinstance(a, Array) else [a]))


def table_rows(table):
    rows = []
    for k in kids(table):
        if is_elem(k):
            if kind(k) == "TR":
                rows.append([c for c in kids(k) if is_elem(c) and kind(c) in ("TH", "TD")])
            elif kind(k) in ("THead", "TBody", "TFoot"):
                rows += table_rows(k)
    return rows


def _table_attr(cell, key):
    a = cell.get("/A")
    for x in (list(a) if isinstance(a, Array) else [a]):
        if isinstance(x, Dictionary) and key in x:
            return x[key]
    return None


def set_table_headers(table, mode):
    """mode: row, column, both or none."""
    taken = set()
    for r, row in enumerate(table_rows(table)):
        c = 0
        for cell in row:
            while (r, c) in taken:
                c += 1
            down, across = int(_table_attr(cell, "/RowSpan") or 1), int(_table_attr(cell, "/ColSpan") or 1)
            taken |= {(r + i, c + j) for i in range(down) for j in range(across)}
            top, side = r == 0 and mode in ("row", "both"), c == 0 and mode in ("column", "both")
            cell.S = Name.TH if top or side else Name.TD
            if top or side:
                set_scope(cell, "Column" if top else "Row")
            else:
                a = cell.get("/A")
                for x in (list(a) if isinstance(a, Array) else [a]):
                    if isinstance(x, Dictionary) and "/Scope" in x:
                        del x["/Scope"]
            c += across


def fix_heading_levels(elems):
    """Start at H1 and never skip a level going down. Returns how many changed."""
    changed, stack = 0, []  # stack of (original level, corrected level)
    for e in elems:
        if kind(e) in HEADINGS:
            level = int(kind(e)[1])
            while stack and stack[-1][0] >= level:
                stack.pop()
            new = min(stack[-1][1] + 1 if stack else 1, 6)
            stack.append((level, new))
            if new != level:
                e.S = Name(f"/H{new}")
                changed += 1
    return changed


def strip_tags(pdf):
    """Remove all tagging so the file can be tagged again from scratch."""
    done = set()

    def clean(stream):
        out, stack = [], []
        for ins in pikepdf.parse_content_stream(stream):
            op = str(ins.operator)
            if op in ("BDC", "BMC"):
                keep = str(ins.operands[0]) == "/OC"  # layers, not tags
                stack.append(keep)
                if not keep:
                    continue
            elif op == "EMC" and not (stack.pop() if stack else False):
                continue
            out.append(ins)
        return pikepdf.unparse_content_stream(out)

    def forms(res):
        for x in (res.get("/XObject", {}) if res is not None else {}).values():
            if x.get("/Subtype") == Name.Form and x.objgen not in done:
                done.add(x.objgen)
                x.write(clean(x))
                for key in ("/StructParents", "/StructParent"):
                    if key in x:
                        del x[key]
                forms(x.get("/Resources"))

    for page in pdf.pages:
        page.contents_coalesce()
        page.obj.Contents = pdf.make_stream(clean(page))
        forms(page.resources)
        if "/StructParents" in page.obj:
            del page.obj["/StructParents"]
        for a in page.obj.get("/Annots", []):
            if "/StructParent" in a:
                del a["/StructParent"]
    for key in ("/StructTreeRoot", "/MarkInfo"):
        if key in pdf.Root:
            del pdf.Root[key]


def parent_nums(pdf):
    """The parent tree as one flat [number, value, ...] list that can be edited."""
    tree = pdf.Root.StructTreeRoot
    pairs, stack = {}, [tree.get("/ParentTree")]
    while stack:
        node = stack.pop()
        if node is None:
            continue
        nums = node.get("/Nums", Array())
        for i in range(0, len(nums) - 1, 2):
            pairs[int(nums[i])] = nums[i + 1]
        stack.extend(node.get("/Kids", []))
    flat = Array()
    for key in sorted(pairs):
        flat.append(key)
        flat.append(pairs[key])
    tree.ParentTree = pdf.make_indirect(Dictionary(Nums=flat))
    tree.ParentTreeNextKey = max(pairs, default=-1) + 1
    return tree.ParentTree.Nums


def _parent_entry(pdf, key):
    nums = parent_nums(pdf)
    return next((nums[i + 1] for i in range(0, len(nums) - 1, 2) if int(nums[i]) == key), None)


def own(pdf, annot, elem):
    """Record elem as the tag that holds this link or form field."""
    nums = parent_nums(pdf)
    if "/StructParent" in annot:
        for i in range(0, len(nums) - 1, 2):
            if int(nums[i]) == int(annot.StructParent):
                nums[i + 1] = elem
                return
    key = int(pdf.Root.StructTreeRoot.ParentTreeNextKey)
    annot.StructParent = key
    nums.append(key)
    nums.append(elem)
    pdf.Root.StructTreeRoot.ParentTreeNextKey = key + 1


def add_child(pdf, parent, kind_, page=None):
    e = pdf.make_indirect(Dictionary(Type=Name.StructElem, S=Name("/" + kind_), P=parent, K=Array()))
    if page is not None:
        e.Pg = page
    parent.K = Array(kids(parent) + [e])
    return e


def is_objr(k):
    return isinstance(k, Dictionary) and k.get("/Type") == Name.OBJR


def tidy_structure(pdf, elems):
    """Fix wrong nesting that has only one sensible answer. Returns how many fixes."""
    n = 0
    roles = pdf.Root.StructTreeRoot.get("/RoleMap", {})
    for i, e in enumerate(elems):
        k = kind(e)
        k = str(roles.get("/" + k, "/" + k))[1:]  # "Footnote" and friends stand for standard tags
        if k == "Note" and "/ID" not in e:
            e.ID = String(f"note-{i}")
            n += 1
        elif k == "L":
            new = []
            for c in kids(e):
                if is_elem(c) and kind(c) == "LBody":
                    li = pdf.make_indirect(Dictionary(Type=Name.StructElem, S=Name.LI, P=e, K=Array([c])))
                    c.P = li
                    c = li
                    n += 1
                new.append(c)
            e.K = Array(new)
        elif k == "Form" and len(kids(e)) > 1:
            # A Form tag may hold one field only, so this becomes a plain wrapper.
            e.S = Name.Span
            new = []
            for c in kids(e):
                if is_objr(c):
                    f = pdf.make_indirect(Dictionary(Type=Name.StructElem, S=Name.Form, P=e, K=Array([c])))
                    if e.get("/Pg") is not None:
                        f.Pg = e.Pg
                    own(pdf, c.Obj, f)
                    c = f
                new.append(c)
            e.K = Array(new)
            n += 1
    return n


def adopt(pdf, page, annot, kind_, parent):
    e = add_child(pdf, parent, kind_, page.obj)
    e.K = Array([Dictionary(Type=Name.OBJR, Obj=annot, Pg=page.obj)])
    own(pdf, annot, e)


def can_make_decorative(elem):
    refs = content_refs(elem)
    return bool(refs) and len(refs) == len(kids(elem)) and all(
        pg is not None and not stm for pg, _, stm in refs)


def make_decorative(pdf, elem):
    """Hide an element from screen readers by turning its content into an artifact."""
    if not can_make_decorative(elem):
        raise ValueError("this item sits inside an embedded graphic or has nested parts")
    by_page = {}
    for pg, mcid, _ in content_refs(elem):
        by_page.setdefault(pg.objgen, (pg, set()))[1].add(mcid)
    for pg, mcids in by_page.values():
        page = pikepdf.Page(pg)
        props = page.resources.get("/Properties", {})
        out = []
        for ins in pikepdf.parse_content_stream(page):
            if str(ins.operator) == "BDC":
                d = ins.operands[1]
                d = props.get(str(d)) if isinstance(d, Name) else d
                if isinstance(d, Dictionary) and int(d.get("/MCID", -1)) in mcids:
                    ins = pikepdf.ContentStreamInstruction([Name.Artifact], Operator("BMC"))
            out.append(ins)
        page.obj.Contents = pdf.make_stream(pikepdf.unparse_content_stream(out))
        entry = _parent_entry(pdf, int(pg.get("/StructParents", -1)))
        if isinstance(entry, Array):
            for m in mcids:
                if m < len(entry):
                    entry[m] = None
    detach(elem)


def _same(a, b):
    return isinstance(a, Dictionary) and a.is_indirect and a.objgen == b.objgen


def detach(elem):
    parent = elem.P
    left = [k for k in kids(parent) if not _same(k, elem)]
    if len(left) == len(kids(parent)):
        raise ValueError("could not find this item under its parent")
    if left:
        parent.K = Array(left)
    elif is_elem(parent) and kind(parent) not in ("Document", "TD", "TH"):
        detach(parent)  # an empty wrapper is an error too
    elif "/K" in parent:
        del parent["/K"]


def reorder(elems):
    """Put sibling elements in the given order, using the places they already hold."""
    parent = elems[0].P
    sibs = kids(parent)
    slots = [n for n, k in enumerate(sibs) if any(_same(k, e) for e in elems)]
    if len(slots) != len(elems):
        raise ValueError("these items do not share one parent")
    for slot, e in zip(slots, elems):
        sibs[slot] = e
    parent.K = Array(sibs)


def set_alt(elem, text):
    elem.Alt = String(text)
