"""Build an ATS-friendly resume and a cover letter (DOCX + PDF) from public/content.json.

Usage:
  python3 scripts/make-application.py OUT_DIR TAG --headline "..." [--summary-file s.txt] [--letter letter.md]

Writes OUT_DIR/Herbert-Gracia-Resume-TAG.docx/.pdf and, with --letter,
OUT_DIR/Herbert-Gracia-Cover-Letter-TAG.docx/.pdf.
letter.md: first line "**Re:** <job title>", a blank line, then the letter body (paragraphs separated by blank lines).
PDFs are made with LibreOffice (soffice). Single column, plain "• " bullets, standard headings, no tables or images.
"""
import argparse, json, os, re, subprocess, sys
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = json.load(open(os.path.join(ROOT, "public", "content.json")))
INK = RGBColor(0x1A, 0x1A, 0x1A)
ACCENT = RGBColor(0xB9, 0x3D, 0x12)
GRAY = RGBColor(0x55, 0x55, 0x55)
RIGHT = Inches(7.1)  # text width: 8.5in page minus 0.7in margins


def base_doc():
    doc = Document()
    doc.core_properties.author = D["name"]
    doc.core_properties.title = f"{D['name']} — Resume"
    for s in doc.sections:
        s.top_margin = s.bottom_margin = Inches(0.6)
        s.left_margin = s.right_margin = Inches(0.7)
    st = doc.styles["Normal"]
    st.font.name = "Calibri"
    st.font.size = Pt(10.5)
    st.font.color.rgb = INK
    st.paragraph_format.space_after = Pt(0)
    st.paragraph_format.line_spacing = 1.08
    return doc


def curly(s):
    return s.replace("'", "\u2019") if isinstance(s, str) else s


def para(doc, text="", size=None, bold=False, color=None, after=0, before=0, align=None, italic=False):
    p = doc.add_paragraph()
    if text:
        r = p.add_run(curly(text))
        r.bold, r.italic = bold, italic
        if size: r.font.size = Pt(size)
        if color: r.font.color.rgb = color
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.space_before = Pt(before)
    if align: p.alignment = align
    return p


def header(doc, headline):
    L = D["links"]
    para(doc, D["name"], size=20, bold=True)
    para(doc, headline, size=11.5, color=ACCENT, bold=True, after=2)
    site = L["website"].replace("https://", "")
    li = L["linkedin"].replace("https://www.", "")
    para(doc, f"{D['location']} · {L['email']} · {li}", size=9.5)
    para(doc, f"Portfolio: {site}", size=9.5, after=6)


def heading(doc, text):
    p = para(doc, text.upper(), size=10.5, bold=True, color=ACCENT, before=9, after=4)
    pPr = p._p.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    for k, v in (("w:val", "single"), ("w:sz", "6"), ("w:space", "2"), ("w:color", "E8B49A")):
        bottom.set(qn(k), v)
    bdr.append(bottom)
    pPr.append(bdr)
    return p


def split_line(doc, left, right, bold=True, size=10.5, before=0, after=0):
    """Left text, then the right text aligned to the right margin (dates, places)."""
    p = para(doc, before=before, after=after)
    p.paragraph_format.tab_stops.add_tab_stop(RIGHT, WD_TAB_ALIGNMENT.RIGHT)
    r = p.add_run(curly(left)); r.bold = bold; r.font.size = Pt(size)
    r = p.add_run("\t" + curly(right)); r.italic = True; r.font.size = Pt(9.5); r.font.color.rgb = GRAY
    return p


def bullet(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.18)
    p.paragraph_format.first_line_indent = Inches(-0.14)
    p.paragraph_format.space_after = Pt(1.5)
    m = re.match(r"^([A-Z][^:]{2,40}):\s(.+)$", text)
    p.add_run("• ")
    if m:
        p.add_run(m.group(1) + ": ").bold = True
        p.add_run(m.group(2))
    else:
        p.add_run(text)


