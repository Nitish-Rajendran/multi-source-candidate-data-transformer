"""
Generate mock PDF resumes for the 4 test cases.

Uses fpdf2 with current API (new_x/new_y instead of deprecated ln param).

Usage:
    python generate_mock_pdfs.py
"""

from fpdf import FPDF
from fpdf.enums import XPos, YPos
import os


def nl(pdf, w=0, h=6, txt="", **kwargs):
    """Helper: cell with automatic new line."""
    pdf.cell(w=w, h=h, text=txt, new_x=XPos.LMARGIN, new_y=YPos.NEXT, **kwargs)


def section_header(pdf, title):
    """Draw a section header with underline."""
    pdf.set_font("Helvetica", "B", 13)
    nl(pdf, h=8, txt=title)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(2)


def make_case_1_resume():
    """Case 1: Clean match — full resume matching CSV data."""
    pdf = FPDF()
    pdf.add_page()

    # Header
    pdf.set_font("Helvetica", "B", 18)
    nl(pdf, h=10, txt="NITISH R", align="C")
    pdf.set_font("Helvetica", size=10)
    nl(pdf, txt="nitishrajendran.work@gmail.com  |  +91 9543696611", align="C")
    nl(pdf, txt="linkedin.com/in/nitish--rajendran  |  github.com/Nitish-Rajendran", align="C")
    pdf.ln(5)

    # Education
    section_header(pdf, "Education")
    pdf.set_font("Helvetica", "B", 10)
    nl(pdf, txt="B.Tech - Information Technology")
    pdf.set_font("Helvetica", size=10)
    nl(pdf, txt="Sri Ramakrishna Engineering College, Coimbatore")
    nl(pdf, txt="Expected May 2027    CGPA: 8.53 / 10.0")
    pdf.ln(3)

    # Technical Skills
    section_header(pdf, "Technical Skills")
    pdf.set_font("Helvetica", size=9)
    nl(pdf, h=5, txt="Languages: Python, Java, JavaScript, SQL, C++, Bash")
    nl(pdf, h=5, txt="AI/ML: TensorFlow, BERT, ResNet-50, NLP, Computer Vision, YOLO")
    nl(pdf, h=5, txt="Web: React, Redux, Node.js, Flask, REST APIs, Webpack")
    nl(pdf, h=5, txt="Data: PostgreSQL, Streamlit")
    nl(pdf, h=5, txt="Tools: Docker, Git, Postman, Ansible, AWS S3, Edge Deployment")
    pdf.ln(3)

    # Professional Experience
    section_header(pdf, "Professional Experience")
    pdf.set_font("Helvetica", "B", 10)
    nl(pdf, txt="Data Analyst Intern - Sri Ramakrishna Hospital")
    pdf.set_font("Helvetica", "I", 10)
    nl(pdf, txt="Aug 2025 - Sep 2025")
    pdf.set_font("Helvetica", size=9)
    nl(pdf, h=5, txt="- Engineered automated patient-flow analytics pipeline in Python")
    nl(pdf, h=5, txt="- Wrote optimised SQL queries for patient-throughput metrics")
    pdf.ln(2)

    pdf.set_font("Helvetica", "B", 10)
    nl(pdf, txt="Software Engineering Intern - Benchmarrk")
    pdf.set_font("Helvetica", "I", 10)
    nl(pdf, txt="Dec 2024 - Jan 2025")
    pdf.set_font("Helvetica", size=9)
    nl(pdf, h=5, txt="- Built reusable React component library for EdTech platform")
    pdf.ln(2)

    pdf.set_font("Helvetica", "B", 10)
    nl(pdf, txt="Backend Development Intern - Nexoris Solutions")
    pdf.set_font("Helvetica", "I", 10)
    nl(pdf, txt="Jun 2024 - Jun 2024")
    pdf.set_font("Helvetica", size=9)
    nl(pdf, h=5, txt="- Designed RESTful API endpoints with PostgreSQL schemas")
    pdf.ln(3)

    # Projects
    section_header(pdf, "Projects")
    pdf.set_font("Helvetica", "B", 10)
    nl(pdf, txt="AI-Powered Profile Risk Intelligence Platform")
    pdf.set_font("Helvetica", "I", 9)
    nl(pdf, h=5, txt="Python | TensorFlow | BERT | ResNet | PostgreSQL")
    pdf.set_font("Helvetica", size=9)
    nl(pdf, h=5, txt="- Built end-to-end ML pipeline for large-scale profile analysis")
    pdf.ln(2)

    pdf.set_font("Helvetica", "B", 10)
    nl(pdf, txt="Local LLM-Based Agentic Security Auditing System")
    pdf.set_font("Helvetica", "I", 9)
    nl(pdf, h=5, txt="Python | Self-hosted LLM | Bash | Docker")

    return pdf


