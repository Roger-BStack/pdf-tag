"""
verify_tagged_generic.py — Verify accessibility tags in any tagged PDF.

Usage:
    .venv/bin/python3 verify_tagged_generic.py <tagged.pdf> [--preview N]

Arguments:
    tagged.pdf   Path to the PDF to inspect.
    --preview N  Number of child struct elements to print (default: 10).

Exit codes:
    0  All required accessibility markers are present.
    1  One or more required markers are missing (details printed to stdout).

Checks performed:
    - /Lang present on catalog
    - /MarkInfo with Marked=true
    - /ViewerPreferences with DisplayDocTitle=true
    - /StructTreeRoot present and typed correctly
    - Root struct element has role /Document
    - At least one child struct element exists
    - /Info /Title present
    - /StructParents present on page 0
    - /ParentTree present on StructTreeRoot
"""

import sys
import pikepdf


def verify(path: str, preview: int = 10) -> bool:
    """
    Verify accessibility tags in *path*.

    Returns True if all checks pass, False otherwise.
    Prints a human-readable report to stdout.
    """
    pdf     = pikepdf.open(path)
    cat     = pdf.Root
    passed  = []
    failed  = []

    def check(label: str, condition: bool, detail: str = ""):
        if condition:
            passed.append(f"  PASS  {label}" + (f" — {detail}" if detail else ""))
        else:
            failed.append(f"  FAIL  {label}" + (f" — {detail}" if detail else ""))

    # ── Document-level checks ─────────────────────────────────────────────────
    lang = cat.get("/Lang")
    check("/Lang present",        lang is not None,  str(lang) if lang else "missing")

    mark_info = cat.get("/MarkInfo")
    marked    = bool(mark_info.get("/Marked")) if mark_info else False
    check("/MarkInfo Marked=true", marked, str(mark_info) if mark_info else "missing")

    vp = cat.get("/ViewerPreferences")
    dt = bool(vp.get("/DisplayDocTitle")) if vp else False
    check("/ViewerPreferences DisplayDocTitle=true", dt, str(vp) if vp else "missing")

    # ── Structure tree ────────────────────────────────────────────────────────
    has_str = "/StructTreeRoot" in cat
    check("/StructTreeRoot present", has_str)

    if has_str:
        st        = cat["/StructTreeRoot"]
        str_type  = st.get("/Type")
        check("/StructTreeRoot /Type=/StructTreeRoot",
              str(str_type) == "/StructTreeRoot", str(str_type))

        has_pt = "/ParentTree" in st
        check("/ParentTree present on StructTreeRoot", has_pt)

        root_elem = st.get("/K")
        if root_elem is not None:
            role = root_elem.get("/S")
            check("Root struct elem role=/Document",
                  str(role) == "/Document", str(role))

            children = root_elem.get("/K")
            if isinstance(children, pikepdf.Array):
                n = len(children)
                check("At least one child struct element", n > 0, f"{n} children")
            else:
                check("At least one child struct element",
                      children is not None, "single child (not array)")
                n = 1 if children is not None else 0
        else:
            check("Root struct elem present", False, "/K missing on StructTreeRoot")
            n = 0
    else:
        n = 0

    # ── /Info title ───────────────────────────────────────────────────────────
    info  = pdf.trailer.get("/Info")
    title = info.get("/Title") if info else None
    check("/Info /Title present", title is not None, str(title) if title else "missing")

    # ── Page 0 ────────────────────────────────────────────────────────────────
    page = pdf.pages[0]
    sp   = page.get("/StructParents")
    check("/StructParents on page 0", sp is not None, str(sp) if sp is not None else "missing")

    # ── Report ────────────────────────────────────────────────────────────────
    print(f"\nAccessibility verification: {path}")
    print("=" * 60)
    for line in passed:
        print(line)
    for line in failed:
        print(line)

    all_ok = len(failed) == 0
    print()
    if all_ok:
        print(f"Result: ALL CHECKS PASSED ({len(passed)} checks)")
    else:
        print(f"Result: {len(failed)} FAILED / {len(passed)} passed")

    # ── Struct element preview ────────────────────────────────────────────────
    if has_str and n > 0:
        root_elem = cat["/StructTreeRoot"]["/K"]
        children  = root_elem.get("/K")
        if not isinstance(children, pikepdf.Array):
            children = [children] if children is not None else []

        print(f"\nStruct element preview (first {min(preview, len(children))} of {len(children)}):")
        for i, c in enumerate(children[:preview]):
            role  = c.get("/S")
            alt   = c.get("/Alt")
            k     = c.get("/K")
            mcid  = k.get("/MCID") if (k and not isinstance(k, pikepdf.Array)) else "—"
            print(f"  [{i:>2}] role={role}  mcid={mcid}  alt={str(alt)[:60] if alt else '—'}")

    print()
    return all_ok


# ── CLI entry point ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    pdf_path = sys.argv[1]
    preview  = 10

    args = sys.argv[2:]
    if "--preview" in args:
        idx     = args.index("--preview")
        preview = int(args[idx + 1])

    ok = verify(pdf_path, preview)
    sys.exit(0 if ok else 1)