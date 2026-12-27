# PDF fixer

Makes PDFs readable by screen readers, with free tools only.

```
pip install -r requirements.txt     # also Java; scans also need tesseract and ghostscript
python pdf_fixer.py check  folder/
python pdf_fixer.py fix    rates.pdf --title "Water Rates 2026"
python pdf_fixer.py review fixed/rates_fixed.pdf       # open the page it makes in a browser
python pdf_fixer.py apply  fixed/rates_fixed.pdf rates_fixed_decisions.json
```

1. **check** runs veraPDF plus our own checks for things it misses: useless image descriptions
   ("image 12"), jumbled reading order, scans, unlabelled form fields, tables without headers.
2. **fix** tags the file and repairs what is safe to repair. Originals are never changed, and the
   result is thrown away if any page looks different or any text changed.
   - `--retag` replaces bad existing tags. Compare both ways: good existing tags are worth keeping.
   - `--layout file.json` tags from hand-marked regions. Use it when check says "jumbled".
     The format is described at the top of `layout.py`.
3. **review** shows what will be read aloud, in order, next to the page.
4. **apply** writes the decisions. The PDF/UA label is only added when every check passes and the
   reviewer ticked the screen reader box.

Passing every machine check does not prove a PDF is accessible, so never promise a client
"fully compliant".

## Known gaps
- Fonts that are not embedded, or have no text mapping, are reported but not fixed.
- Form fields are reported but must be labelled in another program.
- Merged table cells and tables inside tables are not supported in layouts.
- Very large drawings can take minutes. `requirements.txt` pins the tagger because newer
  versions dropped this feature.

Tests: `python -m pytest`
