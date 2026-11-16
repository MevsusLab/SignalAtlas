"""
Конвертер Пояснительной записки docx в PDF по ГОСТ с использованием ReportLab.
"""

import io
import os
import sys
from PIL import Image as PILImage
import docx
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable, Image as RLImage, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib import colors


class NumberedCanvas(canvas.Canvas):
    """Холст с динамической нумерацией страниц 'Страница X из Y' без номера на титульном листе."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_number(num_pages)
            canvas.Canvas.showPage(self)
        canvas.Canvas.save(self)

    def draw_page_number(self, page_count):
        if self._pageNumber > 1:
            self.setFont("Times-Roman", 10)
            # Номер страницы по центру внизу
            text = f"{self._pageNumber}"
            self.drawCentredString(A4[0] / 2.0, 15 * mm, text)


def build_pdf(docx_path="TechnoMedNeuro_PZ.docx", pdf_path="TechnoMedNeuro_PZ.pdf"):
    # Регистрация шрифтов Times New Roman
    fonts_dir = r"C:\Windows\Fonts"
    pdfmetrics.registerFont(TTFont("Times-Roman", os.path.join(fonts_dir, "times.ttf")))
    pdfmetrics.registerFont(TTFont("Times-Bold", os.path.join(fonts_dir, "timesbd.ttf")))
    pdfmetrics.registerFont(TTFont("Times-Italic", os.path.join(fonts_dir, "timesi.ttf")))
    pdfmetrics.registerFont(TTFont("Times-BoldItalic", os.path.join(fonts_dir, "timesbi.ttf")))

    doc = docx.Document(docx_path)

    # Параметры страницы по ГОСТ
    left_margin = 30 * mm
    right_margin = 15 * mm
    top_margin = 20 * mm
    bottom_margin = 20 * mm
    printable_width = A4[0] - left_margin - right_margin

    pdf_doc = SimpleDocTemplate(
        pdf_path,
        pagesize=A4,
        leftMargin=left_margin,
        rightMargin=right_margin,
        topMargin=top_margin,
        bottomMargin=bottom_margin,
    )

    styles = getSampleStyleSheet()

    # Базовые стили
    style_body = ParagraphStyle(
        "GostBody",
        fontName="Times-Roman",
        fontSize=13,
        leading=17,
        firstLineIndent=1.25 * cm,
        alignment=TA_JUSTIFY,
        spaceAfter=4,
    )

    style_body_no_indent = ParagraphStyle(
        "GostBodyNoIndent",
        fontName="Times-Roman",
        fontSize=13,
        leading=17,
        alignment=TA_JUSTIFY,
        spaceAfter=4,
    )

    style_title_center = ParagraphStyle(
        "GostTitleCenter",
        fontName="Times-Bold",
        fontSize=14,
        leading=18,
        alignment=TA_CENTER,
        spaceAfter=8,
    )

    style_title_top = ParagraphStyle(
        "GostTitleTop",
        fontName="Times-Roman",
        fontSize=12,
        leading=15,
        alignment=TA_CENTER,
        spaceAfter=4,
    )

    style_h1 = ParagraphStyle(
        "GostH1",
        fontName="Times-Bold",
        fontSize=15,
        leading=19,
        alignment=TA_CENTER,
        spaceBefore=14,
        spaceAfter=10,
        keepWithNext=True,
    )

    style_h2 = ParagraphStyle(
        "GostH2",
        fontName="Times-Bold",
        fontSize=14,
        leading=18,
        alignment=TA_LEFT,
        firstLineIndent=1.25 * cm,
        spaceBefore=12,
        spaceAfter=8,
        keepWithNext=True,
    )

    style_h3 = ParagraphStyle(
        "GostH3",
        fontName="Times-Bold",
        fontSize=13,
        leading=17,
        alignment=TA_LEFT,
        firstLineIndent=1.25 * cm,
        spaceBefore=10,
        spaceAfter=6,
        keepWithNext=True,
    )

    style_caption = ParagraphStyle(
        "GostCaption",
        fontName="Times-Roman",
        fontSize=11,
        leading=14,
        alignment=TA_CENTER,
        spaceBefore=4,
        spaceAfter=8,
    )

    style_table_cell = ParagraphStyle(
        "GostTableCell",
        fontName="Times-Roman",
        fontSize=10,
        leading=13,
        alignment=TA_LEFT,
    )

    style_table_header = ParagraphStyle(
        "GostTableHeader",
        fontName="Times-Bold",
        fontSize=10,
        leading=13,
        alignment=TA_CENTER,
    )

    story = []

    # Обработка элементов документа
    body_elements = doc.element.body
    is_title_page = True

    for el in body_elements:
        tag = el.tag.split("}")[-1]

        if tag == "p":
            p = docx.text.paragraph.Paragraph(el, doc)
            text = p.text.strip()

            # Извлечение изображений из параграфа
            img_flows = []
            for r in p.runs:
                blips = r._element.xpath(".//a:blip/@r:embed")
                for b in blips:
                    if b in doc.part.related_parts:
                        img_part = doc.part.related_parts[b]
                        img_bytes = img_part.blob
                        pil_img = PILImage.open(io.BytesIO(img_bytes))
                        w, h = pil_img.size
                        max_w = printable_width
                        max_h = 240
                        scale = min(max_w / w, max_h / h, 1.0)
                        target_w = w * scale
                        target_h = h * scale
                        img_io = io.BytesIO(img_bytes)
                        img_flows.append(RLImage(img_io, width=target_w, height=target_h))

            for img_f in img_flows:
                story.append(Spacer(1, 6))
                story.append(img_f)
                story.append(Spacer(1, 4))

            if not text:
                if not img_flows and is_title_page:
                    story.append(Spacer(1, 8))
                continue

            # Титульный лист завершается словом ВВЕДЕНИЕ
            if "ВВЕДЕНИЕ" in text.upper() and is_title_page:
                is_title_page = False
                story.append(PageBreak())

            # Определение стиля параграфа
            if is_title_page:
                if "МИНИСТЕРСТВО" in text or "Учреждение" in text or "Национальный детский" in text:
                    story.append(Paragraph(text, style_title_top))
                elif "Исследовательский проект" in text or "Интеллектуальный комплекс" in text:
                    story.append(Spacer(1, 14))
                    story.append(Paragraph(text, style_title_center))
                    story.append(Spacer(1, 10))
                elif "Минск" in text:
                    story.append(Spacer(1, 40))
                    story.append(Paragraph(text, style_title_center))
                else:
                    align_style = ParagraphStyle(
                        "TitleAlign",
                        parent=style_body_no_indent,
                        alignment=TA_RIGHT if ("Выполнил" in text or "Руководител" in text) else TA_CENTER
                    )
                    story.append(Paragraph(text, align_style))
                continue

            # Заголовки разделов
            p_style_name = p.style.name.lower()
            text_upper = text.upper()

            if any(h in text_upper for h in ["ВВЕДЕНИЕ", "ЗАКЛЮЧЕНИЕ", "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ", "ТЕОРЕТИЧЕСКАЯ ЧАСТЬ", "ПРАКТИЧЕСКАЯ ЧАСТЬ"]):
                if not any(h in text_upper for h in ["ТЕОРЕТИЧЕСКАЯ ЧАСТЬ", "ПРАКТИЧЕСКАЯ ЧАСТЬ"]):
                    story.append(PageBreak())
                story.append(Paragraph(text, style_h1))
            elif "ГЛАВА" in text_upper:
                story.append(PageBreak())
                story.append(Paragraph(text, style_h1))
            elif p_style_name.startswith("heading 2") or text.startswith("1.") or text.startswith("2.") or text.startswith("3.") or text.startswith("4."):
                story.append(Paragraph(text, style_h2))
            elif p_style_name.startswith("heading 3"):
                story.append(Paragraph(text, style_h3))
            elif text.startswith("Рисунок") or text.startswith("Таблица") or text.startswith("Рис."):
                story.append(Paragraph(text, style_caption))
            else:
                # Экранирование XML спецсимволов для ReportLab
                safe_text = (
                    text.replace("&", "&amp;")
                    .replace("<", "&lt;")
                    .replace(">", "&gt;")
                )
                story.append(Paragraph(safe_text, style_body))

        elif tag == "tbl":
            table_obj = docx.table.Table(el, doc)
            table_data = []
            num_cols = len(table_obj.columns)
            col_width = printable_width / max(num_cols, 1)

            for row_idx, row in enumerate(table_obj.rows):
                row_data = []
                for cell in row.cells:
                    cell_text = cell.text.strip().replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                    cell_style = style_table_header if row_idx == 0 else style_table_cell
                    row_data.append(Paragraph(cell_text, cell_style))
                table_data.append(row_data)

            if table_data:
                rl_table = Table(table_data, colWidths=[col_width] * num_cols)
                rl_table.setStyle(
                    TableStyle([
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#334155")),
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F1F5F9")),
                        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                        ("TOPPADDING", (0, 0), (-1, -1), 4),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                        ("LEFTPADDING", (0, 0), (-1, -1), 5),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ])
                )
                story.append(Spacer(1, 6))
                story.append(rl_table)
                story.append(Spacer(1, 6))

    print(f"Генерация PDF ({len(story)} блоков)...")
    pdf_doc.build(story, canvasmaker=NumberedCanvas)
    print(f"Успешно сгенерирован PDF: {pdf_path} (Размер: {os.path.getsize(pdf_path)} байт)")


if __name__ == "__main__":
    build_pdf()
