"""Convert report/report.md (a small Markdown subset) into report/report.docx.

Supported: # / ## / ### headings, paragraphs, - bullets, 1. numbered items,
pipe tables, ![caption](path) images, ```code``` blocks, **bold**, *italic*, `code`.
"""
import os
import re
import sys

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "report", "report.md")
OUT = os.path.join(ROOT, "report", "report.docx")

INLINE = re.compile(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)")


def add_runs(par, text):
    text = text.replace("\\*", "\x00")  # escaped asterisk
    for part in INLINE.split(text):
        if not part:
            continue
        restore = lambda s: s.replace("\x00", "*")
        if part.startswith("**"):
            inner = part[2:-2]
            r = par.add_run(restore(inner.replace("`", "")))
            r.bold = True
            if inner.startswith("`"):
                r.font.name = "Consolas"
        elif part.startswith("`"):
            r = par.add_run(restore(part[1:-1])); r.font.name = "Consolas"; r.font.size = Pt(9.5)
        elif part.startswith("*") and len(part) > 2:
            par.add_run(restore(part[1:-1])).italic = True
        else:
            par.add_run(restore(part))


def shade(cell, hex_fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), hex_fill)
    tcPr.append(shd)


def add_table(doc, rows):
    cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
    header, body = cells[0], [r for r in cells[2:]]
    t = doc.add_table(rows=1 + len(body), cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for j, h in enumerate(header):
        c = t.rows[0].cells[j]; c.text = ""
        add_runs(c.paragraphs[0], h)
        for r in c.paragraphs[0].runs:
            r.bold = True
        shade(c, "E8EEF7")
    for i, row in enumerate(body, start=1):
        for j, v in enumerate(row):
            c = t.rows[i].cells[j]; c.text = ""
            add_runs(c.paragraphs[0], v)
    for row in t.rows:
        for c in row.cells:
            for p in c.paragraphs:
                p.paragraph_format.space_after = Pt(0)
                for r in p.runs:
                    r.font.size = Pt(9)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def main():
    doc = Document()
    sec = doc.sections[0]
    sec.left_margin = sec.right_margin = Cm(2.2)
    sec.top_margin = sec.bottom_margin = Cm(2.0)
    st = doc.styles["Normal"]
    st.font.name = "Calibri"; st.font.size = Pt(11)
    st.paragraph_format.space_after = Pt(6)
    for name, size in (("Title", 22), ("Heading 1", 15), ("Heading 2", 12.5), ("Heading 3", 11.5)):
        doc.styles[name].font.name = "Calibri"
        doc.styles[name].font.size = Pt(size)
        doc.styles[name].font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)

    lines = open(SRC, encoding="utf-8").read().splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            i += 1
            code = []
            while not lines[i].startswith("```"):
                code.append(lines[i]); i += 1
            p = doc.add_paragraph()
            r = p.add_run("\n".join(code)); r.font.name = "Consolas"; r.font.size = Pt(8.5)
            p.paragraph_format.left_indent = Cm(0.5)
        elif line.startswith("# "):
            doc.add_heading(line[2:], level=0)
        elif line.startswith("## "):
            doc.add_heading(line[3:], level=1)
        elif line.startswith("### "):
            doc.add_heading(line[4:], level=2)
        elif line.startswith("|"):
            block = []
            while i < len(lines) and lines[i].startswith("|"):
                block.append(lines[i]); i += 1
            add_table(doc, block)
            continue
        elif m := re.match(r"!\[(.*)\]\((.*)\)", line):
            path = os.path.join(ROOT, "report", m.group(2))
            doc.add_picture(path, width=Cm(16))
            doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            cap = doc.add_paragraph()
            add_runs(cap, m.group(1))
            cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for r in cap.runs:
                r.italic = True; r.font.size = Pt(9.5)
        elif line.startswith("- "):
            add_runs(doc.add_paragraph(style="List Bullet"), line[2:])
        elif re.match(r"\d+\. ", line):
            add_runs(doc.add_paragraph(style="List Number"), line.split(". ", 1)[1])
        elif line.strip() == "<pagebreak>":
            doc.add_page_break()
        elif line.strip():
            # join soft-wrapped paragraph lines
            para = [line]
            while i + 1 < len(lines) and lines[i + 1].strip() and not re.match(r"(#|\||!\[|- |\d+\. |```|<pagebreak>)", lines[i + 1]):
                i += 1; para.append(lines[i])
            add_runs(doc.add_paragraph(), " ".join(para))
        i += 1
    doc.save(OUT)
    print("wrote", OUT)


if __name__ == "__main__":
    sys.exit(main())