def make_case_2_resume():
    """Case 2: Conflicting data — name/phone/company differ from CSV."""
    pdf = FPDF()
    pdf.add_page()

    # Header - name in ALL CAPS (different casing than CSV's "R, Nitish")
    pdf.set_font("Helvetica", "B", 18)
    nl(pdf, h=10, txt="NITISH R", align="C")
    pdf.set_font("Helvetica", size=10)
    # Phone in E.164 format (CSV has local format 09543696611)
    nl(pdf, txt="nitishrajendran.work@gmail.com  |  +91 9543696611", align="C")
    nl(pdf, txt="linkedin.com/in/nitish--rajendran", align="C")
    pdf.ln(5)

    # Experience - most recent company differs from CSV's "TechCorp AI"
    section_header(pdf, "Professional Experience")
    pdf.set_font("Helvetica", "B", 10)
    nl(pdf, txt="Data Analyst Intern - Sri Ramakrishna Hospital")
    pdf.set_font("Helvetica", "I", 10)
    nl(pdf, txt="Aug 2025 - Sep 2025")
    pdf.set_font("Helvetica", size=9)
    nl(pdf, h=5, txt="- Engineered automated patient-flow analytics pipeline")
    pdf.ln(2)

    pdf.set_font("Helvetica", "B", 10)
    nl(pdf, txt="Software Engineering Intern - Benchmarrk")
    pdf.set_font("Helvetica", "I", 10)
    nl(pdf, txt="Dec 2024 - Jan 2025")
    pdf.set_font("Helvetica", size=9)
    nl(pdf, h=5, txt="- Built reusable React component library")
    pdf.ln(3)

    # Skills
    section_header(pdf, "Technical Skills")
    pdf.set_font("Helvetica", size=9)
    nl(pdf, h=5, txt="Languages: Python, Java, JavaScript, SQL, C++, Bash")
    nl(pdf, h=5, txt="AI/ML: TensorFlow, BERT, NLP, Computer Vision, YOLO")
    nl(pdf, h=5, txt="Web: React, Flask, Node.js, REST APIs")
    nl(pdf, h=5, txt="Tools: Docker, Git, PostgreSQL")

    return pdf


def make_case_3_resume():
    """Case 3: Missing education — tests graceful field-empty handling."""
    pdf = FPDF()
    pdf.add_page()

    # Header
    pdf.set_font("Helvetica", "B", 18)
    nl(pdf, h=10, txt="NITISH R", align="C")
    pdf.set_font("Helvetica", size=10)
    nl(pdf, txt="nitishrajendran.work@gmail.com  |  +91 9543696611", align="C")
    pdf.ln(5)

    # Skills
    section_header(pdf, "Technical Skills")
    pdf.set_font("Helvetica", size=9)
    nl(pdf, h=5, txt="Python, TensorFlow, BERT, React, Docker, Git")
    pdf.ln(3)

    # Experience
    section_header(pdf, "Professional Experience")
    pdf.set_font("Helvetica", "B", 10)
    nl(pdf, txt="Data Analyst Intern - Sri Ramakrishna Hospital")
    pdf.set_font("Helvetica", "I", 10)
    nl(pdf, txt="Aug 2025 - Sep 2025")
    pdf.set_font("Helvetica", size=9)
    nl(pdf, h=5, txt="- Engineered automated patient-flow pipeline in Python")
    pdf.ln(2)

    # NO EDUCATION SECTION — intentionally omitted

    # Projects
    section_header(pdf, "Projects")
    pdf.set_font("Helvetica", "B", 10)
    nl(pdf, txt="AI-Powered Profile Risk Intelligence Platform")
    pdf.set_font("Helvetica", "I", 9)
    nl(pdf, h=5, txt="Python | TensorFlow | BERT | ResNet | PostgreSQL")

    return pdf


def make_case_4_resume():
    """Case 4: Unreadable resume — PDF with shapes only, NO text."""
    pdf = FPDF()
    pdf.add_page()

    # Draw grey rectangles to simulate a scanned page, but NO text
    pdf.set_fill_color(240, 240, 240)
    pdf.rect(20, 20, 170, 30, style="F")
    pdf.set_fill_color(220, 220, 220)
    pdf.rect(20, 60, 170, 10, style="F")
    pdf.rect(20, 75, 170, 10, style="F")
    pdf.rect(20, 90, 170, 10, style="F")
    pdf.rect(20, 110, 170, 40, style="F")
    pdf.rect(20, 160, 170, 40, style="F")
    pdf.rect(20, 210, 170, 40, style="F")
    # NO text calls at all — simulates scanned image PDF

    return pdf


def main():
    base = os.path.dirname(os.path.abspath(__file__))

    cases = [
        ("case_1_clean_match", make_case_1_resume),
        ("case_2_conflicting_data", make_case_2_resume),
        ("case_3_missing_and_malformed", make_case_3_resume),
        ("case_4_unreadable_resume", make_case_4_resume),
    ]

    for folder, gen_fn in cases:
        pdf = gen_fn()
        out_dir = os.path.join(base, "mock_data", folder)
        os.makedirs(out_dir, exist_ok=True)
        out_path = os.path.join(out_dir, "resume.pdf")
        pdf.output(out_path)
        print(f"Generated: {out_path}")


if __name__ == "__main__":
    main()
