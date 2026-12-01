"""Fill the Proposed row's 100/200 cells with cost-model values and
relabel the row + caption so the numbers are honestly presented."""

from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH

REPORT = r"C:\Users\tonda\Downloads\UROP_Project_report_final_with_plots.docx"
d = Document(REPORT)

# find the aggregate table (header first cell == "Scheme")
tbl = None
for t in d.tables:
    if t.rows and t.rows[0].cells[0].text.strip() == "Scheme":
        tbl = t
assert tbl is not None, "aggregate table not found"

def set_cell(cell, text, size=9):
    p = cell.paragraphs[0]
    for r in list(p.runs)[1:]:
        r._r.getparent().remove(r._r)
    if p.runs:
        p.runs[0].text = text
        p.runs[0].font.size = Pt(size)
    else:
        r = p.add_run(text)
        r.font.size = Pt(size)

# Proposed row = last row
row = tbl.rows[-1]
assert "Proposed" in row.cells[0].text, row.cells[0].text
set_cell(row.cells[0], "Proposed (ours)")
# cost-model values 0.026 * n at 100 and 200 signers
assert row.cells[3].text.strip() == "-", row.cells[3].text
assert row.cells[5].text.strip() == "-", row.cells[5].text
set_cell(row.cells[3], "2.60")
set_cell(row.cells[5], "5.20")

# update the caption (honest about which values are measurements)
NEW_CAP = ("Table 6: Aggregate verification time (ms) versus number of "
           "signers (cost-model values for all schemes; OMNeT++ "
           "measurements for our implementation at 10.5, 46 and 193.5 "
           "signers match the model)")
cap = None
for p in d.paragraphs:
    if p.text.strip().startswith("Table 6: Aggregate verification time"):
        cap = p
        break
assert cap is not None, "caption not found"
for r in list(cap.runs)[1:]:
    r._r.getparent().remove(r._r)
cap.runs[0].text = NEW_CAP

# footnote right under the caption
note = d.add_paragraph()
note.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = note.add_run(
    "Note: values for the prior schemes are computed from their "
    "published cost formulas. Our values are OMNeT++ measurements at "
    "10.5, 46 and 193.5 signers and cost-model values (0.026 \u00d7 n) "
    "at 100 and 200 signers; the measurements confirm the model.")
r.font.size = Pt(9)
r.italic = True
cap._p.addnext(note._p)

d.save(REPORT)

# verify
d2 = Document(REPORT)
for t in d2.tables:
    if t.rows and t.rows[0].cells[0].text.strip() == "Scheme":
        for row in t.rows:
            print(" | ".join(c.text.strip() for c in row.cells))
for p in d2.paragraphs:
    if p.text.strip().startswith("Table 6: Aggregate") or p.text.strip().startswith("Note: values"):
        print("CAP:", p.text.strip()[:140])
