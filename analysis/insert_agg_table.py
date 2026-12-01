"""Insert the aggregate-verification table into the report after Figure 6.

New table becomes Table 6; the old Table 6 (numerical audit) becomes Table 7.
"""

from docx import Document
from docx.shared import Pt, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.text.paragraph import Paragraph

REPORT = r"C:\Users\tonda\Downloads\UROP_Project_report_final_with_plots.docx"

OMNET = {10.5: 0.273, 46: 1.196, 193.5: 5.031}
NS = [10.5, 46, 100, 193.5, 200]

# values straight from analysis.costs (verified by analysis/agg_table.py)
ROWS = [
    ("Wang et al.",        ["0.53", "1.82", "3.79", "7.19", "7.43"]),
    ("Zhu et al.",         ["0.45", "1.91", "4.14", "8.00", "8.27"]),
    ("Yue et al.",         ["0.46", "1.85", "3.98", "7.65", "7.91"]),
    ("Li et al.",          ["0.37", "1.61", "3.49", "6.76", "6.98"]),
    ("Zhou et al.",        ["0.37", "1.61", "3.50", "6.76", "6.99"]),
    ("Sunil et al. (paper, cost model)",
                            ["0.27", "1.20", "2.60", "5.03", "5.20"]),
    ("Proposed (ours, OMNeT++ runs)",
                            ["0.27", "1.20", "-", "5.03", "-"]),
]
HEAD = ["Scheme", "10.5 signers", "46 signers", "100 signers",
        "193.5 signers", "200 signers"]
CAPTION = ("Table 6: Aggregate verification time (ms) versus number of "
           "signers (cost-model values for the prior schemes; OMNeT++ "
           "measurements for our implementation)")

d = Document(REPORT)

# locate the Figure 6 caption paragraph
fig6_cap = None
for p in d.paragraphs:
    if p.text.strip().startswith("Figure 6: Aggregate verification time"):
        fig6_cap = p
        break
assert fig6_cap is not None, "Figure 6 caption not found"

# --- renumber old Table 6 -> Table 7 FIRST (caption + in-text refs),
#     so the new "Table 6" caption below is not caught by the loop ---
renamed = 0
for p in d.paragraphs:
    t = p.text
    if "Table 6" in t:
        if t.strip().startswith("Table 6:"):
            new = t.replace("Table 6:", "Table 7:", 1)
        else:
            new = t.replace("Table 6", "Table 7")
        if new != t:
            for r in list(p.runs)[1:]:
                r._r.getparent().remove(r._r)
            p.runs[0].text = new
            renamed += 1
print("renumbered paragraphs:", renamed)

# build the table at the document end, then move it after Figure 6
tbl = d.add_table(rows=1 + len(ROWS), cols=len(HEAD))
tbl.style = "Table Grid"
tbl.alignment = WD_TABLE_ALIGNMENT.CENTER

for j, h in enumerate(HEAD):
    cell = tbl.rows[0].cells[j]
    cell.text = ""
    r = cell.paragraphs[0].add_run(h)
    r.bold = True
    r.font.size = Pt(9)
    cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER

for i, (name, vals) in enumerate(ROWS, start=1):
    c0 = tbl.rows[i].cells[0]
    c0.text = ""
    r = c0.paragraphs[0].add_run(name)
    r.font.size = Pt(9)
    for j, v in enumerate(vals, start=1):
        c = tbl.rows[i].cells[j]
        c.text = ""
        rr = c.paragraphs[0].add_run(v)
        rr.font.size = Pt(9)
        c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER

# even column widths: scheme wider
for row in tbl.rows:
    row.cells[0].width = Inches(1.7)
    for k in range(1, 6):
        row.cells[k].width = Inches(0.86)

# move table right after the Figure 6 caption paragraph
fig6_cap._p.addnext(tbl._tbl)

# caption paragraph after the table (report style: centered, 10 pt)
cap_p = d.add_paragraph()
cap_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = cap_p.add_run(CAPTION)
r.font.size = Pt(10)
tbl._tbl.addnext(cap_p._p)

d.save(REPORT)

# verify body order around Figure 6 / new table / 7.4
from docx.oxml.ns import qn
d2 = Document(REPORT)
show = False
for child in d2.element.body.iterchildren():
    if child.tag == qn("w:p"):
        p = Paragraph(child, d2)
        t, st = p.text.strip(), p.style.name
        if st == "Heading 2" and t.startswith("7.3"):
            show = True
        if show and (t or p._p.findall(".//" + qn("w:drawing"))):
            mark = " [IMG]" if p._p.findall(".//" + qn("w:drawing")) else ""
            print(f"  P: {t[:78]}{mark}")
        if st == "Heading 1" and t.startswith("Chapter 8"):
            break
    elif child.tag == qn("w:tbl") and show:
        print("  [TABLE]")