def to_pdf(path):
    out = os.path.dirname(path)
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", out, path],
                   check=True, capture_output=True)


def resume(out, tag, headline, summary, grad=None):
    doc = base_doc()
    header(doc, headline)
    heading(doc, "Summary")
    para(doc, summary, after=2)
    heading(doc, "Experience")
    for i, e in enumerate(D["experience"]):
        split_line(doc, e["role"], f"{e['start']}–{e['end']}", before=6 if i else 0)
        split_line(doc, e["company"], e["location"], bold=False, size=10.5, after=1)
        para(doc, e["summary"], after=1.5)
        for k in e.get("key", []):
            bullet(doc, k)
        if e.get("earlier_roles"):
            p = para(doc, before=2)
            p.add_run("Earlier roles at Fromm (since 2005): ").bold = True
            p.add_run(" · ".join(f"{r['title']}, {r['years']}" for r in e["earlier_roles"]))
    heading(doc, "Certifications")
    certs = D["certifications"]
    issuer = certs[0]["issuer"]
    names = " and ".join(c["name"] for c in certs)
    split_line(doc, f"{names}, {issuer}", certs[0]["year"], bold=False)
    heading(doc, "Education")
    ed = D["education"][0]
    deg, _, minor = ed["degree"].partition(";")
    p = para(doc)
    p.paragraph_format.tab_stops.add_tab_stop(RIGHT, WD_TAB_ALIGNMENT.RIGHT)
    p.add_run(curly(deg)).bold = True
    p.add_run(curly((";" + minor if minor else "") + f", {ed['school']}"))
    r = p.add_run("\t" + str(grad or ed["year"])); r.italic = True; r.font.size = Pt(9.5); r.font.color.rgb = GRAY
    heading(doc, "Skills")
    for g in D["skills_short"]:
        p = para(doc, after=1)
        p.add_run(g["group"] + ": ").bold = True
        p.add_run(" · ".join(g["items"]))
    p = para(doc, after=1)
    p.add_run("Tools: ").bold = True
    p.add_run(" · ".join(D["tools"]))
    p = para(doc)
    p.add_run("Languages: ").bold = True
    p.add_run("English (full professional) · Spanish (full professional)")
    path = os.path.join(out, f"Herbert-Gracia-Resume-{tag}.docx")
    doc.save(path)
    to_pdf(path)
    return path


def letter(out, tag, headline, md):
    t = open(md).read().strip()
    m = re.match(r"\*\*Re:\*\*\s*(.+)", t)
    title = m.group(1).strip()
    body = t[m.end():].strip()
    doc = base_doc()
    for s in doc.sections:
        s.top_margin = s.bottom_margin = Inches(0.8)
        s.left_margin = s.right_margin = Inches(0.75)
    doc.styles["Normal"].font.size = Pt(11)
    header(doc, headline)
    para(doc, f"Re: {title}", bold=True, before=6, after=10)
    for block in re.split(r"\n\s*\n", body):
        block = block.strip()
        if block.startswith("Sincerely"):
            for line in block.splitlines():
                para(doc, line.strip())
        else:
            para(doc, block.replace("\n", " "), after=9)
    path = os.path.join(out, f"Herbert-Gracia-Cover-Letter-{tag}.docx")
    doc.save(path)
    to_pdf(path)
    return path


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("out"); a.add_argument("tag")
    a.add_argument("--headline", required=True)
    a.add_argument("--summary-file")
    a.add_argument("--letter")
    a.add_argument("--grad", help='graduation date to show, e.g. "December 2005"')
    x = a.parse_args()
    os.makedirs(x.out, exist_ok=True)
    summary = open(x.summary_file).read().strip() if x.summary_file else D["resume_summary"]
    print(resume(x.out, x.tag, x.headline, summary, x.grad))
    if x.letter:
        print(letter(x.out, x.tag, x.headline, x.letter))
