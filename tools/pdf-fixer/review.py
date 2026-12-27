"""Build a web page where a person checks what a screen reader will say, in order."""
import hashlib
import html
import json
from pathlib import Path

import pdfplumber
import pikepdf
import pypdfium2 as pdfium

import tags

BLOCKS = set(tags.HEADINGS) | {"H", "P", "LI", "Caption", "Note", "BlockQuote", "TOCI", "Figure", "Table", "Formula"}
SCALE = 1.3


def page_text(path):
    """{(page index, mcid): [text, x0, top, x1, bottom, first character, last character]}"""
    found = {}
    with pdfplumber.open(path) as doc:
        for n, page in enumerate(doc.pages):
            last = {}
            for ch in page.chars:
                m = ch.get("mcid")
                if m is None:
                    continue
                t = found.setdefault((n, m), ["", ch["x0"], ch["top"], ch["x1"], ch["bottom"], ch, ch])
                prev = last.get(m)
                if prev and (abs(ch["top"] - prev["top"]) > 3 or ch["x0"] - prev["x1"] > ch["size"] * .2) \
                        and not t[0].endswith(" "):
                    t[0] += " "
                t[0] += ch["text"]
                t[1:5] = [min(t[1], ch["x0"]), min(t[2], ch["top"]), max(t[3], ch["x1"]), max(t[4], ch["bottom"])]
                last[m] = t[6] = ch
            page.close()
    return found


def runs_together(a, b):
    """True when the page shows a space or a new line between two pieces, but neither contains one."""
    if not a[0] or not b[0] or not a[0][-1].isalnum() or not b[0][0].isalnum():
        return False
    p, q = a[6], b[5]
    height = min(p["bottom"] - p["top"], q["bottom"] - q["top"])
    same_line = min(p["bottom"], q["bottom"]) - max(p["top"], q["top"]) > .4 * height
    return not same_line or q["x0"] - p["x1"] > .1 * height


def is_glued(label, words=()):
    """True for labels like "Nameofclaimant" that lost their spaces. words: real words on the page."""
    text = "".join(c for c in str(label or "") if c.isprintable()).strip()
    bare = text.strip(".:;,*()").lower()
    return " " not in text and len(bare) >= 14 and bare not in words


def page_words(text):
    return {w.strip(".:;,*()").lower() for w in text.split()}


def suggest_label(old, page, rect):
    """Best guess for a field label: respaced from the page, else the nearest text."""
    words = page.extract_words(x_tolerance=2)
    bare = "".join(str(old or "").split())
    if bare:
        joined, starts = "", {}
        for i, w in enumerate(words):
            starts[len(joined)] = i
            joined += w["text"]
        at = joined.find(bare)
        while at >= 0:
            if at in starts:
                out, size = [], 0
                for w in words[starts[at]:]:
                    out.append(w["text"])
                    size += len(w["text"])
                    if size >= len(bare):
                        return " ".join(out)
            at = joined.find(bare, at + 1)
        return str(old).strip()
    x0, top, x1, bottom = rect
    small = x1 - x0 < 25  # a tick box: its label is usually on the right
    side = [w for w in words if min(w["bottom"], bottom) - max(w["top"], top) > 2
            and (0 <= w["x0"] - x1 < 250 if small else 0 <= x0 - w["x1"] < 150)]
    if not side:
        side = [w for w in words if 0 <= top - w["bottom"] < 14 and w["x1"] > x0 and w["x0"] < x1]
    return " ".join(w["text"] for w in side[:12] if small) or " ".join(w["text"] for w in side[-8:])


