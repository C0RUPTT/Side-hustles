import hashlib
import json

import pikepdf
import pytest
from pikepdf import Array, Dictionary, Name

import layout
import pdf_fixer
import review
import tags


def make(path, *lines, extra=b""):
    """A one-page PDF with (x, y, text) lines, y measured from the bottom."""
    pdf = pikepdf.new()
    page = pdf.add_blank_page(page_size=(600, 800))
    page.obj.Resources = Dictionary(Font=Dictionary(F1=pdf.make_indirect(Dictionary(
        Type=Name.Font, Subtype=Name.Type1, BaseFont=Name.Helvetica, Encoding=Name.WinAnsiEncoding))))
    body = b"".join(b"BT /F1 12 Tf %d %d Td (%s) Tj ET\n" % (x, y, t.encode()) for x, y, t in lines)
    page.obj.Contents = pdf.make_stream(extra + body)
    pdf.save(path)
    return path


def lay(tmp_path, src, *regions, name="out.pdf"):
    out = tmp_path / name
    layout.tag(src, {"pages": [list(regions)]}, out, tmp_path / "marks.pdf")
    return out


def reg(kind, *box, **more):
    return {"type": kind, "box": list(box), **more}


@pytest.fixture
def two_columns(tmp_path):
    return make(tmp_path / "in.pdf", (300, 700, "Right"), (50, 700, "Left"), (50, 750, "Title"),
                extra=b"1 0 0 rg 50 100 80 80 re f\n")


COLUMNS = [reg("H1", 40, 30, 590, 60), reg("P", 40, 80, 200, 110), reg("P", 290, 80, 400, 110)]


def test_layout_sets_order_and_keeps_look(tmp_path, two_columns):
    out = lay(tmp_path, two_columns, *COLUMNS, reg("Figure", 40, 610, 140, 710, alt="A red square"))
    assert [(i["kind"], i["text"]) for i in review.collect(out)] == [
        ("H1", "Title"), ("P", "Left"), ("P", "Right"), ("Figure", "")]
    pdf_fixer.same_look(two_columns, out)


def test_layout_refuses_missed_text_and_junk_alt(tmp_path, two_columns):
    with pytest.raises(ValueError, match="Right"):
        lay(tmp_path, two_columns, *COLUMNS[:2])
    with pytest.raises(ValueError, match="description"):
        lay(tmp_path, two_columns, *COLUMNS, reg("Figure", 40, 610, 140, 710, alt="image 3"))


def test_layout_table_and_bullets(tmp_path):
    src = make(tmp_path / "t.pdf", (50, 700, "Fee"), (200, 700, "Cost"), (50, 680, "Permit"), (200, 680, "$5"),
               (50, 600, "*"), (70, 600, "Item"))
    out = lay(tmp_path, src, reg("Table", 40, 80, 300, 130, cols=[150], rows=[106]), reg("LI", 40, 185, 300, 210))
    table, item = review.collect(out)
    assert table["rows"] == [[(True, "Fee"), (True, "Cost")], [(False, "Permit"), (False, "$5")]]
    assert item["text"] == "\u2022 Item"


def test_strip_tags_keeps_page_the_same(tmp_path, two_columns):
    tagged = lay(tmp_path, two_columns, *COLUMNS)
    bare = tmp_path / "bare.pdf"
    with pikepdf.open(tagged) as pdf:
        tags.strip_tags(pdf)
        pdf.save(bare)
    with pikepdf.open(bare) as pdf:
        assert not tags.elements(pdf) and b"BDC" not in pdf.pages[0].Contents.read_bytes()
    pdf_fixer.same_look(two_columns, bare)


def test_same_look_catches_changes(tmp_path):
    a = make(tmp_path / "a.pdf", (50, 700, "Total $100"))
    with pytest.raises(RuntimeError):
        pdf_fixer.same_look(a, make(tmp_path / "b.pdf", (50, 700, "Total $900")))
    with pytest.raises(RuntimeError):
        pdf_fixer.same_look(a, make(tmp_path / "c.pdf", (50, 700, "Total $100"), extra=b"0 0 90 90 re f\n"))


@pytest.mark.parametrize("alt,junk", [("image 12", True), ("", True), (None, True), ("IMG_0042.jpg", True), ("Logo", True),
                                      ("City logo", False), ("Image of a fire truck", False), ("X", False)])
