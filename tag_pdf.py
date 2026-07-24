"""
tag_pdf_generic.py — Add PDF accessibility tags to any PDF file.

Usage:
    .venv/bin/python3 tag_pdf_generic.py <input.pdf> <output.pdf> [options.json]

Arguments:
    input.pdf     Path to the source (untagged) PDF.
    output.pdf    Path to write the tagged PDF.
    options.json  Optional JSON file describing document metadata and structure
                  blocks. If omitted, the script applies minimal document-level
                  tags only (lang, MarkInfo, ViewerPreferences, title from /Info)
                  and wraps the entire page content in a single Document block.

options.json schema
-------------------
{
  "title":    "Human-readable document title",
  "subject":  "Document subject / description",
  "lang":     "BCP-47 language tag, e.g. en-US",
  "blocks": [
    ["Document", null, null],
    ["H1",  0, "Main heading text (used as /Alt)"],
    ["H2",  1, "Section heading"],
    ["P",   2, "Paragraph description"],
    ["Table", 3, "Table description"],
    ["L",   4, "List description"]
  ]
}

Supported roles (PDF standard structure types):
    Document, Part, Art, Sect, Div, BlockQuote, Caption, TOC, TOCI, Index,
    NonStruct, Private, H, H1-H6, P, L, LI, Lbl, LBody,
    Table, TR, TH, TD, THead, TBody, TFoot,
    Span, Quote, Note, Reference, BibEntry, Code, Link, Annot,
    Ruby, RB, RT, RP, Warichu, WT, WP, Figure, Formula, Form

If no blocks are provided the script uses a single-block fallback:
    [("Document", None, None), ("P", 0, title)]
"""

import sys
import json
import pathlib
import pikepdf
from pikepdf import Dictionary, Array, Name, String


# ── Helpers ───────────────────────────────────────────────────────────────────

def _bool_obj(value: bool):
    return pikepdf.objects.Object.parse(b"true" if value else b"false")


def _null_obj():
    return pikepdf.objects.Object.parse(b"null")


def _read_page_bytes(page) -> bytes:
    """Concatenate all content streams for a page into a single bytes object."""
    raw = b""
    if "/Contents" not in page:
        return raw
    contents = page["/Contents"]
    if isinstance(contents, pikepdf.Array):
        for c in contents:
            raw += c.read_bytes()
    else:
        raw += contents.read_bytes()
    return raw


# ── Core tagging function ─────────────────────────────────────────────────────

def tag_pdf(src: str, dest: str, options: dict | None = None):
    """
    Open *src*, apply accessibility tags, and save to *dest*.

    Parameters
    ----------
    src : str
        Path to the input PDF.
    dest : str
        Path for the tagged output PDF.
    options : dict, optional
        Keys: title, subject, lang, blocks.
        See module docstring for the full schema.
    """
    options = options or {}
    lang    = options.get("lang", "en-US")
    title   = options.get("title", pathlib.Path(src).stem)
    subject = options.get("subject", "")
    blocks  = options.get("blocks", None)

    # Normalise blocks: list of (role, mcid, label) tuples
    if blocks is None:
        blocks = [("Document", None, None), ("P", 0, title)]
    else:
        blocks = [tuple(b) for b in blocks]

    # Ensure first block is Document root with mcid=None
    if not blocks or blocks[0][0] != "Document":
        blocks.insert(0, ("Document", None, None))

    pdf     = pikepdf.open(src)
    catalog = pdf.Root

    # ── 1. Document-level metadata ────────────────────────────────────────────
    catalog["/Lang"]              = String(lang)
    catalog["/MarkInfo"]          = Dictionary(Marked=_bool_obj(True))
    catalog["/ViewerPreferences"] = Dictionary(DisplayDocTitle=_bool_obj(True))

    if "/Info" not in pdf.trailer:
        pdf.trailer["/Info"] = pdf.make_indirect(Dictionary())
    info = pdf.trailer["/Info"]
    info["/Title"]   = String(title)
    info["/Lang"]    = String(lang)
    if subject:
        info["/Subject"] = String(subject)

    # ── 2. Build structure tree ───────────────────────────────────────────────
    # Work on the first page only; multi-page support can be added by iterating
    # pdf.pages and assigning /StructParents per page.
    page     = pdf.pages[0]
    page_ref = pdf.make_indirect(page.obj if hasattr(page, "obj") else page)

    struct_elems = []
    for role, mcid, label in blocks:
        d = pdf.make_indirect(Dictionary(
            Type=Name("/StructElem"),
            S=Name(f"/{role}"),
        ))
        if label:
            d["/Alt"] = String(str(label))
        struct_elems.append(d)

    root_elem = struct_elems[0]
    root_elem["/K"] = Array([e for e in struct_elems[1:]])

    for i, (role, mcid, label) in enumerate(blocks[1:], start=1):
        elem = struct_elems[i]
        elem["/P"] = root_elem
        if mcid is not None:
            elem["/K"] = Dictionary(
                Type=Name("/MCR"),
                Pg=page_ref,
                MCID=int(mcid),
            )

    # /ParentTree
    leaf_mcids = [(mcid, i) for i, (_, mcid, _) in enumerate(blocks) if mcid is not None]
    if leaf_mcids:
        max_mcid = max(m for m, _ in leaf_mcids)
        pt_array = Array([_null_obj()] * (max_mcid + 1))
        for mcid, block_idx in leaf_mcids:
            pt_array[int(mcid)] = struct_elems[block_idx]
        parent_tree = pdf.make_indirect(Dictionary(
            Nums=Array([0, pt_array]),
        ))
        next_key = max_mcid + 1
    else:
        parent_tree = pdf.make_indirect(Dictionary(Nums=Array([])))
        next_key    = 0

    struct_tree_root = pdf.make_indirect(Dictionary(
        Type=Name("/StructTreeRoot"),
        K=root_elem,
        ParentTree=parent_tree,
        ParentTreeNextKey=next_key,
    ))
    root_elem["/P"]          = struct_tree_root
    catalog["/StructTreeRoot"] = struct_tree_root

    # ── 3. Inject BDC/EMC markers into page content stream ───────────────────
    raw          = _read_page_bytes(page)
    mcid_markers = b""
    for role, mcid, label in blocks[1:]:
        if mcid is not None:
            props         = f"<</MCID {int(mcid)}>>".encode()
            mcid_markers += f"/{role} ".encode() + props + b" BDC\nEMC\n"

    tagged_stream = (
        b"/Document <</MCID 0>> BDC\n"
        + mcid_markers
        + raw
        + b"\nEMC\n"
    )
    page["/Contents"]      = pdf.make_stream(tagged_stream)
    page["/StructParents"] = 0

    # ── 4. Save ───────────────────────────────────────────────────────────────
    pdf.save(dest, linearize=False)
    print(f"Tagged PDF saved → {dest}")


# ── CLI entry point ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)

    src_path  = sys.argv[1]
    dest_path = sys.argv[2]
    opts      = None

    if len(sys.argv) >= 4:
        with open(sys.argv[3], "r", encoding="utf-8") as fh:
            opts = json.load(fh)

    tag_pdf(src_path, dest_path, opts)