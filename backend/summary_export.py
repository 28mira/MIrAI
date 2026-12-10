import re
from io import BytesIO
from pathlib import Path

from flask import Blueprint, current_app, jsonify, send_file

from docx import Document
from docx.shared import Pt, Cm

from markdown_it import MarkdownIt
from bs4 import BeautifulSoup, NavigableString, Tag


word_export = Blueprint("word_export", __name__)

WORD_MIME_TYPE = (
    "application/vnd.openxmlformats-officedocument."
    "wordprocessingml.document"
)

markdown_parser = (
    MarkdownIt("commonmark", {"html": False})
    .enable("table")
    .enable("strikethrough")
)


# Szövegformázás

def add_inline(
    paragraph,
    node,
    bold=False,
    italic=False,
    strike=False,
    code=False
):

    if isinstance(node, NavigableString):

        text = str(node)

        if not text:
            return

        run = paragraph.add_run(text)

        if bold:
            run.bold = True

        if italic:
            run.italic = True

        if strike:
            run.font.strike = True

        if code:
            run.font.name = "Consolas"

        return

    if not isinstance(node, Tag):
        return

    if node.name == "br":
        paragraph.add_run().add_break()
        return

    if node.name == "img":
        paragraph.add_run(node.get("alt", ""))
        return

    bold = bold or node.name in ("strong", "b")
    italic = italic or node.name in ("em", "i")
    strike = strike or node.name in ("s", "del")
    code = code or node.name == "code"

    for child in node.children:

        add_inline(
            paragraph,
            child,
            bold=bold,
            italic=italic,
            strike=strike,
            code=code
        )


# Felsorolások kezelése

def add_list(document, element, level=0):

    ordered = element.name == "ol"

    base_style = (
        "List Number"
        if ordered
        else "List Bullet"
    )

    style = base_style

    if level > 0:
        style = f"{base_style} {min(level + 1, 3)}"

    for item in element.find_all(
        "li",
        recursive=False
    ):

        paragraph = document.add_paragraph(
            style=style
        )

        for child in item.children:

            if isinstance(child, Tag) and child.name in (
                "ul",
                "ol"
            ):
                continue

            add_inline(paragraph, child)

        for child in item.find_all(
            ["ul", "ol"],
            recursive=False
        ):

            add_list(
                document,
                child,
                level + 1
            )


# Táblázatok kezelése

def add_table(document, element):

    rows = element.find_all("tr")

    if not rows:
        return

    column_count = max(
        len(
            row.find_all(
                ["th", "td"],
                recursive=False
            )
        )
        for row in rows
    )

    if column_count == 0:
        return

    table = document.add_table(
        rows=len(rows),
        cols=column_count
    )

    table.style = "Table Grid"

    for row_index, row in enumerate(rows):

        cells = row.find_all(
            ["th", "td"],
            recursive=False
        )

        for column_index, cell in enumerate(cells):

            word_cell = table.cell(
                row_index,
                column_index
            )

            paragraph = word_cell.paragraphs[0]

            for child in cell.children:

                add_inline(
                    paragraph,
                    child,
                    bold=cell.name == "th"
                )

    document.add_paragraph()


# Dokumentumelemek kezelése

def add_block(document, element):

    if not isinstance(element, Tag):
        return

    tag = element.name

    # Címsorok

    if tag in (
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6"
    ):

        level = int(tag[1])

        paragraph = document.add_heading(
            "",
            level=level
        )

        for child in element.children:
            add_inline(paragraph, child)

        return

    # Bekezdések

    if tag == "p":

        paragraph = document.add_paragraph()

        for child in element.children:
            add_inline(paragraph, child)

        return

    # Felsorolások

    if tag in ("ul", "ol"):

        add_list(document, element)

        return

    # Táblázatok

    if tag == "table":

        add_table(document, element)

        return

    # Idézetek

    if tag == "blockquote":

        paragraph = document.add_paragraph(
            style="Quote"
        )

        for child in element.children:
            add_inline(paragraph, child)

        return

    # Kódblokkok

    if tag == "pre":

        paragraph = document.add_paragraph()

        run = paragraph.add_run(
            element.get_text()
        )

        run.font.name = "Consolas"
        run.font.size = Pt(10)

        return

    # Elválasztó

    if tag == "hr":

        document.add_paragraph()

        return

    # Egyéb szerkezeti elemek

    for child in element.children:

        if isinstance(child, Tag):
            add_block(document, child)


# Word-dokumentum generálása

def create_word_document(markdown_text):

    document = Document()

    section = document.sections[0]

    section.page_width = Cm(21)
    section.page_height = Cm(29.7)

    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.5)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)

    normal_style = document.styles["Normal"]

    normal_style.font.name = "Arial"
    normal_style.font.size = Pt(11)

    normal_style.paragraph_format.space_after = Pt(6)
    normal_style.paragraph_format.line_spacing = 1.15

    heading_sizes = {
        1: 20,
        2: 15,
        3: 13,
        4: 12,
        5: 11,
        6: 11
    }

    for level, size in heading_sizes.items():

        style = document.styles[
            f"Heading {level}"
        ]

        style.font.name = "Arial"
        style.font.size = Pt(size)
        style.font.bold = True

        style.paragraph_format.space_before = Pt(12)
        style.paragraph_format.space_after = Pt(6)

    html = markdown_parser.render(
        markdown_text
    )

    soup = BeautifulSoup(
        html,
        "html.parser"
    )

    for element in soup.children:

        add_block(document, element)

    output = BytesIO()

    document.save(output)

    output.seek(0)

    return output


# Word letöltési végpont

@word_export.get(
    "/api/v1/jobs/<job_id>/download"
)
def download_summary(job_id):

    if not re.fullmatch(
        r"[a-f0-9]{32}",
        job_id
    ):

        return jsonify({
            "error": "Érvénytelen azonosító."
        }), 400

    upload_dir = Path(
        current_app.config.get(
            "UPLOAD_FOLDER",
            Path(current_app.root_path) / "uploads"
        )
    )

    summary_path = (
        upload_dir
        / job_id
        / "summary.md"
    )

    if not summary_path.is_file():

        return jsonify({
            "error": (
                "Az elkészült összefoglaló "
                "nem található."
            )
        }), 404

    try:

        summary = summary_path.read_text(
            encoding="utf-8"
        ).strip()

        if not summary:

            return jsonify({
                "error": "Az összefoglaló üres."
            }), 400

        word_file = create_word_document(
            summary
        )

        return send_file(
            word_file,
            mimetype=WORD_MIME_TYPE,
            as_attachment=True,
            download_name="Osszefoglalo.docx"
        )

    except Exception:

        current_app.logger.exception(
            "Word-generálási hiba."
        )

        return jsonify({
            "error": (
                "Nem sikerült elkészíteni "
                "a Word-dokumentumot."
            )
        }), 500