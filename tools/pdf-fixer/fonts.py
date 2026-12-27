"""Embed missing Arial, Times and Courier fonts using the free Liberation fonts.

Liberation is made with the same letter widths as those three, so text does not move.
"""
import io
import re
from pathlib import Path

import pikepdf
from fontTools import agl, subset
from fontTools.ttLib import TTFont
from pikepdf import Array, Dictionary, Name

FOLDERS = ("/usr/share/fonts", "/usr/local/share/fonts", "/Library/Fonts", "~/Library/Fonts", "~/.fonts",
           "~/.local/share/fonts", "C:/Windows/Fonts", "~/AppData/Local/Microsoft/Windows/Fonts")
FAMILIES = (("Sans", r"arial(?!narrow|black|unicode|rounded)|helvetica(?!neue|condensed|narrow)"),
            ("Serif", r"timesnewroman|times(?=$|-|,|roman|bold|ital)"), ("Mono", r"couriernew|courier"))


def match(base):
    """Liberation file name for a PDF font name, or None if there is no safe stand-in."""
    name = re.sub(r"^[A-Z]{6}\+", "", base.lstrip("/")).replace(" ", "")
    for family, pattern in FAMILIES:
        if re.match(pattern, name, re.I):
            bold, slant = re.search("bold|black", name, re.I), re.search("italic|oblique", name, re.I)
            return f"Liberation{family}-{'Bold' if bold else ''}{'Italic' if slant else ''}{'' if bold or slant else 'Regular'}.ttf"
    return None


def find(name):
    for folder in FOLDERS:
        folder = Path(folder).expanduser()
        if folder.is_dir():
            for hit in folder.rglob(name):
                return hit
    return None


def encoding(font):
    """{code: character} or None when we can't be sure what the codes mean."""
    enc = font.get("/Encoding")
    base = enc if isinstance(enc, Name) else enc.get("/BaseEncoding") if isinstance(enc, Dictionary) else None
    codec = {"/WinAnsiEncoding": "cp1252", "/MacRomanEncoding": "mac_roman"}.get(str(base))
    if codec is None and not (isinstance(enc, Dictionary) and "/Differences" in enc):
        return None
    chars = {c: bytes([c]).decode(codec or "cp1252", "ignore") for c in range(32, 256)}
    if isinstance(enc, Dictionary):
        code = 0
        for d in enc.get("/Differences", []):
            if isinstance(d, Name):
                chars[code] = agl.toUnicode(str(d)[1:])
                code += 1
            else:
                code = int(d)
    return {c: t for c, t in chars.items() if len(t) == 1}


def embed(pdf):
    """Returns (number embedded, names that could not be)."""
    done, left = 0, set()
    for font in list(pdf.objects):
        if not (isinstance(font, Dictionary) and font.get("/Type") == Name.Font
                and font.get("/Subtype") in (Name.TrueType, Name.Type1)):
            continue
        desc = font.get("/FontDescriptor", Dictionary())
        if any(k in desc for k in ("/FontFile", "/FontFile2", "/FontFile3")):
            continue
        base = str(font.get("/BaseFont", "/?"))
        wanted, chars = match(base), encoding(font)
        path = find(wanted) if wanted and chars else None
        if path is None:
            left.add(base[1:])
            continue
        tt = TTFont(path)
        cmap, hmtx, scale = tt.getBestCmap(), tt["hmtx"], 1000 / tt["head"].unitsPerEm

        def width(code):
            glyph = cmap.get(ord(chars[code])) if code in chars else None
            return round(hmtx[glyph][0] * scale) if glyph else 0

        if isinstance(font.get("/Encoding"), Dictionary) and "/BaseEncoding" not in font.Encoding:
            font.Encoding.BaseEncoding = Name.WinAnsiEncoding
        first = int(font.get("/FirstChar", 32))
        old = [float(w) for w in font.get("/Widths", [])]
        if any(w and width(first + i) and abs(w - width(first + i)) > 3 for i, w in enumerate(old)):
            left.add(base[1:])  # a different design: swapping it would move the text
            continue
        last = first + len(old) - 1 if old else 255
        opts = subset.Options(glyph_names=False, notdef_outline=True, layout_features=[], drop_tables=subset.Options().drop_tables + ["FFTM"])
        cut = subset.Subsetter(opts)
        cut.populate(unicodes=[ord(t) for t in chars.values()])
        cut.subset(tt)
        data = io.BytesIO()
        tt.save(data)
        name = Name("/" + "LIBERA+" + wanted[:-4])
        head, hhea = tt["head"], tt["hhea"]
        font.FontDescriptor = pdf.make_indirect(Dictionary(
            Type=Name.FontDescriptor, FontName=name, Flags=32,
            FontBBox=Array([round(v * scale) for v in (head.xMin, head.yMin, head.xMax, head.yMax)]),
            ItalicAngle=-12 if "Italic" in wanted else 0, Ascent=round(hhea.ascent * scale),
            Descent=round(hhea.descent * scale), CapHeight=729, StemV=140 if "Bold" in wanted else 80,
            FontFile2=pdf.make_stream(data.getvalue(), Length1=len(data.getvalue()))))
        font.Subtype, font.BaseFont = Name.TrueType, name
        font.FirstChar, font.LastChar = first, last
        font.Widths = Array([width(c) for c in range(first, last + 1)])
        done += 1
    return done, sorted(left)
