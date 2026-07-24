# pdf-tag - PDF Accessibility Tagging

Python scripts to add accessibility tags to any PDF file and verify the resulting tagged output, using [`pikepdf`](https://pikepdf.readthedocs.io/).

---

## Scripts

### `tag_pdf.py`
Tags any PDF with the accessibility metadata required by WCAG 2.1 and PDF/UA.

**What it applies:**

| Feature | Detail |
|---|---|
| `/MarkInfo` | `Marked: true` — signals a tagged PDF to assistive technology |
| `/Lang` | Language from options (default `en-US`) |
| `/ViewerPreferences` | `DisplayDocTitle: true` — screen readers announce the document title |
| `/Info /Title` | Title from options (default: filename stem) |
| `/StructTreeRoot` | Structure tree built from the `blocks` array in options |
| `/ParentTree` | MCID → struct element mapping for AT navigation |
| Page content stream | `BDC/EMC` marked-content sequences per logical block |

---

### `verify_tagged.py`
Verifies accessibility tags in any tagged PDF. Prints a pass/fail report for 10 required accessibility markers and exits with code `0` (all pass) or `1` (failures found).

**Checks performed:**
- `/Lang` present on catalog
- `/MarkInfo` with `Marked=true`
- `/ViewerPreferences` with `DisplayDocTitle=true`
- `/StructTreeRoot` present and correctly typed
- `/ParentTree` present on StructTreeRoot
- Root struct element has role `/Document`
- At least one child struct element exists
- `/Info /Title` present
- `/StructParents` on page 0

---

## Environment Setup

Requires Python 3 and `pikepdf`. A virtual environment is optional but highly recommended to avoid conflicts with system packages.

### Create the virtual environment (optional, first time only)

```bash
python3 -m venv .venv
```

### Install dependencies

With a virtual environment:
```bash
.venv/bin/pip install pikepdf
```

Or system-wide:
```bash
pip3 install pikepdf
```

### Verify installation

```bash
.venv/bin/python3 -c "import pikepdf; print(pikepdf.__version__)"
```

---

## Running the Scripts

All commands should be run from the project directory. If not using a virtual environment, replace `.venv/bin/python3` with `python3`.

### Tag a PDF

**Minimal (no options file)** — applies lang, MarkInfo, title, and a single paragraph block:

```bash
.venv/bin/python3 tag_pdf.py input.pdf output-tagged.pdf
```

**With a structure options file:**

```bash
.venv/bin/python3 tag_pdf.py input.pdf output-tagged.pdf options.json
```

Expected output:
```
Tagged PDF saved → output-tagged.pdf
```

### Verify a tagged PDF

```bash
.venv/bin/python3 verify_tagged.py output-tagged.pdf
```

Expected output (all passing):
```
Accessibility verification: output-tagged.pdf
============================================================
  PASS  /Lang present — en-US
  PASS  /MarkInfo Marked=true
  PASS  /ViewerPreferences DisplayDocTitle=true
  PASS  /StructTreeRoot present
  PASS  /StructTreeRoot /Type=/StructTreeRoot
  PASS  /ParentTree present on StructTreeRoot
  PASS  Root struct elem role=/Document
  PASS  At least one child struct element — N children
  PASS  /Info /Title present
  PASS  /StructParents on page 0

Result: ALL CHECKS PASSED (10 checks)
```

Exit code `0` = all checks passed. Exit code `1` = one or more failures.

### Preview more struct elements

```bash
.venv/bin/python3 verify_tagged.py output-tagged.pdf --preview 20
```

---

## options.json Reference

The options file controls document metadata and the logical structure tree.

```json
{
  "title":   "My Document Title",
  "subject": "Optional subject or description",
  "lang":    "en-US",
  "blocks": [
    ["Document", null, null],
    ["H1",       0,    "Main heading text"],
    ["H2",       1,    "Section heading"],
    ["P",        2,    "Paragraph description"],
    ["Table",    3,    "Table description"],
    ["L",        4,    "List description"]
  ]
}
```

**Block format:** `[role, mcid, alt-text]`

- The first block must always be `["Document", null, null]`.
- `mcid` must be a unique integer starting from `0` for each tagged element; use `null` only for the root Document block.
- `alt-text` is written as `/Alt` on the struct element and should describe the content of that block.

**Supported roles** (PDF standard structure types):

| Category | Roles |
|---|---|
| Document | `Document`, `Part`, `Art`, `Sect`, `Div` |
| Headings | `H`, `H1`, `H2`, `H3`, `H4`, `H5`, `H6` |
| Block-level | `P`, `BlockQuote`, `Caption`, `Index` |
| Lists | `L`, `LI`, `Lbl`, `LBody` |
| Tables | `Table`, `TR`, `TH`, `TD`, `THead`, `TBody`, `TFoot` |
| Inline | `Span`, `Quote`, `Note`, `Reference`, `Code`, `Link` |
| Special | `Figure`, `Formula`, `Form`, `TOC`, `TOCI` |

---

## Examples

The `examples/` directory contains a sample PDF and options file to try the scripts immediately:

- `examples/BrowserStack_Overview.pdf` — source (untagged) PDF
- `examples/BrowserStack_Overview-tagged.pdf` — pre-tagged output for reference
- `examples/options-BrowserStack_Overview.json` — options file used to produce the tagged output

**Tag the example PDF:**
```bash
.venv/bin/python3 tag_pdf.py examples/BrowserStack_Overview.pdf examples/BrowserStack_Overview-tagged.pdf examples/options-BrowserStack_Overview.json
```

**Verify the example output:**
```bash
.venv/bin/python3 verify_tagged.py examples/BrowserStack_Overview-tagged.pdf
```

---

## Further Validation

For full PDF/UA compliance validation, open the tagged PDF in:

- **[BrowserStack PDF Scanner](https://www.browserstack.com/docs/accessibility/pdf-scanner)** - PDF Accessibility Check Scanner based on PDF/UA-2 and WCAG 2.2 accessibility standards.

---

## File Overview

```
pdf-tag/
├── tag_pdf.py                   # Tagger — any PDF + optional options.json
├── verify_tagged.py             # Verifier — any tagged PDF
├── README.md                    # This file
└── examples/
    ├── BrowserStack_Overview.pdf          # Sample source PDF
    ├── BrowserStack_Overview-tagged.pdf   # Sample tagged output
    └── options-BrowserStack_Overview.json # Sample options file
```