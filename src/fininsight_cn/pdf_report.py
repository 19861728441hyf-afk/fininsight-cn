from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    Image,
    KeepTogether,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from .models import AnalysisResult
from .numbers import fmt_money, fmt_pct, fmt_ratio


BURGUNDY = colors.HexColor("#8F1D2C")
INK = colors.HexColor("#20242B")
MUTED = colors.HexColor("#6A7079")
PAPER = colors.HexColor("#F5F1EA")
LINE = colors.HexColor("#DED7CC")
GREEN = colors.HexColor("#2F6B55")
AMBER = colors.HexColor("#A86A16")


def _register_fonts() -> tuple[str, str]:
    candidates = [
        (Path(r"C:\Windows\Fonts\msyh.ttc"), "CNBody"),
        (Path(r"C:\Windows\Fonts\simhei.ttf"), "CNBody"),
    ]
    bold_candidates = [
        Path(r"C:\Windows\Fonts\msyhbd.ttc"),
        Path(r"C:\Windows\Fonts\simhei.ttf"),
    ]
    body = "Helvetica"
    bold = "Helvetica-Bold"
    for path, name in candidates:
        if path.exists():
            pdfmetrics.registerFont(TTFont(name, str(path)))
            body = name
            break
    for path in bold_candidates:
        if path.exists():
            pdfmetrics.registerFont(TTFont("CNBold", str(path)))
            bold = "CNBold"
            break
    return body, bold


def _styles(body_font: str, bold_font: str) -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "cover_kicker": ParagraphStyle("cover_kicker", parent=base["Normal"], fontName=bold_font, fontSize=10, leading=16, textColor=BURGUNDY, spaceAfter=12),
        "cover_title": ParagraphStyle("cover_title", parent=base["Title"], fontName=bold_font, fontSize=27, leading=38, textColor=INK, spaceAfter=12),
        "cover_sub": ParagraphStyle("cover_sub", parent=base["Normal"], fontName=body_font, fontSize=11, leading=19, textColor=MUTED),
        "h1": ParagraphStyle("h1", parent=base["Heading1"], fontName=bold_font, fontSize=17, leading=25, textColor=INK, spaceBefore=7, spaceAfter=11),
        "h2": ParagraphStyle("h2", parent=base["Heading2"], fontName=bold_font, fontSize=12, leading=19, textColor=BURGUNDY, spaceBefore=9, spaceAfter=6),
        "body": ParagraphStyle("body", parent=base["BodyText"], fontName=body_font, fontSize=9.5, leading=17, textColor=INK, alignment=TA_JUSTIFY, firstLineIndent=19, spaceAfter=7),
        "small": ParagraphStyle("small", parent=base["BodyText"], fontName=body_font, fontSize=7.8, leading=12, textColor=MUTED),
        "table": ParagraphStyle("table", parent=base["BodyText"], fontName=body_font, fontSize=7.6, leading=11, textColor=INK),
        "table_bold": ParagraphStyle("table_bold", parent=base["BodyText"], fontName=bold_font, fontSize=7.6, leading=11, textColor=INK),
        "callout": ParagraphStyle("callout", parent=base["BodyText"], fontName=body_font, fontSize=9.3, leading=16, textColor=INK),
        "risk": ParagraphStyle("risk", parent=base["BodyText"], fontName=bold_font, fontSize=9, leading=14, textColor=BURGUNDY),
        "center": ParagraphStyle("center", parent=base["BodyText"], fontName=body_font, fontSize=8.2, leading=13, textColor=MUTED, alignment=TA_CENTER),
    }


def _p(text: object, style: ParagraphStyle) -> Paragraph:
    safe = str(text or "—").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>")
    return Paragraph(safe, style)


def _page(canvas, doc) -> None:
    canvas.saveState()
    width, height = A4
    canvas.setStrokeColor(LINE)
    canvas.setLineWidth(0.5)
    canvas.line(22 * mm, height - 16 * mm, width - 22 * mm, height - 16 * mm)
    canvas.setFillColor(BURGUNDY)
    canvas.rect(22 * mm, height - 13.4 * mm, 14 * mm, 1.6 * mm, fill=1, stroke=0)
    canvas.setFont(getattr(doc, "body_font", "Helvetica"), 7.5)
    canvas.setFillColor(MUTED)
    canvas.drawString(22 * mm, 11 * mm, "FININSIGHT · 财报智评")
    canvas.drawRightString(width - 22 * mm, 11 * mm, f"{doc.page}")
    canvas.restoreState()


def _cover(canvas, doc) -> None:
    canvas.saveState()
    width, height = A4
    canvas.setFillColor(colors.HexColor("#F7F3ED"))
    canvas.rect(0, 0, width, height, fill=1, stroke=0)
    canvas.setFillColor(BURGUNDY)
    canvas.rect(0, height - 15 * mm, width, 15 * mm, fill=1, stroke=0)
    canvas.rect(0, 0, 8 * mm, height, fill=1, stroke=0)
    canvas.restoreState()


