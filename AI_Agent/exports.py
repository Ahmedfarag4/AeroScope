"""Download formats backed exclusively by the verified result and its chart."""
import csv
from datetime import datetime, timezone
from functools import lru_cache
from io import BytesIO, StringIO
import os
from pathlib import Path
import re

import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Flowable, Image, LongTable, SimpleDocTemplate, Spacer, TableStyle
import xlsxwriter

from .agent import ARABIC, label
from .charts import axis_label
from .insights import DIMENSIONS, findings, formatted, group_name, number_value, recommendation, tr


def csv_cell(value):
    if isinstance(value, str) and (
        value.startswith(("\t", "\r", "\n")) or value.lstrip(" \t\r\n\ufeff\u200b").startswith(
            ("=", "+", "-", "@", "＝", "＋", "－", "＠")
        )
    ):
        return "'" + value
    return value


def csv_bytes(result, language):
    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow([csv_cell(label(name, language)) for name in result.columns])
    writer.writerows([csv_cell(value) for value in row] for row in result.rows)
    return output.getvalue().encode("utf-8-sig")


def excel_bytes(result, language):
    buffer = BytesIO()
    with xlsxwriter.Workbook(buffer, {"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False}) as book:
        sheet = book.add_worksheet(tr(language, "Verified results", "النتائج المعتمدة"))
        if language == "ar":
            sheet.right_to_left()
        sheet.freeze_panes(3, 1)
        title = book.add_format({"bold": True, "font_size": 14, "font_color": "#0C263D"})
        metadata = book.add_format({"font_color": "#496480", "font_size": 10})
        formats = {
            "integer": book.add_format({"num_format": "#,##0"}),
            "decimal": book.add_format({"num_format": "#,##0.00####"}),
            "pct": book.add_format({"num_format": "0.00%"}),
        }
        sheet.write_string(0, 0, tr(language, "AeroScope AI | Verified results", "AeroScope AI | النتائج المعتمدة"), title)
        note = tr(language, "2015 US domestic flights", "الرحلات المحلية الأمريكية لعام 2015")
        if result.truncated:
            note += tr(language, " · Truncated query result", " · نتائج مقتطعة")
        sheet.write_string(1, 0, note, metadata)
        sheet.set_row(0, 22)
        columns = [{"header": label(name, language)} for name in result.columns]
        sheet.add_table(2, 0, 2 + max(1, len(result.rows)), len(columns) - 1,
                        {"style": "Table Style Medium 2", "columns": columns})
        for i, name in enumerate(result.columns):
            sheet.set_column(i, i, max(14, min(42, len(columns[i]["header"]) + 4)))
            for j, row in enumerate(result.rows, start=3):
                value = row[i]
                numeric = number_value(value)
                if numeric is not None:
                    if name.endswith("_pct"):
                        sheet.write_number(j, i, numeric / 100, formats["pct"])
                    else:
                        sheet.write_number(j, i, numeric, formats["integer" if type(value) is int else "decimal"])
                elif value is not None:
                    sheet.write_string(j, i, str(value))
    return buffer.getvalue()


def chart_png(figure):
    if os.name == "nt" and "BROWSER_PATH" not in os.environ:
        candidates = [Path(root) / suffix
                      for root in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")) if root
                      for suffix in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe")]
        browser = next((path for path in candidates if path.is_file()), None)
        if browser:
            os.environ.setdefault("BROWSER_PATH", str(browser))
    return figure.to_image(format="png", width=1080, height=530, scale=1.5)


@lru_cache(maxsize=1)
def report_font():
    paths = (
        os.environ.get("AEROSCOPE_REPORT_FONT"),
        Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    )
    fontfile = next((str(path) for path in paths if path and Path(path).is_file()), None)
    if not fontfile:
        raise ValueError("Set AEROSCOPE_REPORT_FONT to a TrueType font that supports Arabic, such as Arial or DejaVu Sans.")
    pdfmetrics.registerFont(TTFont("AeroScope", fontfile))
    return "AeroScope"


class ReportText(Flowable):
    def __init__(self, value, language, size=10, color="#17324D"):
        super().__init__()
        self.value = re.sub(r"[\u202a-\u202e\u2066-\u2069]", "", str(value))
        self.rtl, self.size = language == "ar", size
        self.font, self.color = report_font(), colors.HexColor(color)
        self.leading = size * 1.44

    def shaped(self, text):
        if not ARABIC.search(text):
            return text
        text = re.sub(r"(?<!\w)([+-]?\d[\d,.:\-]*(?:%| (?:UTC|pp))?)",
                      lambda match: "\u200e" + match[1] + "\u200e", text)
        return get_display(arabic_reshaper.reshape(text), base_dir="R").replace("\u200e", "")

    def wrap(self, available_width, available_height):
        self.width = available_width
        self.lines = []
        for paragraph in self.value.splitlines() or [""]:
            pending = ""
            for word in paragraph.split():
                candidate = f"{pending} {word}".strip()
                if pending and pdfmetrics.stringWidth(self.shaped(candidate), self.font, self.size) > self.width:
                    self.lines.append(self.shaped(pending))
                    pending = word
                else:
                    pending = candidate
                while pdfmetrics.stringWidth(self.shaped(pending), self.font, self.size) > self.width and len(pending) > 1:
                    cut = len(pending) - 1
                    while pdfmetrics.stringWidth(self.shaped(pending[:cut]), self.font, self.size) > self.width and cut > 1:
                        cut -= 1
                    self.lines.append(self.shaped(pending[:cut]))
                    pending = pending[cut:]
            self.lines.append(self.shaped(pending))
        self.height = self.leading * len(self.lines)
        return self.width, self.height

    def draw(self):
        self.canv.setFont(self.font, self.size)
        self.canv.setFillColor(self.color)
        for index, line in enumerate(self.lines):
            y = self.height - index * self.leading - self.size
            if self.rtl:
                self.canv.drawRightString(self.width, y, line)
            else:
                self.canv.drawString(0, y, line)


def pdf_bytes(result, language, question, summaries, chart=None, extra_findings=(), extra_methods=()):
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, title="AeroScope AI | Historical analysis", author="AeroScope AI",
                            leftMargin=40, rightMargin=40, topMargin=74, bottomMargin=48)
    story = []

    def text(value, size=10, color="#17324D"):
        return ReportText(value, language, size, color)

    def add(value, size=10, color="#17324D", gap=5):
        paragraph, spacer = text(value, size, color), Spacer(1, gap)
        if 15 <= size < 25:
            paragraph.keepWithNext = spacer.keepWithNext = True
        story.extend((paragraph, spacer))

    style = TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DFECF6")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F4FAFF")]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.HexColor("#92B6D4")),
    ])
    add(tr(language, "Historical aviation analysis", "تحليل الطيران التاريخي"), 25, "#0C263D", 8)
    date = datetime.now(timezone.utc).date().isoformat()
    add(tr(language, f"2015 US domestic flights · Generated {date} UTC", f"الرحلات المحلية الأمريكية لعام 2015 · تاريخ الإصدار {date} UTC"))
    clean_question = re.sub(r"[\x00-\x1f]+", " ", question).strip()
    add(clean_question[:360], 11, gap=12)
    add(tr(language, "Executive summary", "الملخص التنفيذي"), 15, "#0C263D")
    for summary in summaries[:3]:
        add(axis_label(summary.metric, language), 11, "#0C5C98")
        for line in findings(summary, language):
            add(line)
    if chart:
        picture = Image(BytesIO(chart), width=doc.width, height=doc.width * 530 / 1080)
        story.extend((Spacer(1, 6), picture, Spacer(1, 10)))
    add(tr(language, "Analytical findings", "النتائج التحليلية"), 15, "#0C263D")
    for summary in summaries[:3]:
        add(tr(language, f"{axis_label(summary.metric, language)} · n={summary.count}, missing={summary.missing}. "
               f"Median {formatted(summary.median)} · P10 {formatted(summary.p10)} · P90 {formatted(summary.p90)}.",
               f"{axis_label(summary.metric, language)} · عدد القيم {summary.count}، المفقود {summary.missing}. "
               f"الوسيط {formatted(summary.median)} · المئين 10 {formatted(summary.p10)} · المئين 90 {formatted(summary.p90)}."))
        for flag in summary.anomalies:
            add(tr(language, f"{flag.method.upper()} flag at {group_name(flag.group)} · observed {formatted(flag.value)} "
                   f"· baseline {formatted(flag.baseline)} · bounds {formatted(flag.lower)} to {formatted(flag.upper)}.",
                   f"تنبيه {flag.method.upper()} في {group_name(flag.group)} · المرصود {formatted(flag.value)} "
                   f"· خط الأساس {formatted(flag.baseline)} · الحدود {formatted(flag.lower)} إلى {formatted(flag.upper)}."))
    for line in extra_findings:
        add(line)
    add(tr(language, "Recommendations", "التوصيات"), 15, "#0C263D")
    for summary in summaries[:2]:
        add(recommendation(summary, language))
    add(tr(language, "Methodology and limitations", "المنهجية والقيود"), 15, "#0C263D")
    add(tr(language, "SQL Server analytical views, original AeroScope KPI definitions, and unweighted descriptive "
           "statistics across returned groups. Missing values are excluded. Statistical flags warrant review. "
           "The single historical year cannot establish recurring seasonality or current conditions.",
           "تستند النتائج إلى طرق العرض التحليلية وتعريفات المؤشرات الأصلية وإحصاءات وصفية غير مرجحة للمجموعات "
           "المعروضة. تستبعد القيم المفقودة. تستحق التنبيهات مراجعة. لا يثبت عام تاريخي واحد موسمية متكررة أو ظروفاً حالية."))
    for line in extra_methods:
        add(line)
    if result.truncated:
        add(tr(language, "The query result is truncated. Findings apply to the returned rows.",
               "نتائج الاستعلام مقتطعة. تقتصر الاستنتاجات على الصفوف المعروضة."))
    dimensions = [i for i, name in enumerate(result.columns) if name in DIMENSIONS]
    measures = [i for i, name in enumerate(result.columns) if name not in DIMENSIONS]
    batch_size = 5 - len(dimensions)
    for start in range(0, len(measures), batch_size):
        indices = dimensions + measures[start:start + batch_size]
        if language == "ar":
            indices.reverse()
        add(tr(language, "Verified data", "البيانات المعتمدة"), 15, "#0C263D")
        grid = [[text(axis_label(result.columns[i], language), 8) for i in indices]]
        grid.extend([text(formatted(number_value(row[i])) if number_value(row[i]) is not None
                          else ("—" if row[i] is None else row[i]), 8) for i in indices] for row in result.rows)
        story.extend((LongTable(grid, colWidths=[doc.width / len(indices)] * len(indices), repeatRows=1, style=style),
                      Spacer(1, 12)))

    def page(canvas, document):
        width, height = A4
        canvas.setFillColor(colors.HexColor("#0C263D"))
        canvas.rect(0, height - 52, width, 52, fill=1, stroke=0)
        canvas.setFillColor(colors.HexColor("#F4FAFF"))
        canvas.setFont(report_font(), 15)
        draw = canvas.drawRightString if language == "ar" else canvas.drawString
        draw(width - 40 if language == "ar" else 40, height - 33, "AeroScope AI")
        canvas.setFillColor(colors.HexColor("#496480"))
        canvas.setFont(report_font(), 9)
        canvas.drawCentredString(width / 2, 24, str(document.page))

    doc.build(story, onFirstPage=page, onLaterPages=page)
    return buffer.getvalue()
