# PDF fixer

Checks PDFs for accessibility problems and does a free first-pass fix (tags, language, title).
A person still has to review image descriptions, tables, headings and reading order, so never
promise a client "fully compliant" from a clean report.

```
pip install -r requirements.txt      # also needs Java
python pdf_fixer.py check some_folder/
python pdf_fixer.py fix rates.pdf --title "Water Rates 2026"
```

Fixed copies go in `fixed/`; originals are never changed. Rule `[5]` (the PDF/UA label) always
stays on the failed list, because that label should only be added after the human review.
Scanned pages need OCR first, and form fields need labelling by hand.