def test_junk_alt(alt, junk):
    assert tags.is_junk_alt(alt) is junk


def test_heading_levels():
    hs = [Dictionary(S=Name("/" + h)) for h in ("H2", "H4", "H4", "H2", "H3", "H1")]
    tags.fix_heading_levels(hs)
    assert [tags.kind(h) for h in hs] == ["H1", "H2", "H2", "H1", "H2", "H1"]


def test_repair_removes_fake_descriptions(tmp_path, two_columns):
    out = lay(tmp_path, two_columns, *COLUMNS, reg("Figure", 40, 610, 140, 710, alt="A red square"))
    with pikepdf.open(out) as pdf:
        fig = next(e for e in tags.elements(pdf) if tags.kind(e) == "Figure")
        fig.Alt = pikepdf.String("image 1")
        pdf_fixer.repair(pdf, "T", "en-US")
        assert "/Alt" not in fig


def decide(tmp_path, pdf, **more):
    f = tmp_path / "d.json"
    f.write_text(json.dumps({"sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(), **more}))
    return f


def test_apply_review(tmp_path, two_columns, monkeypatch):
    monkeypatch.setattr(pdf_fixer, "failed_rules", lambda p: [("5", 1, "")])
    src = lay(tmp_path, two_columns, *COLUMNS, reg("Figure", 40, 610, 140, 710, alt="A red square"))
    title, left, right, fig = (str(i["id"]) for i in review.collect(src))
    d = decide(tmp_path, src, order=[[title, right, left, fig]], confirmed=True,
               items={left: {"type": "H2"}, fig: {"decorative": True}})
    out = pdf_fixer.apply(src, d, tmp_path / "final.pdf")
    assert [(i["kind"], i["text"]) for i in review.collect(out)] == [("H1", "Title"), ("P", "Right"), ("H2", "Left")]
    with pikepdf.open(out) as pdf, pdf.open_metadata() as meta:
        assert meta["{%s}part" % pdf_fixer.UA] == "1"


def test_apply_never_labels_unconfirmed_or_wrong_file(tmp_path, two_columns, monkeypatch):
    monkeypatch.setattr(pdf_fixer, "failed_rules", lambda p: [("5", 1, "")])
    src = lay(tmp_path, two_columns, *COLUMNS)
    out = pdf_fixer.apply(src, decide(tmp_path, src, confirmed=False), tmp_path / "final.pdf")
    assert b"pdfuaid" not in out.read_bytes()
    with pikepdf.open(out) as pdf, pdf.open_metadata() as meta:
        assert "{%s}part" % pdf_fixer.UA not in meta
    with pytest.raises(RuntimeError, match="different version"):
        pdf_fixer.apply(two_columns, decide(tmp_path, src))


def test_review_page_escapes_document_text(tmp_path):
    src = make(tmp_path / "x.pdf", (50, 700, "<script>alert\\(1\\)</script>"))
    page = review.build(lay(tmp_path, src, reg("P", 40, 80, 400, 110))).read_text()
    assert "<script>alert" not in page and "&lt;script&gt;alert" in page


def test_jumbled(monkeypatch):
    def fake(*boxes):
        monkeypatch.setattr(review, "collect", lambda p: [{"kind": "P", "text": "x", "page": 0, "box": b} for b in boxes])
        return review.jumbled("f")
    assert fake([0, 0, 10, 10], [0, 20, 10, 30], [0, 40, 10, 50]) == []
    assert fake([0, 0, 100, 100], [0, 10, 50, 20], [0, 30, 50, 40]) == [1]


def test_table_with_merged_cells(tmp_path):
    src = make(tmp_path / "t.pdf", (100, 700, "Fees"), (50, 680, "A"), (200, 680, "B"))
    out = lay(tmp_path, src, reg("Table", 40, 80, 300, 130, cols=[150], rows=[106], spans=[[0, 0, 1, 2]]))
    assert review.collect(out)[0]["rows"] == [[(True, "Fees")], [(False, "A"), (False, "B")]]


def test_missing_font_is_embedded_without_moving_text(tmp_path, two_columns):
    if not pdf_fixer.fonts.find("LiberationSans-Regular.ttf"):
        pytest.skip("Liberation fonts not installed")
    out = tmp_path / "f.pdf"
    with pikepdf.open(two_columns) as pdf:
        assert pdf_fixer.fonts.embed(pdf) == (1, [])
        pdf.save(out)
    pdf_fixer.same_look(two_columns, out, allow=0.03)


@pytest.mark.parametrize("name,want", [("/ABCDEF+Arial-BoldMT", "LiberationSans-Bold.ttf"), ("/TimesNewRomanPS-BoldItalicMT", "LiberationSerif-BoldItalic.ttf"),
                                       ("/Helvetica", "LiberationSans-Regular.ttf"), ("/ArialNarrow", None), ("/Garamond", None)])
def test_font_match(name, want):
    assert pdf_fixer.fonts.match(name) == want


def test_glued_labels():
    assert review.is_glued("Nameofclaimant") and review.is_glued("Countywherehomeislocated")
    assert not review.is_glued("Name of claimant") and not review.is_glued("Telecommunications provider") and not review.is_glued("City")
    assert not review.is_glued("Acknowledgement", review.page_words("Sign the acknowledgement."))


def test_draft_reads_columns_in_order(tmp_path):
    src = make(tmp_path / "d.pdf", *[(50, 700 - 14 * i, f"left words {i} here") for i in range(4)],
               *[(330, 700 - 14 * i, f"right words {i} here") for i in range(4)])
    regions = json.loads(pdf_fixer.draft.build(src, tmp_path / "d").read_text())["pages"][0]
    assert [r["note"].split()[0] for r in regions] == ["left", "right"]
    lay(tmp_path, src, *regions)


def test_layers_and_font_maps_are_completed():
    with pikepdf.new() as pdf:
        pdf.add_blank_page()
        pdf.Root.StructTreeRoot = Dictionary(Type=Name.StructTreeRoot, K=Array())
        pdf.Root.OCProperties = Dictionary(OCGs=Array(), D=Dictionary())
        pdf.Root.F = pdf.make_indirect(Dictionary(Type=Name.Font, Subtype=Name.CIDFontType2,
                                                  FontDescriptor=Dictionary(FontFile2=pdf.make_stream(b""))))
        pdf_fixer.repair(pdf, "T", "en-US")
        assert str(pdf.Root.OCProperties.D.Name) == "Layers 1"
        assert pdf.Root.F.CIDToGIDMap == Name.Identity


def test_bullet_is_found_past_a_wrapped_line_further_left(tmp_path):
    src = make(tmp_path / "b.pdf", (60, 700, "*"), (75, 700, "Clackamas"), (55, 686, "      County"))
    out = lay(tmp_path, src, reg("LI", 50, 85, 200, 115))
    assert review.collect(out)[0]["text"].split() == ["\u2022", "Clackamas", "County"]


def test_spaces_drawn_on_their_own_are_kept(tmp_path):
    src = make(tmp_path / "s.pdf", (50, 700, "operates"), (98, 700, " "), (102, 700, "136"), (123, 700, " "), (127, 700, "trucks"))
    item = review.collect(lay(tmp_path, src, reg("P", 40, 85, 300, 115)))[0]
    assert (item["text"], item["glued"]) == ("operates 136 trucks", 0)


def test_missing_spaces_and_dots_are_found_and_fixed(tmp_path):
    src = make(tmp_path / "s.pdf", (50, 700, "Team in"), (50, 680, "683"), (50, 660, "Fire........1,262"))
    out = lay(tmp_path, src, reg("P", 40, 85, 300, 145))
    assert review.collect(out)[0]["glued"] == 2
    fixed = tmp_path / "f.pdf"
    with pikepdf.open(out) as pdf:
        assert pdf_fixer.clear_speech(pdf, out) == 2
        pdf.save(fixed)
    item = review.collect(fixed)[0]
    assert (item["text"], item["glued"]) == ("Team in 683 Fire 1,262", 0)
    pdf_fixer.same_look(out, fixed)


def test_reading_order_is_kept_when_content_is_mixed(tmp_path):
    src = make(tmp_path / "s.pdf", (50, 700, "one"), (50, 680, "two"), (50, 660, " three"))
    out = lay(tmp_path, src, reg("P", 40, 85, 300, 145))
    with pikepdf.open(out, allow_overwriting_input=True) as pdf:
        pdf_fixer.clear_speech(pdf, out)
        pdf.save(out)
    assert review.collect(out)[0]["text"] == "one two three"