def fields(path):
    import pdf_fixer
    out = []
    with pikepdf.open(path) as pdf, pdfplumber.open(path) as doc:
        spot = {}
        for n, p in enumerate(pdf.pages):
            for a in p.obj.get("/Annots", []):
                spot[a.objgen] = (n, [float(v) for v in a.get("/Rect", [0, 0, 0, 0])], p.cropbox)
        for i, f in enumerate(pdf_fixer.form_fields(pdf)):
            n, r, crop = next((spot[x.objgen] for x in [f] + list(f.get("/Kids", [])) if x.objgen in spot), (None, None, None))
            old = str(f.get("/TU", ""))
            guess = old
            if n is not None and (not old or is_glued(old, page_words(doc.pages[n].extract_text(x_tolerance=2) or ""))):
                x, y = float(crop[0]), float(crop[3])
                guess = suggest_label(old, doc.pages[n], (r[0] - x, y - r[3], r[2] - x, y - r[1]))
            out.append({"i": i, "page": n, "old": old, "guess": guess})
    return out


def bbox_attr(elem):
    a = elem.get("/A")
    for x in (list(a) if isinstance(a, pikepdf.Array) else [a]):
        if isinstance(x, pikepdf.Dictionary) and "/BBox" in x:
            return [float(v) for v in x.BBox]
    return None


def collect(path):
    """What to show, in reading order."""
    text = page_text(path)
    items = []
    with pikepdf.open(path) as pdf:
        page_no = {p.obj.objgen: n for n, p in enumerate(pdf.pages)}
        elems = tags.elements(pdf)
        ids = {e.objgen: i for i, e in enumerate(elems) if e.is_indirect}

        # The same number can be used on the page and inside embedded graphics. Text is
        # only trusted when exactly one of them uses it.
        users = {}
        for e in elems:
            for k in tags.kids(e):
                mcr = isinstance(k, pikepdf.Dictionary) and "/MCID" in k and "/S" not in k
                if mcr or isinstance(k, int):
                    pg = (k.get("/Pg") if mcr else None) or e.get("/Pg")
                    if pg is not None:
                        users.setdefault((page_no.get(pg.objgen), int(k.MCID) if mcr else int(k)), set()).add(
                            k.Stm.objgen if mcr and "/Stm" in k else None)

        def read(e):
            words, box, page, unclear, glued, last = [], None, None, False, 0, None
            spoken = {}  # ActualText replaces what the font says
            stack = [(e, None)]
            while stack:
                x, refs = stack.pop()
                if refs is None:  # an element: take its children strictly in order
                    stack.extend((x, [k]) if not tags.is_elem(k) else (k, None) for k in reversed(tags.kids(x)))
                else:
                    for pg, mcid, stm in tags.content_refs(x, refs):
                        n = page_no.get(pg.objgen) if pg is not None else None
                        page = n if page is None else page
                        unclear |= stm
                        hit = None if stm and len(users.get((n, mcid), ())) != 1 else text.get((n, mcid))
                        if hit:
                            block = x
                            while tags.kind(block) in ("Span", "Link") and tags.is_elem(block.get("/P")):
                                block = block.P
                            new = last is None or last[0] != block.objgen  # a new block is read separately
                            said = hit[0]
                            if "/ActualText" in x:
                                said = "" if x.objgen in spoken else str(x.ActualText)
                                spoken[x.objgen] = True
                            if new and words:
                                words.append(" ")
                            elif not new and said:
                                glued += runs_together(last[1], [said] + hit[1:])
                            if said:
                                words.append(said)
                                last = (block.objgen, [said] + hit[1:])
                            if n == page:
                                b = hit[1:5]
                                box = b if box is None else [min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3])]
            return " ".join("".join(words).split()), box, page, unclear, glued

        def walk(e):
            k = tags.kind(e)
            if k in BLOCKS or tags.content_refs(e):
                words, box, page, unclear, glued = read(e)
                parent = e.get("/P")
                item = {"id": ids.get(e.objgen), "kind": k, "text": words, "box": box, "page": page,
                        "parent": ids.get(parent.objgen, -1) if parent is not None else -1,
                        "unclear": unclear and not words, "glued": glued if k != "Figure" else 0}
                if k == "Figure":
                    alt = str(e.get("/Alt", ""))
                    item.update(alt="" if tags.is_junk_alt(alt) else alt, rect=bbox_attr(e),
                                can_hide=tags.can_make_decorative(e))
                if k == "Table":
                    item["rows"] = [[(tags.kind(c) == "TH", read(c)[0]) for c in row] for row in tags.table_rows(e)]
                if item["id"] is not None:
                    items.append(item)
                if k in ("Figure", "Table"):
                    return
                for x in tags.kids(e):  # a picture inside a paragraph still needs its own entry
                    if tags.is_elem(x) and tags.kind(x) in ("Figure", "Table"):
                        walk(x)
                return
            for x in tags.kids(e):
                if tags.is_elem(x):
                    walk(x)

        for top in tags.kids(pdf.Root.StructTreeRoot):
            if tags.is_elem(top):
                walk(top)
    return items


