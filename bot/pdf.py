"""Список питань у PDF з місцем для відповідей."""

from pathlib import Path

from fpdf import FPDF
from fpdf.enums import XPos, YPos

FONTS = Path(__file__).parent / "fonts"


class _Page(FPDF):
    def footer(self) -> None:
        self.set_y(-14)
        self.set_font("dejavu", size=8)
        self.set_text_color(130)
        self.cell(0, 6, "Це запрошення до роздумів, а не діагноз чи порада.", align="C")


def questions_pdf(title: str, sections: list[tuple[str, list[str]]]) -> bytes:
    pdf = _Page(format="A4")
    pdf.add_font("dejavu", "", FONTS / "DejaVuSans.ttf")
    pdf.add_font("dejavu", "B", FONTS / "DejaVuSans-Bold.ttf")
    pdf.set_margins(20, 18)
    pdf.set_auto_page_break(True, 20)
    pdf.set_title("Питання для саморефлексії")
    pdf.add_page()

    def write(text: str, size: float, style: str = "", gap: float = 0) -> None:
        pdf.set_font("dejavu", style, size)
        pdf.multi_cell(0, size * 0.55, text, align="L", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(gap)

    write("Питання для саморефлексії", 18, "B", 2)
    pdf.set_text_color(90)
    write(title, 11, gap=6)
    pdf.set_draw_color(200)
    number = 0
    for name, questions in sections:
        if pdf.will_page_break(60):
            pdf.add_page()
        pdf.set_text_color(30)
        write(name, 14, "B", 3)
        for question in questions:
            number += 1
            if pdf.will_page_break(42):
                pdf.add_page()
            write(f"{number}. {question}", 11, gap=3)
            for _ in range(3):
                pdf.ln(7)
                pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
            pdf.ln(7)
        pdf.ln(3)
    return bytes(pdf.output())
