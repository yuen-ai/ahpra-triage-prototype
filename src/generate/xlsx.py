"""A small .xlsx writer and reader using only the standard library (text cells only)."""
from __future__ import annotations

import re
import zipfile
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006"
HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
# style name -> (font, fill, border). Every cell is Text (format 49), so Excel never turns a typed
# date or registration number into something else.
STYLES = {"text": (0, 0, 0), "heading": (1, 0, 0), "brief_head": (2, 2, 1), "box_head": (1, 3, 1),
          "brief": (0, 4, 1), "box": (0, 5, 1)}
FILLS = ["44546A", "FFD966", "F2F2F2", "FFFBEB"]


def col(n: int) -> str:
    s = ""
    while n >= 0:
        s, n = chr(65 + n % 26) + s, n // 26 - 1
    return s


def styles() -> str:
    fonts = ('<font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="12"/><name val="Calibri"/></font>'
             '<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>')
    fills = '<fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>' + "".join(
        f'<fill><patternFill patternType="solid"><fgColor rgb="FF{c}"/><bgColor indexed="64"/></patternFill></fill>' for c in FILLS)
    side = "".join(f'<{s} style="thin"><color rgb="FFBFBFBF"/></{s}>' for s in ("left", "right", "top", "bottom"))
    xfs = "".join(f'<xf numFmtId="49" fontId="{f}" fillId="{b}" borderId="{e}" xfId="0" applyNumberFormat="1" applyFont="1" '
                  f'applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>'
                  for f, b, e in STYLES.values())
    return (f'{HEAD}<styleSheet xmlns="{NS}"><fonts count="3">{fonts}</fonts><fills count="{2 + len(FILLS)}">{fills}</fills>'
            f'<borders count="2"><border><left/><right/><top/><bottom/><diagonal/></border><border>{side}<diagonal/></border></borders>'
            f'<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            f'<cellXfs count="{len(STYLES)}">{xfs}</cellXfs></styleSheet>')


def height(row, widths) -> float:
    """Row height that fits the longest wrapped cell, because Excel does not work it out for new files."""
    lines = max(sum(max(1, -(-len(x) // max(1, int(w * 0.95)))) for x in text.split("\n")) for (text, _), w in zip(row, widths))
    return min(400, 16 * lines + 4)


def sheet_xml(sheet: dict) -> str:
    ids = {k: i for i, k in enumerate(STYLES)}
    view = ""
    if sheet.get("freeze"):
        r, c = sheet["freeze"]
        view = (f'<pane xSplit="{c}" ySplit="{r}" topLeftCell="{col(c)}{r + 1}" activePane="bottomRight" state="frozen"/>'
                '<selection pane="bottomRight"/>')
    cols = "".join(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>' for i, w in enumerate(sheet["widths"], 1))
    rows = []
    for n, row in enumerate(sheet["rows"], 1):
        cells = "".join(
            f'<c r="{col(k)}{n}" s="{ids[style]}"' + (f' t="inlineStr"><is><t xml:space="preserve">{escape(text)}</t></is></c>' if text else "/>")
            for k, (text, style) in enumerate(row))
        rows.append(f'<row r="{n}" ht="{height(row, sheet["widths"])}" customHeight="1">{cells}</row>')
    return (f'{HEAD}<worksheet xmlns="{NS}"><sheetViews><sheetView workbookViewId="0">{view}</sheetView></sheetViews>'
            f'<cols>{cols}</cols><sheetData>{"".join(rows)}</sheetData></worksheet>')


def write_xlsx(path, sheets: list[dict]) -> None:
    """sheets: {name, widths, rows: [[(text, style)]], freeze: (rows, columns)}"""
    n = range(1, len(sheets) + 1)
    main = "application/vnd.openxmlformats-officedocument.spreadsheetml"
    files = {
        "[Content_Types].xml": f'{HEAD}<Types xmlns="{PKG}/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            f'<Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="{main}.sheet.main+xml"/>'
            f'<Override PartName="/xl/styles.xml" ContentType="{main}.styles+xml"/>'
            + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="{main}.worksheet+xml"/>' for i in n) + "</Types>",
        "_rels/.rels": f'{HEAD}<Relationships xmlns="{PKG}/relationships"><Relationship Id="rId1" Type="{REL}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": f'{HEAD}<workbook xmlns="{NS}" xmlns:r="{REL}"><sheets>'
            + "".join(f'<sheet name="{escape(s["name"])}" sheetId="{i}" r:id="rId{i}"/>' for i, s in zip(n, sheets)) + "</sheets></workbook>",
        "xl/_rels/workbook.xml.rels": f'{HEAD}<Relationships xmlns="{PKG}/relationships">'
            + "".join(f'<Relationship Id="rId{i}" Type="{REL}/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in n)
            + f'<Relationship Id="rId{len(sheets) + 1}" Type="{REL}/styles" Target="styles.xml"/></Relationships>',
        "xl/styles.xml": styles(),
        **{f"xl/worksheets/sheet{i}.xml": sheet_xml(s) for i, s in zip(n, sheets)},
    }
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in files.items():
            z.writestr(name, text)


def read_xlsx(path, sheet: str) -> list[list[str]]:
    """Every row of one sheet as text. Also reads files saved by Excel (shared strings)."""
    t = f"{{{NS}}}"

    def text(el):  # rich text is split into runs; phonetic hints are ignored
        return "".join(x.text or "" for x in el.findall(f"{t}t") + el.findall(f"{t}r/{t}t"))
    with zipfile.ZipFile(path) as z:
        rid = next(s.get(f"{{{REL}}}id") for s in ET.fromstring(z.read("xl/workbook.xml")).iter(f"{t}sheet") if s.get("name") == sheet)
        target = next(r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels")) if r.get("Id") == rid)
        shared = ([text(si) for si in ET.fromstring(z.read("xl/sharedStrings.xml"))] if "xl/sharedStrings.xml" in z.namelist() else [])
        root = ET.fromstring(z.read(target.lstrip("/") if target.startswith("/") else f"xl/{target}"))
    out = []
    for row in root.iter(f"{t}row"):
        cells = {}
        for c in row.iter(f"{t}c"):
            k = 0
            for ch in re.match(r"[A-Z]+", c.get("r")).group():
                k = k * 26 + ord(ch) - 64
            v, inline = c.find(f"{t}v"), c.find(f"{t}is")
            cells[k - 1] = text(inline) if inline is not None else "" if v is None else shared[int(v.text)] if c.get("t") == "s" else v.text
        out.append([cells.get(i, "") for i in range(max(cells, default=-1) + 1)])
    return out