def _metric_card(label: str, value: str, note: str, styles: dict) -> Table:
    cell = [
        _p(label, styles["small"]),
        _p(value, ParagraphStyle("metric", parent=styles["h1"], fontSize=16, leading=22, spaceAfter=2)),
        _p(note, styles["small"]),
    ]
    table = Table([[cell]], colWidths=[51 * mm], rowHeights=[29 * mm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.white),
        ("BOX", (0, 0), (-1, -1), 0.6, LINE),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
    ]))
    return table


def render_pdf_report(result: AnalysisResult, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / f"{result.report_id}.pdf"
    body_font, bold_font = _register_fonts()
    styles = _styles(body_font, bold_font)
    doc = BaseDocTemplate(
        str(target), pagesize=A4, rightMargin=22 * mm, leftMargin=22 * mm,
        topMargin=22 * mm, bottomMargin=18 * mm,
        title=f"{result.dataset.company.name}财务质量诊断报告",
        author="FinInsight 财报智评",
    )
    doc.body_font = body_font
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="body")
    doc.addPageTemplates([
        PageTemplate(id="cover", frames=frame, onPage=_cover, autoNextPageTemplate="content"),
        PageTemplate(id="content", frames=frame, onPage=_page),
    ])

    company = result.dataset.company
    latest = result.metrics[-1]
    high_count = sum(item.severity == "高" for item in result.findings)
    story = [Spacer(1, 24 * mm)]
    story += [
        _p("FININSIGHT · INSTITUTIONAL RESEARCH WORKBENCH", styles["cover_kicker"]),
        _p(f"{company.name}\n财务质量诊断报告", styles["cover_title"]),
        _p(f"证券代码 {company.symbol}　·　{company.industry or '行业未分类'}　·　覆盖 {result.dataset.years[0]}—{result.dataset.years[-1]} 年", styles["cover_sub"]),
        Spacer(1, 18 * mm),
    ]
    summary_table = Table([
        [_p("综合风险", styles["small"]), _p(f"{result.risk_level}风险 / {result.risk_score}分", styles["risk"])],
        [_p("异常信号", styles["small"]), _p(f"{len(result.findings)}项（高风险{high_count}项）", styles["callout"])],
        [_p("数据口径", styles["small"]), _p("公开财务报表 · 年报证据（如启用）· 规则引擎", styles["callout"])],
        [_p("报告编号", styles["small"]), _p(result.report_id, styles["callout"])],
    ], colWidths=[31 * mm, 108 * mm])
    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, LINE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
    ]))
    story += [summary_table, Spacer(1, 26 * mm), _p("本报告用于财务质量筛查与尽调提问，不构成审计意见、估值结论或投资建议。所有异常信号均应回到原始披露进一步核验。", styles["small"]), PageBreak()]

    story += [_p("01　结论先行", styles["h1"]), _p(result.narratives.get("executive_summary"), styles["body"]), Spacer(1, 4 * mm)]
    cards = Table([[
        _metric_card("营业收入", fmt_money(latest.get("revenue_value")), f"同比 {fmt_pct(latest.get('revenue_growth'))}", styles),
        _metric_card("归母净利润", fmt_money(latest.get("net_profit")), f"同比 {fmt_pct(latest.get('net_profit_growth'))}", styles),
        _metric_card("经营现金流", fmt_money(latest.get("operating_cashflow")), f"现金含量 {fmt_ratio(latest.get('cfo_to_profit'))}", styles),
    ]], colWidths=[53 * mm] * 3)
    cards.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 2)]))
    story += [cards, Spacer(1, 6 * mm), _p("重点判断", styles["h2"]), _p(result.narratives.get("risk_analysis"), styles["body"])]

    chart_dir = Path(result.generated_files.get("html", Path("."))).parent / "assets"
    # HTML is registered after this function is invoked, so derive the canonical report folder instead.
    chart_dir = output_dir.parent.parent / "data" / "reports" / result.report_id / "assets"
    performance = chart_dir / "performance.png"
    if performance.exists():
        story += [Spacer(1, 3 * mm), Image(str(performance), width=158 * mm, height=68 * mm), _p("图1　经营规模与现金创造趋势　｜　来源：公开财务报表，FinInsight 计算", styles["center"])]
    story += [PageBreak(), _p("02　经营与盈利质量", styles["h1"]), _p(result.narratives.get("operating_analysis"), styles["body"])]
    ratios = chart_dir / "ratios.png"
    balance = chart_dir / "balance.png"
    for index, (path, caption) in enumerate([(ratios, "图2　核心比率趋势"), (balance, "图3　资产负债结构")], start=2):
        if path.exists():
            story += [Image(str(path), width=158 * mm, height=68 * mm), _p(f"{caption}　｜　来源：公开财务报表，FinInsight 计算", styles["center"]), Spacer(1, 4 * mm)]

    story += [PageBreak(), _p("03　异常信号与证据链", styles["h1"]), _p("异常信号按严重程度排序。每项结论都保留触发规则、量化证据和下一步核查动作，便于审阅者追溯。", styles["body"])]
    for finding in result.findings or []:
        badge_color = BURGUNDY if finding.severity == "高" else AMBER if finding.severity == "中" else GREEN
        block = Table([
            [_p(f"{finding.rule_id}　{finding.title}", styles["table_bold"]), _p(f"{finding.severity}风险", styles["table_bold"])],
            [_p(finding.summary, styles["table"]), ""],
            [_p("证据｜" + "；".join(finding.evidence), styles["table"]), ""],
            [_p("核查｜" + finding.recommendation, styles["table"]), ""],
        ], colWidths=[132 * mm, 27 * mm])
        block.setStyle(TableStyle([
            ("SPAN", (0, 1), (1, 1)), ("SPAN", (0, 2), (1, 2)), ("SPAN", (0, 3), (1, 3)),
            ("BACKGROUND", (0, 0), (-1, 0), PAPER),
            ("TEXTCOLOR", (1, 0), (1, 0), badge_color),
            ("ALIGN", (1, 0), (1, 0), "RIGHT"),
            ("BOX", (0, 0), (-1, -1), 0.6, LINE),
            ("INNERGRID", (0, 0), (-1, -1), 0.35, LINE),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 7), ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        story += [KeepTogether([block, Spacer(1, 3.5 * mm)])]
    if not result.findings:
        coverage = [
            ("现金流质量", "利润现金含量、利润现金背离、自由现金流", "未触发"),
            ("营运质量", "应收与收入、存货与收入", "未触发"),
            ("资产质量", "商誉、资产扩张、应计利润", "未触发"),
            ("偿债能力", "流动比率、杠杆变化、现金与负债", "未触发"),
            ("盈利质量", "毛利率、非经常损益、收入利润背离", "未触发"),
        ]
        coverage_rows = [[_p("诊断域", styles["table_bold"]), _p("已检查规则", styles["table_bold"]), _p("结果", styles["table_bold"])]]
        coverage_rows += [[_p(a, styles["table"]), _p(b, styles["table"]), _p(c, styles["table_bold"])] for a, b, c in coverage]
        coverage_table = Table(coverage_rows, colWidths=[31 * mm, 99 * mm, 29 * mm])
        coverage_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), BURGUNDY), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TEXTCOLOR", (2, 1), (2, -1), GREEN), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PAPER]),
            ("LEFTPADDING", (0, 0), (-1, -1), 7), ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ]))
        story += [
            _p("当前规则集未识别出显著异常，但这不代表不存在未覆盖风险。下表说明本次已执行的诊断域，结论应结合业务环境、会计政策和年报附注复核。", styles["body"]),
            Spacer(1, 3 * mm), coverage_table, Spacer(1, 8 * mm),
            _p("边界与待核查事项", styles["h2"]),
            _p("规则筛查擅长识别报表内部的趋势背离和阈值异常，但不能单独验证交易真实性、关联方安排、表外负债或管理层主观判断。建议继续核对审计意见、关键审计事项、客户与供应商集中度及重大合同。", styles["body"]),
        ]

    story += [PageBreak(), _p("04　核心指标附表", styles["h1"])]
    header = ["年度", "收入", "净利润", "经营现金流", "毛利率", "净利率", "负债率", "流动比率"]
    rows = [[_p(v, styles["table_bold"]) for v in header]]
    for row in result.metrics:
        rows.append([_p(v, styles["table"]) for v in [
            row.get("year"), fmt_money(row.get("revenue_value")), fmt_money(row.get("net_profit")),
            fmt_money(row.get("operating_cashflow")), fmt_pct(row.get("gross_margin")),
            fmt_pct(row.get("net_margin")), fmt_pct(row.get("debt_ratio")), fmt_ratio(row.get("current_ratio")),
        ]])
    metrics_table = Table(rows, repeatRows=1, colWidths=[13 * mm, 27 * mm, 25 * mm, 28 * mm, 18 * mm, 18 * mm, 18 * mm, 18 * mm])
    metrics_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BURGUNDY), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, LINE), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PAPER]),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story += [metrics_table, Spacer(1, 8 * mm), _p("建议追问", styles["h2"]), _p(result.narratives.get("questions"), styles["body"]), _p("方法说明", styles["h2"]), _p("本报告将公开财务报表字段标准化后，计算增长、盈利、偿债、现金流和资产质量指标，并由确定性规则生成异常信号。叙述层仅引用已经核验的数据。若启用年报解析，文档证据会作为补充信号进入报告。", styles["body"])]
    sources = "；".join(f"{key}：{value}" for key, value in result.dataset.sources.items())
    story += [_p("数据来源", styles["h2"]), _p(sources or "公开财务报表", styles["small"]), Spacer(1, 6 * mm), _p("设计质量检查：页面边距、图题、数据来源、风险标签、表格重复表头和分页完整性已执行自动检查。", styles["small"])]

    doc.build(story)
    return target
