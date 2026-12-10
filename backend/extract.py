import csv
import re
import zipfile
import xml.etree.ElementTree as ET
from itertools import islice
from pathlib import Path

MAX_TABLE_ROWS = 200
MAX_XML = 100 * 1024 * 1024  # védelem a túl nagy, kitömörödő XML-ek ellen


class ExtractError(Exception):
    """Érthető hiba, amit a felhasználónak is meg lehet mutatni."""


# --- Közös segédek -------------------------------------------------------------
def read_text_file(path):
    # Magyar fájloknál gyakori a régi cp1250 kódolás, ezért több kódolást próbálunk
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "cp1250"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def table_to_md(rows):
    rows = [
        [("" if c is None else str(c)).replace("|", "\\|").replace("\n", " ") for c in row]
        for row in rows
    ]
    rows = [r for r in rows if any(c.strip() for c in r)]  # üres sorok ki
    if not rows:
        return ""

    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]

    lines = [
        "| " + " | ".join(rows[0]) + " |",
        "| " + " | ".join(["---"] * width) + " |",
    ]
    for r in rows[1 : MAX_TABLE_ROWS + 1]:
        lines.append("| " + " | ".join(r) + " |")

    hidden = len(rows) - 1 - MAX_TABLE_ROWS
    if hidden > 0:
        lines.append(f"\n*(A táblázat további {hidden} sora kimaradt.)*")
    return "\n".join(lines)


# --- Word és PowerPoint: zip + XML, külső csomag nélkül -------------------------
def read_zip_xml(zf, name):
    if zf.getinfo(name).file_size > MAX_XML:
        raise ExtractError("A dokumentum belső szerkezete túl nagy.")
    return zf.read(name)


def local(tag):
    return tag.rsplit("}", 1)[-1]  # a névtér nélküli név


def para_text(p):
    parts = []
    for el in p.iter():
        name = local(el.tag)
        if name == "t" and el.text:
            parts.append(el.text)
        elif name == "tab":
            parts.append("\t")
        elif name in ("br", "cr"):
            parts.append("\n")
    return "".join(parts).strip()


def heading_level(p):
    style = p.find("{*}pPr/{*}pStyle")
    if style is None:
        return 0
    for key, value in style.attrib.items():
        if local(key) == "val":
            match = re.fullmatch(r"(?i)heading\s*(\d)", value)
            return int(match.group(1)) if match else 0
    return 0


def from_docx(path):
    try:
        with zipfile.ZipFile(path) as zf:
            xml = read_zip_xml(zf, "word/document.xml")
    except (zipfile.BadZipFile, KeyError):
        raise ExtractError("A fájl nem érvényes .docx dokumentum.")

    body = ET.fromstring(xml).find("{*}body")
    parts = []
    for child in body:
        kind = local(child.tag)
        if kind == "p":
            text = para_text(child)
            if not text:
                continue
            level = heading_level(child)
            parts.append("#" * min(level + 1, 6) + " " + text if level else text)
        elif kind == "tbl":
            rows = [
                [" ".join(para_text(p) for p in tc.iterfind(".//{*}p")).strip()
                 for tc in tr.findall("{*}tc")]
                for tr in child.iterfind(".//{*}tr")
            ]
            md = table_to_md(rows)
            if md:
                parts.append(md)
    return "\n\n".join(parts)


def from_pptx(path):
    try:
        with zipfile.ZipFile(path) as zf:
            slides = sorted(
                (int(m.group(1)), name)
                for name in zf.namelist()
                if (m := re.fullmatch(r"ppt/slides/slide(\d+)\.xml", name))
            )
            parts = []
            for number, name in slides:
                root = ET.fromstring(read_zip_xml(zf, name))
                texts = [para_text(p) for p in root.iterfind(".//{*}p")]
                texts = [t for t in texts if t]
                if texts:
                    parts.append(f"## {number}. dia\n\n" + "\n\n".join(texts))
    except zipfile.BadZipFile:
        raise ExtractError("A fájl nem érvényes .pptx dokumentum.")
    return "\n\n".join(parts)


# --- PDF -------------------------------------------------------------------------
def from_pdf(path):
    parts = []

    try:
        import pymupdf  # gyorsabb és pontosabb, de lefordított DLL-eket használ
    except ImportError:
        pymupdf = None

    if pymupdf is not None:
        with pymupdf.open(path) as doc:
            if doc.needs_pass:
                raise ExtractError("A PDF jelszóval védett.")
            for number, page in enumerate(doc, start=1):
                text = page.get_text().strip()
                if text:
                    parts.append(f"## {number}. oldal\n\n{text}")
    else:
        # Tartalék: tiszta Python (pip install pypdf)
        try:
            from pypdf import PdfReader
        except ImportError:
            raise ExtractError("A PDF olvasásához a pymupdf vagy a pypdf csomag szükséges.")
        reader = PdfReader(path)
        if reader.is_encrypted:
            raise ExtractError("A PDF jelszóval védett.")
        for number, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if text:
                parts.append(f"## {number}. oldal\n\n{text}")

    if not parts:
        raise ExtractError("Nem található szöveg, valószínűleg szkennelt dokumentum (OCR kell).")
    return "\n\n".join(parts)


# --- Excel, HTML, CSV --------------------------------------------------------------
def from_xlsx(path):
    from openpyxl import load_workbook

    wb = load_workbook(path, read_only=True, data_only=True)
    parts = []
    for ws in wb.worksheets:
        rows = [list(r) for r in islice(ws.iter_rows(values_only=True), 5000)]
        table = table_to_md(rows)
        if table:
            parts.append(f"## Munkalap: {ws.title}\n\n{table}")
    wb.close()
    return "\n\n".join(parts)


def from_html(path):
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(read_text_file(path), "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    lines = (line.strip() for line in soup.get_text("\n").splitlines())
    return "\n".join(line for line in lines if line)


def from_csv(path):
    text = read_text_file(path)
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    return table_to_md(list(csv.reader(text.splitlines(), dialect)))


EXTRACTORS = {
    ".pdf": from_pdf,
    ".docx": from_docx,
    ".xlsx": from_xlsx,
    ".pptx": from_pptx,
    ".html": from_html,
    ".csv": from_csv,
    ".txt": read_text_file,
    ".md": read_text_file,
}


def extract_text(path):
    extractor = EXTRACTORS.get(path.suffix.lower())
    if extractor is None:
        raise ExtractError("Ehhez a típushoz még nincs szövegkinyerés (képeknél az OCR később jön).")
    text = extractor(path).strip()
    if not text:
        raise ExtractError("A fájlban nem található szöveg.")
    return text