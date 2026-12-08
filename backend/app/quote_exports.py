"""Build matching PDF and Excel exports from a saved quotation snapshot."""
from decimal import Decimal
from io import BytesIO
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle

_NAVY = "#16365A"
_COLUMNS = [
    ("SKU", "sku"), ("Description", "description"), ("HSN", "hsn"), ("Qty", "quantity"),
    ("Unit", "unit"), ("List rate", "list_price"), ("Net rate", "rate"), ("Disc. %", "discount_pct"),
    ("Taxable", "taxable"), ("GST %", "gst_rate"), ("CGST", "cgst"), ("SGST", "sgst"),
    ("IGST", "igst"), ("Total", "total"),
]
_TOTALS = [("Taxable value", "taxable"), ("CGST", "cgst"), ("SGST", "sgst"), ("IGST", "igst"),
           ("Rounding", "rounding"), ("Grand total", "total")]
_TEXT = {"sku", "description", "hsn", "unit"}


def _metadata(quote):
    dealer = quote["dealer"]
    return [
        ("Quotation", quote["number"]), ("Issued", quote["issued"]), ("Valid through", quote["valid_through"]),
        ("Dealer", dealer["name"]), ("City and state", f'{dealer["city"]}, {dealer["state"]}'),
        ("Sample GSTIN", dealer["gstin"]), ("Credit terms", dealer["credit_terms"]),
        ("Currency", quote["currency"]),
    ]


def write_excel(quote):
    output = BytesIO()
    book = Workbook()
    summary = book.active
    summary.title = "Quotation"
    summary.append([quote["company"]])
    summary.append(["Sample quotation"])
    for label, value in _metadata(quote):
        summary.append([label, value])
    summary.append([])
    for label, key in _TOTALS:
        summary.append([label, float(quote["totals"][key])])
        summary.cell(summary.max_row, 2).number_format = "#,##0.00"
    summary.column_dimensions["A"].width = 27
    summary.column_dimensions["B"].width = 40
    sheet = book.create_sheet("Items")
    sheet.append([label for label, _ in _COLUMNS])
    for line in quote["lines"]:
        sheet.append([line[key] if key in _TEXT else float(line[key]) for _, key in _COLUMNS])
        for column, (_, key) in enumerate(_COLUMNS, 1):
            cell = sheet.cell(sheet.max_row, column)
            if key in _TEXT:
                cell.data_type = "s"
            else:
                cell.number_format = "0.####" if key == "quantity" else "#,##0.00"
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    for column, width in enumerate((24, 43, 12, 10, 10, 14, 14, 12, 16, 12, 14, 14, 14, 16), 1):
        sheet.column_dimensions[get_column_letter(column)].width = width
    for row in (summary[1], sheet[1]):
        for cell in row:
            cell.fill = PatternFill("solid", fgColor=_NAVY[1:])
            cell.font = Font(bold=True, color="FFFFFF")
    for row in summary.iter_rows():
        for cell in row:
            if isinstance(cell.value, str):
                cell.data_type = "s"
    book.save(output)
    return output.getvalue()


def write_pdf(quote):
    output = BytesIO()
    styles = getSampleStyleSheet()
    header = Paragraph(escape(quote["company"]), styles["Title"])
    detail = "<br/>".join(f"<b>{label}</b> {escape(str(value))}" for label, value in _metadata(quote))
    rows = [[label for label, _ in _COLUMNS]]
    for line in quote["lines"]:
        row = []
        for _, key in _COLUMNS:
            value = line[key]
            if key == "description":
                value = Paragraph(escape(value), styles["BodyText"])
            elif key == "quantity":
                value = format(Decimal(value).normalize(), "f")
            elif key not in _TEXT and key != "quantity":
                value = f"{Decimal(value):,.2f}"
            row.append(value)
        rows.append(row)
    table = LongTable(rows, colWidths=[87, 144, 44, 38, 33, 49, 49, 42, 56, 42, 43, 43, 43, 57], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(_NAVY)),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F0F5FA")]),
        ("FONTSIZE", (0, 0), (-1, -1), 8), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (5, 1), (-1, -1), "RIGHT"),
    ]))
    totals = "<br/>".join(f"{label} <b>{Decimal(quote['totals'][key]):,.2f}</b>" for label, key in _TOTALS)
    document = SimpleDocTemplate(output, pagesize=landscape(A4), leftMargin=24, rightMargin=24,
                                 topMargin=24, bottomMargin=24, title=quote["number"])
    document.build([header, Paragraph("Sample quotation", styles["Heading2"]),
                    Paragraph(detail, styles["BodyText"]), Spacer(1, 14), table, Spacer(1, 14),
                    Paragraph(totals, styles["BodyText"])])
    return output.getvalue()
