# PDF fixer

Makes PDFs readable by screen readers, with free tools only.

```
pip install -r requirements.txt     # also Java and Liberation fonts; scans also need tesseract and ghostscript
python pdf_fixer.py check  folder/
python pdf_fixer.py fix    rates.pdf --title "Water Rates 2026"
python pdf_fixer.py draft  flyer.pdf                   # only for jumbled pages
python pdf_fixer.py review fixed/rates_fixed.pdf       # open the page it makes in a browser
python pdf_fixer.py apply  fixed/rates_fixed.pdf rates_fixed_decisions.json
```

1. **check** runs veraPDF plus our own checks for things it misses: useless image descriptions
   ("image 12"), jumbled reading order, scans, unlabelled form fields, tables without headers,
   and words that run together when read aloud.
2. **fix** tags the file and repairs what is safe to repair. Originals are never changed, and the
   result is thrown away if any page looks different or any text changed.
   - `--retag` replaces bad existing tags. Compare both ways: good existing tags are worth keeping.
   - `--layout file.json` tags from hand-marked regions. Use it when check says "jumbled".
     **draft** writes a first version of that file, plus page pictures with numbered boxes. It is a
     starting point: fix wrong types, write the picture descriptions and check the order. The format
     is at the top of `layout.py`.
   - Missing Arial, Times and Courier fonts are replaced with the free Liberation fonts, which have
     the same letter widths. Letter edges can change slightly, so compare the pages.
3. **review** shows what will be read aloud, in order, next to the page. Form field labels can be
   edited there; red ones are guesses.
4. **apply** writes the decisions. The PDF/UA label is only added when every check passes and the
   reviewer ticked the screen reader box.

Passing every machine check does not prove a PDF is accessible, so never promise a client
"fully compliant".

## Known gaps
- Words can still run together in tables of contents made of links; check reports them.
- Other missing fonts (ZapfDingbats, Arial Narrow and so on), and fonts with no text mapping, are
  reported but not fixed.
- When existing tags are kept, text they left out is reported but not placed. Use `--retag`.
- Drafts do not detect merged cells (add `spans` by hand) and treat map labels as text.
- Tables inside tables are not supported in layouts.
- Very large drawings can take minutes. `requirements.txt` pins the tagger because newer
  versions dropped this feature.

Tests: `python -m pytest`