def jumbled(path):
    """Pages where text blocks overlap a lot, a sign that unrelated text was merged."""
    pages = {}
    for it in collect(path):
        if it["kind"] not in ("Table", "Figure") and it["box"] and it["text"]:
            pages.setdefault(it["page"], []).append(it["box"])
    bad = []
    for n, boxes in sorted(pages.items()):
        hits = 0
        for i, a in enumerate(boxes):
            for b in boxes[i + 1:]:
                w, h = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
                if w > 0 and h > 0:
                    small = min((x[2] - x[0]) * (x[3] - x[1]) for x in (a, b))
                    hits += w * h > .4 * small
        if hits >= 2:
            bad.append(n + 1)
    return bad


def build(path):
    path = Path(path)
    out = path.with_name(path.stem + "_review")
    out.mkdir(exist_ok=True)
    items = collect(path)
    doc = pdfium.PdfDocument(path)
    pages = {}
    for n, page in enumerate(doc):
        pages[n] = page.render(scale=SCALE).to_pil().convert("RGB")
        pages[n].save(out / f"page{n + 1}.jpg", quality=75)
        for it in items:
            r = it.get("rect")
            if it["page"] == n and r:
                x0, y0 = page.get_cropbox()[0], page.get_cropbox()[3]
                box = [(r[0] - x0) * SCALE, (y0 - r[3]) * SCALE, (r[2] - x0) * SCALE, (y0 - r[1]) * SCALE]
                it["box"] = [v / SCALE for v in box]
                img = pages[n]
                box = [max(0, int(box[0]) - 3), max(0, int(box[1]) - 3), min(img.width, int(box[2]) + 4), min(img.height, int(box[3]) + 4)]
                if box[2] > box[0] and box[3] > box[1]:
                    img.crop(box).save(out / f"item{it['id']}.jpg", quality=85)
                    it["crop"] = f"item{it['id']}.jpg"
        pages[n] = (pages[n].width, pages[n].height)
    doc.close()
    e = html.escape
    rows, boxes = [], {}
    for num, it in enumerate(items, 1):
        i, k = it["id"], it["kind"]
        body = e(it["text"]) or ("<em>text inside an embedded graphic: compare with the page</em>" if it["unclear"] else "<em>no text</em>")
        if k == "Figure":
            crop = f'<img src="{it["crop"]}" alt="">' if it.get("crop") else "<em>no preview</em>"
            hide = (f'<label><input type="checkbox" data-f="decorative"> Decoration only</label>' if it["can_hide"]
                    else "<small>Can't be hidden here, so describe it.</small>")
            body = f'{crop}<label>Description <textarea data-f="alt">{e(it["alt"])}</textarea></label>{hide}'
        elif k == "Table":
            cells = "".join("<tr>" + "".join(f"<{'th' if h else 'td'}>{e(t)}</{'th' if h else 'td'}>" for h, t in r) + "</tr>" for r in it["rows"])
            body = (f'<div class="t"><table>{cells}</table></div><label>Header cells <select data-f="headers"><option value="">Leave as shown</option>'
                    '<option value="row">First row</option><option value="column">First column</option><option value="both">Both</option>'
                    '<option value="none">None</option></select></label>')
        elif k == "P" or k in tags.HEADINGS:
            body += '<label>Type <select data-f="type">' + "".join(
                f'<option value="{t}"{" selected" if t == k else ""}>{"Paragraph" if t == "P" else "Heading " + t[1]}</option>' for t in ("P",) + tags.HEADINGS) + "</select></label>"
        rows.append(f'<li data-id="{i}" data-parent="{it["parent"]}" data-page="{it["page"] or 0}" data-kind="{k}" tabindex="0"><b>{num}. {e(k)}</b> '
                    f'<button data-m="-1" aria-label="Move item {num} earlier">↑</button><button data-m="1" aria-label="Move item {num} later">↓</button><div>{body}</div></li>')
        if it["box"] and it["page"] is not None:
            w, h = pages[it["page"]]
            b = [v * SCALE for v in it["box"]]
            boxes.setdefault(it["page"], []).append(
                f'<i data-for="{i}" style="left:{b[0] / w:.2%};top:{b[1] / h:.2%};width:{(b[2] - b[0]) / w:.2%};height:{(b[3] - b[1]) / h:.2%}"><s>{num}</s></i>')
    form = "".join(f'<li data-field="{x["i"]}" class="{"todo" if x["guess"] != x["old"] or not x["old"] else ""}"><label>Page {(x["page"] or 0) + 1}, field {x["i"] + 1}'
                   f'{" (was: " + e(x["old"] or "nothing") + ")" if x["guess"] != x["old"] else ""}<input data-old="{e(x["old"])}" value="{e(x["guess"])}"></label></li>'
                   for x in fields(path))
    form = f"<h2>Form field labels</h2><p>What a screen reader says at each field. Red ones are guesses.</p><ul>{form}</ul>" if form else ""
    imgs = "".join(f'<div class="p" id="p{n}"><img loading="lazy" src="page{n + 1}.jpg" width="{w}" height="{h}" alt="Page {n + 1}">{"".join(boxes.get(n, []))}</div>' for n, (w, h) in pages.items())
    info = json.dumps({"sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "name": path.stem + "_decisions.json"})
    page = (TEMPLATE.replace("@@TITLE@@", e(path.name)).replace("@@INFO@@", info.replace("<", "\\u003c"))
            .replace("@@PAGES@@", imgs).replace("@@ROWS@@", "".join(rows)).replace("@@FORM@@", form))
    (out / "index.html").write_text(page, encoding="utf-8")
    return out / "index.html"


TEMPLATE = """<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Review @@TITLE@@</title><style>
body{margin:0;font:15px/1.45 system-ui,sans-serif;color:#1b1f24;background:#eceff1}
header{position:sticky;top:0;z-index:3;background:#fff;border-bottom:1px solid #b8c0c7;padding:10px 16px;display:flex;gap:16px;flex-wrap:wrap;align-items:center}
main{display:grid;grid-template-columns:1fr 1fr}main>div,section{height:calc(100vh - 62px);overflow:auto;padding:12px;box-sizing:border-box}
ol,ul{list-style:none;margin:0;padding:0}input:not([type]){width:100%;box-sizing:border-box;font:inherit}li{background:#fff;border:1px solid #cfd6db;border-radius:6px;padding:10px;margin-bottom:8px;cursor:pointer}
li.on{outline:3px solid #0b62c4}li.todo{border-left:6px solid #b3261e}li label{display:block;margin-top:6px}li img{max-width:100%;max-height:220px;border:1px solid #ccc;display:block}
textarea{width:100%;box-sizing:border-box;font:inherit;min-height:52px}.p{position:relative;margin:0 auto 12px}.p img{width:100%;height:auto;display:block}
.p i{position:absolute;border:1px solid rgba(11,98,196,.5)}.p i.on{border:3px solid #0b62c4;background:rgba(11,98,196,.15)}
.p s{position:absolute;left:0;top:-9px;background:#0b62c4;color:#fff;font:bold 10px/13px system-ui;padding:0 3px;text-decoration:none}
.t{overflow:auto;max-height:300px}table{border-collapse:collapse}td,th{border:1px solid #aaa;padding:3px 6px;text-align:left}th{background:#dce8f7}
@media(max-width:800px){main{grid-template-columns:1fr}main>div{height:45vh}section{height:50vh}}</style>
<header><strong>@@TITLE@@</strong><span id="left" role="status"></span><label><input type="checkbox" id="ok"> I checked the order here and listened with a screen reader</label><button id="save">Download decisions</button></header>
<main><div>@@PAGES@@</div><section><ol>@@ROWS@@</ol>@@FORM@@</section></main>
<script>
const info=@@INFO@@,key='pdf-review-'+info.sha256,ol=document.querySelector('ol'),lis=[...ol.children],$=s=>document.querySelector(s);
const first={},start=lis.map(l=>l.dataset.id).join();
lis.forEach(l=>l.querySelectorAll('[data-f]').forEach(f=>first[l.dataset.id+f.dataset.f]=val(f)));
function val(f){return f.type=='checkbox'?f.checked:f.value.trim()}
function data(){const items={},groups={};for(const l of ol.children){const d={};
 l.querySelectorAll('[data-f]').forEach(f=>{const v=val(f);if(v!==first[l.dataset.id+f.dataset.f])d[f.dataset.f]=v});
 if(d.decorative)delete d.alt;if(Object.keys(d).length)items[l.dataset.id]=d;(groups[l.dataset.parent]??=[]).push(l.dataset.id)}
 const was={};lis.forEach(l=>(was[l.dataset.parent]??=[]).push(l.dataset.id));
 const fields={};document.querySelectorAll('[data-field]').forEach(l=>{const f=l.querySelector('input');if(f.value.trim()!=f.dataset.old)fields[l.dataset.field]=f.value.trim()});
 return{sha256:info.sha256,items,fields,order:Object.keys(groups).filter(p=>groups[p].join()!=was[p].join()).map(p=>groups[p]),confirmed:$('#ok').checked}}
function todo(){let n=0;lis.forEach(l=>{if(l.dataset.kind!='Figure')return;const c=l.querySelector('[data-f=decorative]'),t=!l.querySelector('textarea').value.trim()&&!(c&&c.checked);l.classList.toggle('todo',t);n+=t});
 $('#left').textContent=n?n+' images still need a decision':'All images decided'}
function keep(){todo();try{localStorage[key]=JSON.stringify({d:data(),o:[...ol.children].map(l=>l.dataset.id)})}catch(e){}}
function show(id,scroll){document.querySelectorAll('.on').forEach(x=>x.classList.remove('on'));const l=ol.querySelector('li[data-id="'+id+'"]'),b=document.querySelector('i[data-for="'+id+'"]');l.classList.add('on');
 if(b)b.classList.add('on');if(scroll=='li')l.scrollIntoView({block:'center'});else(b||$('#p'+l.dataset.page))?.scrollIntoView({block:'center'})}
ol.addEventListener('click',e=>{const l=e.target.closest('li');if(!l)return;const m=e.target.dataset.m;
 if(m){let o=l;do o=m<0?o.previousElementSibling:o.nextElementSibling;while(o&&o.dataset.parent!=l.dataset.parent);if(o){m<0?o.before(l):o.after(l);keep()}e.target.focus()}show(l.dataset.id)});
ol.addEventListener('focusin',e=>{const l=e.target.closest('li');if(l&&!l.classList.contains('on'))show(l.dataset.id)});
$('main>div').addEventListener('click',e=>{const b=e.target.closest('i');if(b)show(b.dataset.for,'li')});
document.addEventListener('input',keep);
$('#save').onclick=()=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(data(),null,1)],{type:'application/json'}));a.download=info.name;a.click()};
try{const s=JSON.parse(localStorage[key]||'null');if(s){for(const i in s.d.fields||{})$('[data-field="'+i+'"] input').value=s.d.fields[i];s.o.forEach(id=>ol.append(lis.find(l=>l.dataset.id==id)));
 for(const id in s.d.items)for(const f in s.d.items[id]){const x=ol.querySelector('li[data-id="'+id+'"] [data-f="'+f+'"]');x.type=='checkbox'?x.checked=s.d.items[id][f]:x.value=s.d.items[id][f]}}}catch(e){}
todo();
</script></html>"""
