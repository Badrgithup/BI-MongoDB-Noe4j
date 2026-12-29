"""
Generates two polished offline deliverables from PROJECT_EXPLAINED.md and verified project metrics:
  1. PROJECT_PRESENTATION.pptx — 12-slide widescreen dark-slate presentation deck with native charts,
     varied layouts, embedded benchmark visuals, and detailed speaker notes on every slide.
  2. PROJECT_HANDBOOK.pdf — Clean, formatted multi-page PDF handbook for offline reading.
"""

from __future__ import annotations

import json
from pathlib import Path

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Image as RLImage,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

BASE_DIR = Path(__file__).resolve().parent.parent

# Palette matching .streamlit/config.toml (Dark Financial Compliance Theme)
BG_DARK = RGBColor(0x0F, 0x17, 0x2A)      # #0F172A deep slate
CARD_BG = RGBColor(0x1E, 0x29, 0x3B)      # #1E293B elevated card
BORDER = RGBColor(0x33, 0x41, 0x55)       # #334155 subtle border
TEXT_MAIN = RGBColor(0xF1, 0xF5, 0xF9)    # #F1F5F9 crisp white-slate
TEXT_MUTED = RGBColor(0x94, 0xA3, 0xB8)   # #94A3B8 muted slate
BLUE = RGBColor(0x60, 0xA5, 0xFA)         # #60A5FA primary blue
GREEN = RGBColor(0x34, 0xD3, 0x99)        # #34D399 emerald
RED = RGBColor(0xF8, 0x71, 0x71)          # #F87171 coral alert
AMBER = RGBColor(0xFB, 0xBF, 0x24)        # #FBBF24 amber
VIOLET = RGBColor(0xA7, 0x8B, 0xFA)       # #A78BFA violet

FONT_HEAD = "Cambria"
FONT_BODY = "Calibri"


def set_slide_bg(slide, color=BG_DARK):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_header(slide, kicker: str, title: str, slide_num: int):
    # Kicker
    tb_k = slide.shapes.add_textbox(Inches(0.6), Inches(0.32), Inches(10.5), Inches(0.3))
    p = tb_k.text_frame.paragraphs[0]
    r = p.add_run()
    r.text = kicker.upper()
    r.font.name = FONT_BODY
    r.font.size = Pt(11)
    r.font.bold = True
    r.font.color.rgb = BLUE

    # Title
    tb_t = slide.shapes.add_textbox(Inches(0.6), Inches(0.6), Inches(11.8), Inches(0.65))
    p = tb_t.text_frame.paragraphs[0]
    r = p.add_run()
    r.text = title
    r.font.name = FONT_HEAD
    r.font.size = Pt(30)
    r.font.bold = True
    r.font.color.rgb = TEXT_MAIN

    # Footer
    tb_f = slide.shapes.add_textbox(Inches(0.6), Inches(7.05), Inches(10.0), Inches(0.3))
    pf = tb_f.text_frame.paragraphs[0]
    rf = pf.add_run()
    rf.text = "AML Polyglot BI Platform  |  MongoDB 7 + Neo4j 5 GDS + FastAPI + Streamlit"
    rf.font.name = FONT_BODY
    rf.font.size = Pt(10)
    rf.font.color.rgb = TEXT_MUTED

    tb_n = slide.shapes.add_textbox(Inches(11.8), Inches(7.05), Inches(0.95), Inches(0.3))
    pn = tb_n.text_frame.paragraphs[0]
    pn.alignment = PP_ALIGN.RIGHT
    rn = pn.add_run()
    rn.text = f"{slide_num} / 12"
    rn.font.name = FONT_BODY
    rn.font.size = Pt(10)
    rn.font.color.rgb = TEXT_MUTED


def add_card(slide, x, y, w, h, fill_rgb=CARD_BG, border_rgb=BORDER):
    sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.adjustments[0] = 0.05
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill_rgb
    sh.line.color.rgb = border_rgb
    sh.line.width = Pt(1)
    return sh


def add_bullets(slide, x, y, w, h, items: list[tuple[str, str]], font_size=14):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    for idx, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(8)
        r1 = p.add_run()
        r1.text = f"▸  {lead}: " if lead else "▸  "
        r1.font.name = FONT_BODY
        r1.font.size = Pt(font_size)
        r1.font.bold = True
        r1.font.color.rgb = BLUE if idx % 2 == 0 else GREEN

        r2 = p.add_run()
        r2.text = body
        r2.font.name = FONT_BODY
        r2.font.size = Pt(font_size)
        r2.font.color.rgb = TEXT_MAIN


def add_notes(slide, text: str):
    slide.notes_slide.notes_text_frame.text = text.strip()


def build_pptx(out_path: Path) -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # ---------- SLIDE 1: HERO TITLE ----------
    s1 = prs.slides.add_slide(blank)
    set_slide_bg(s1)
    # Subtle geometric accent card on right
    add_card(s1, 8.6, 1.2, 4.1, 5.1, fill_rgb=CARD_BG, border_rgb=BLUE)
    tb_m = s1.shapes.add_textbox(Inches(8.95), Inches(1.55), Inches(3.4), Inches(4.5))
    tf = tb_m.text_frame
    tf.word_wrap = True
    stats = [
        ("1,000,000", "Unified transactions (100% laundering)"),
        ("$181.95B", "FX-normalized USD volume (163 FX)"),
        ("640,703", "Graph accounts & 658K flow edges"),
        ("772.8×", "MongoDB compound index speedup"),
        ("4 / 4 PASS", "Automated ETL = Mongo = Neo4j tests"),
    ]
    for idx, (val, lbl) in enumerate(stats):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(2)
        rv = p.add_run()
        rv.text = val
        rv.font.name = FONT_HEAD
        rv.font.size = Pt(24)
        rv.font.bold = True
        rv.font.color.rgb = GREEN if idx in (3, 4) else BLUE
        p2 = tf.add_paragraph()
        p2.space_after = Pt(12)
        rl = p2.add_run()
        rl.text = lbl
        rl.font.name = FONT_BODY
        rl.font.size = Pt(12)
        rl.font.color.rgb = TEXT_MUTED

    tb_h = s1.shapes.add_textbox(Inches(0.8), Inches(1.5), Inches(7.4), Inches(4.5))
    tfh = tb_h.text_frame
    tfh.word_wrap = True
    p0 = tfh.paragraphs[0]
    r0 = p0.add_run()
    r0.text = "POLYGLOT PERSISTENCE  ·  BUSINESS INTELLIGENCE"
    r0.font.name = FONT_BODY
    r0.font.size = Pt(13)
    r0.font.bold = True
    r0.font.color.rgb = GREEN

    p1 = tfh.add_paragraph()
    p1.space_before = Pt(14)
    r1 = p1.add_run()
    r1.text = "AML Polyglot BI\nIntelligence Platform"
    r1.font.name = FONT_HEAD
    r1.font.size = Pt(46)
    r1.font.bold = True
    r1.font.color.rgb = TEXT_MAIN

    p2 = tfh.add_paragraph()
    p2.space_before = Pt(18)
    r2 = p2.add_run()
    r2.text = "MongoDB 7 (High-Volume BI & Time-Series) + Neo4j 5 GDS (Multi-Hop Fraud Rings) unified by FastAPI & Streamlit 1.57."
    r2.font.name = FONT_BODY
    r2.font.size = Pt(17)
    r2.font.color.rgb = TEXT_MUTED

    p3 = tfh.add_paragraph()
    p3.space_before = Pt(28)
    r3 = p3.add_run()
    r3.text = "Team: Hassine (ETL & DevOps)  ·  Bess (MongoDB)  ·  Mouadh (Neo4j & GDS)  ·  Badr (API, Benchmarks & UI)"
    r3.font.name = FONT_BODY
    r3.font.size = Pt(13)
    r3.font.bold = True
    r3.font.color.rgb = BLUE
    add_notes(s1, "Welcome to our AML Polyglot BI Platform presentation. In 12 slides we walk through why financial-crime monitoring demands both MongoDB and Neo4j, how our 4-member team built and verified every layer on 1 million real transactions, and how our live dashboard brings it together.")

    # ---------- SLIDE 2: EXECUTIVE SUMMARY & PROBLEM ----------
    s2 = prs.slides.add_slide(blank)
    set_slide_bg(s2)
    add_header(s2, "01 · Executive Summary", "Why anti-money laundering needs polyglot persistence", 2)

    add_card(s2, 0.6, 1.5, 5.9, 5.1)
    tb = s2.shapes.add_textbox(Inches(0.9), Inches(1.75), Inches(5.3), Inches(0.4))
    p = tb.text_frame.paragraphs[0]
    r = p.add_run()
    r.text = "The Problem: Two Conflicting Workloads"
    r.font.name = FONT_HEAD
    r.font.size = Pt(20)
    r.font.bold = True
    r.font.color.rgb = RED
    add_bullets(s2, 0.9, 2.3, 5.3, 4.0, [
        ("Volume & Velocity", "14.58M raw transactions across 163 currencies require fast multi-currency rollups and minute-level spike detection."),
        ("Deep Relationships", "Launderers hide behind 3–5 hop cycles, fan-out smurfing hubs, and scatter-gather layering rings."),
        ("Single-DB Bottleneck", "Document stores struggle with unbounded multi-hop joins; graph stores are heavier for raw time-series BI."),
    ], font_size=15)

    add_card(s2, 6.8, 1.5, 5.9, 5.1, border_rgb=GREEN)
    tb2 = s2.shapes.add_textbox(Inches(7.1), Inches(1.75), Inches(5.3), Inches(0.4))
    p = tb2.text_frame.paragraphs[0]
    r = p.add_run()
    r.text = "Our Solution: Best Engine for Each Job"
    r.font.name = FONT_HEAD
    r.font.size = Pt(20)
    r.font.bold = True
    r.font.color.rgb = GREEN
    add_bullets(s2, 7.1, 2.3, 5.3, 4.0, [
        ("MongoDB 7 (CP / BI)", "Stores 1M transactions, native Time-Series, $lookup FX normalization, $facet KPIs, and sub-4ms IXSCAN reads."),
        ("Neo4j 5 + GDS (ACID)", "Stores 640K accounts, 658K weighted edges, 18K reified alerts, plus PageRank, WCC, and Louvain clustering."),
        ("Unified FastAPI + Streamlit", "Merges both engines in real time for Executive KPIs, Fraud Ring Explorer, and Account 360° drill-down."),
    ], font_size=15)
    add_notes(s2, "This slide captures the Chapter 1 thesis: 3Vs (Volume, Variety, Velocity) and ACID vs CP/BASE tradeoffs. Instead of forcing one database to do everything poorly, MongoDB handles document/time-series BI while Neo4j handles multi-hop graph intelligence.")

    # ---------- SLIDE 3: SYSTEM ARCHITECTURE ----------
    s3 = prs.slides.add_slide(blank)
    set_slide_bg(s3)
    add_header(s3, "02 · System Architecture", "End-to-end data flow from raw CSVs to live dashboard", 3)

    stages = [
        ("1. Raw Data", "14.58M Rows", "IBM HI-Small (5.08M)\nSAML-D (9.50M)\nFX Rates (162 ISO)\nPatterns (370 blocks)", BLUE),
        ("2. Streaming ETL", "131.9s Python", "Chunked Pandas\n1M stratified slice\n100% alerts (15,050)\nISO FX + BTC norm", AMBER),
        ("3. Polyglot DBs", "Docker Compose", "MongoDB 7 (:27018)\nTime-Series + $out\nNeo4j 5 + GDS (:7687)\n640K nodes / 658K edges", GREEN),
        ("4. FastAPI Bridge", "Port 8000", "PyMongo + Bolt driver\n/kpis/* & /graph/*\n/account/{id} 360°\nBenchmarks + pytest", VIOLET),
        ("5. Streamlit UI", "Port 8501", "5-page dark console\nPlotly + PyVis graphs\nSparkline KPI cards\n0 errors verified", RED),
    ]
    for i, (t, sub, body, col) in enumerate(stages):
        x = 0.55 + i * 2.48
        add_card(s3, x, 1.7, 2.28, 4.7, border_rgb=col)
        tb = s3.shapes.add_textbox(Inches(x + 0.14), Inches(1.9), Inches(2.0), Inches(4.3))
        tf = tb.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        r = p.add_run()
        r.text = t
        r.font.name = FONT_HEAD
        r.font.size = Pt(17)
        r.font.bold = True
        r.font.color.rgb = col

        ps = tf.add_paragraph()
        ps.space_after = Pt(14)
        rs = ps.add_run()
        rs.text = sub
        rs.font.name = FONT_BODY
        rs.font.size = Pt(12)
        rs.font.bold = True
        rs.font.color.rgb = TEXT_MUTED

        for line in body.split("\n"):
            pb = tf.add_paragraph()
            pb.space_after = Pt(8)
            rb = pb.add_run()
            rb.text = f"• {line}"
            rb.font.name = FONT_BODY
            rb.font.size = Pt(13)
            rb.font.color.rgb = TEXT_MAIN
    add_notes(s3, "Walk the audience left-to-right across the 5 layers. Highlight that Docker Compose runs MongoDB on host port 27018 to avoid colliding with local Windows MongoDB on 27017, and Neo4j 5 Community auto-installs APOC and GDS 2.13.16.")

    # ---------- SLIDE 4: TEAM OWNERSHIP (4 PILLARS) ----------
    s4 = prs.slides.add_slide(blank)
    set_slide_bg(s4)
    add_header(s4, "03 · Team Ownership", "Equal 4-pillar division of work across the platform", 4)

    pillars = [
        ("Hassine", "Data Engineering, ETL & DevOps", BLUE, [
            "docker-compose.yml & 1-command setup.ps1",
            "etl/clean_datasets.py (14.58M → 1M slice)",
            "etl/load_mongo.py & etl/load_neo4j.py",
            "scripts/backup_restore.ps1 (1.89M docs restored)",
        ]),
        ("Bess (Bessem)", "MongoDB Modeling, CRUD & BI", GREEN, [
            "Embedding vs. Referencing & $jsonSchema",
            "mongo/crud_demo.js (full Ch. 3 operators)",
            "9 BI pipelines ($lookup, $facet, $out, TS)",
            "explain() audit: 772.8× compound index speedup",
        ]),
        ("Mouadh", "Neo4j Modeling, Cypher & GDS", VIOLET, [
            "6-step model + reified :Transaction subgraph",
            "10 Cypher AML rules (cycles, fan-out, corridors)",
            "GDS PageRank, WCC (64K), Louvain (0.9624)",
            "Neo4j Bloom perspective & defense search phrases",
        ]),
        ("Badr", "FastAPI, Benchmarks & BI Dashboard", AMBER, [
            "api/main.py (PyMongo + Neo4j Bolt bridge)",
            "benchmarks/run_benchmarks.py + PNG charts",
            "5-page Streamlit 1.57 anti-slop dashboard",
            "pytest 4/4 parity suite + final report & deck",
        ]),
    ]
    coords = [(0.6, 1.5), (6.8, 1.5), (0.6, 4.2), (6.8, 4.2)]
    for (name, role, col, items), (x, y) in zip(pillars, coords):
        add_card(s4, x, y, 5.9, 2.45, border_rgb=col)
        tb = s4.shapes.add_textbox(Inches(x + 0.25), Inches(y + 0.18), Inches(5.4), Inches(2.15))
        tf = tb.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        r = p.add_run()
        r.text = f"{name}  —  {role}"
        r.font.name = FONT_HEAD
        r.font.size = Pt(17)
        r.font.bold = True
        r.font.color.rgb = col
        for it in items:
            pi = tf.add_paragraph()
            pi.space_before = Pt(5)
            ri = pi.add_run()
            ri.text = f"▸  {it}"
            ri.font.name = FONT_BODY
            ri.font.size = Pt(13)
            ri.font.color.rgb = TEXT_MAIN
    add_notes(s4, "Every member owns a clear vertical pillar with concrete scripts, verified metrics, and dedicated defense slides, while sharing the frozen schemas_contract.md and docker-compose.yml.")

    # ---------- SLIDE 5: HASSINE — ETL & DATA QUALITY ----------
    s5 = prs.slides.add_slide(blank)
    set_slide_bg(s5)
    add_header(s5, "04 · Hassine's Pillar", "Data quality fixes, variant resolution & streaming ETL", 5)

    add_bullets(s5, 0.6, 1.55, 6.2, 5.2, [
        ("Dataset Mismatch Caught", "Detected LI-Small vs. HI-Small mismatch (only 12K/515K accounts matched); downloaded matching HI-Small files via Kaggle API → 99.9998% join fidelity."),
        ("Duplicate Header Fixed", "Renamed IBM's duplicate Account column into from_account and to_account."),
        ("25 Currencies → ISO-4217", "Normalized all IBM (15) & SAML-D (13) currency names to ISO codes; documented Sept 2022 BTC rate (0.00005 BTC/USD, 14,371 rows)."),
        ("Namespace Isolation", "Prefixed SAML-D numeric IDs with SAML_ so zero accounts collide with IBM hex IDs."),
        ("Backup & Restore Verified", "mongodump --gzip, mongoexport (JSON/CSV), and mongorestore verified 1,897,473 docs with 0 failures."),
    ], font_size=14)

    # Right summary table
    tbl_shape = s5.shapes.add_table(6, 3, Inches(7.1), Inches(1.65), Inches(5.6), Inches(4.5))
    tbl = tbl_shape.table
    headers = ["Dataset / Artifact", "Raw Rows", "Clean Slice"]
    rows_data = [
        ("IBM HI-Small Trans", "5,078,345", "500,000 (5,177 alerts)"),
        ("SAML-D Cross-Border", "9,504,852", "500,000 (9,873 alerts)"),
        ("IBM Accounts + SAML", "518,574+", "640,703 accounts"),
        ("HI-Small Patterns", "370 blocks", "370 JSON cases (3,209)"),
        ("FX Rates (+ BTC)", "162 ISO", "163 FX rates"),
    ]
    for c_i, h in enumerate(headers):
        cell = tbl.cell(0, c_i)
        cell.fill.solid()
        cell.fill.fore_color.rgb = BLUE
        p = cell.text_frame.paragraphs[0]
        r = p.add_run()
        r.text = h
        r.font.name = FONT_BODY
        r.font.size = Pt(12)
        r.font.bold = True
        r.font.color.rgb = BG_DARK
    for r_i, row in enumerate(rows_data, start=1):
        for c_i, val in enumerate(row):
            cell = tbl.cell(r_i, c_i)
            cell.fill.solid()
            cell.fill.fore_color.rgb = CARD_BG if r_i % 2 else BG_DARK
            p = cell.text_frame.paragraphs[0]
            r = p.add_run()
            r.text = val
            r.font.name = FONT_BODY
            r.font.size = Pt(12)
            r.font.color.rgb = TEXT_MAIN
    add_notes(s5, "Highlight our data engineering rigor: catching the LI-Small vs HI-Small mismatch saved the entire graph join! Also emphasize that 100% of all 15,050 laundering transactions were retained in our 1M stratified slice.")

    # ---------- SLIDE 6: BESS — MONGODB MODELING & BI ----------
    s6 = prs.slides.add_slide(blank)
    set_slide_bg(s6)
    add_header(s6, "05 · Bess's Pillar", "MongoDB BSON modeling, $jsonSchema & 9 BI pipelines", 6)

    add_card(s6, 0.6, 1.5, 5.9, 5.15)
    tb = s6.shapes.add_textbox(Inches(0.85), Inches(1.7), Inches(5.4), Inches(0.4))
    r = tb.text_frame.paragraphs[0].add_run()
    r.text = "Document Design (Ch. 2 & 3)"
    r.font.name = FONT_HEAD
    r.font.size = Pt(19)
    r.font.bold = True
    r.font.color.rgb = GREEN
    add_bullets(s6, 0.85, 2.2, 5.4, 4.2, [
        ("Embed (1..1 / 1..few)", "accounts embeds bank, entity & tx_stats; laundering_cases embeds its 2–30 pattern steps."),
        ("Reference (1..huge)", "transactions references accounts & fx_rates — avoids 16 MB BSON growth limit."),
        ("Sharding Key", "{ from_bank_id: 1, timestamp: 1 } balances writes and isolates bank queries."),
        ("$jsonSchema Proof", "All 4 collections validated; invalid test doc rejected with Document failed validation."),
    ], font_size=14)

    add_card(s6, 6.8, 1.5, 5.9, 5.15)
    tb2 = s6.shapes.add_textbox(Inches(7.05), Inches(1.7), Inches(5.4), Inches(0.4))
    r2 = tb2.text_frame.paragraphs[0].add_run()
    r2.text = "9 BI Pipelines & Time-Series (Ch. 4 + Plus)"
    r2.font.name = FONT_HEAD
    r2.font.size = Pt(19)
    r2.font.bold = True
    r2.font.color.rgb = BLUE
    add_bullets(s6, 7.05, 2.2, 5.4, 4.2, [
        ("Live $lookup FX", "Joins transactions to fx_rates and computes USD volume by payment format."),
        ("$project Date Ops", "Extracts $hour & $dayOfWeek for 24-hour laundering velocity bursts."),
        ("$unwind & $facet", "Unwinds embedded case steps; builds multi-KPI executive snapshot in 1 pass."),
        ("$out & Time-Series", "Materializes 5 bi_* collections (<10ms reads) + native transactions_ts (256K buckets)."),
    ], font_size=14)
    add_notes(s6, "Bess's pillar covers Chapters 2, 3, and 4 completely plus three 'Un Plus' differentiators: $jsonSchema validation, native Time-Series collections, and $facet/$out materialization.")

    # ---------- SLIDE 7: BESS — EXPLAIN() SPEEDUP (NATIVE CHART) ----------
    s7 = prs.slides.add_slide(blank)
    set_slide_bg(s7)
    add_header(s7, "06 · MongoDB Optimization Proof", "Compound indexing achieves up to 772.8× speedup", 7)

    chart_data = CategoryChartData()
    chart_data.categories = ["Q1 · Account alert", "Q2 · Bank >$1k", "Q3 · Cross-border"]
    chart_data.add_series("Before (COLLSCAN ms)", (3091, 1262, 1110))
    chart_data.add_series("After (IXSCAN ms)", (4, 4, 3))

    chart_shape = s7.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.6), Inches(1.55), Inches(7.4), Inches(5.1), chart_data
    )
    chart = chart_shape.chart
    chart.has_legend = True
    chart.legend.position = XL_LEGEND_POSITION.TOP
    chart.legend.font.color.rgb = TEXT_MAIN
    chart.legend.font.size = Pt(12)
    chart.series[0].format.fill.solid()
    chart.series[0].format.fill.fore_color.rgb = RED
    chart.series[1].format.fill.solid()
    chart.series[1].format.fill.fore_color.rgb = GREEN
    chart.category_axis.tick_labels.font.color.rgb = TEXT_MAIN
    chart.category_axis.tick_labels.font.size = Pt(12)
    chart.value_axis.tick_labels.font.color.rgb = TEXT_MUTED
    chart.value_axis.tick_labels.font.size = Pt(11)

    add_card(s7, 8.3, 1.55, 4.4, 5.1, border_rgb=GREEN)
    tb = s7.shapes.add_textbox(Inches(8.55), Inches(1.8), Inches(3.9), Inches(4.6))
    tf = tb.text_frame
    tf.word_wrap = True
    items_s7 = [
        ("772.8×", "Q1: 3,091 ms → 4 ms\n1,000,000 → 13 docs examined"),
        ("315.5×", "Q2: 1,262 ms → 4 ms\n1,000,000 → 17 docs examined"),
        ("370.0×", "Q3: 1,110 ms → 3 ms\n1,000,000 → 50 docs examined"),
    ]
    for idx, (big, desc) in enumerate(items_s7):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_before = Pt(8 if idx else 0)
        r = p.add_run()
        r.text = big
        r.font.name = FONT_HEAD
        r.font.size = Pt(30)
        r.font.bold = True
        r.font.color.rgb = GREEN
        p2 = tf.add_paragraph()
        p2.space_after = Pt(14)
        r2 = p2.add_run()
        r2.text = desc
        r2.font.name = FONT_BODY
        r2.font.size = Pt(13)
        r2.font.color.rgb = TEXT_MAIN
    add_notes(s7, "This native PowerPoint chart shows Bess's live explain('executionStats') proof on 1,000,000 transactions. Adding targeted compound indexes eliminates full collection scans, dropping latency from >3 seconds down to 3–4 milliseconds.")

    # ---------- SLIDE 8: MOUADH — NEO4J GRAPH & GDS ----------
    s8 = prs.slides.add_slide(blank)
    set_slide_bg(s8)
    add_header(s8, "07 · Mouadh's Pillar", "Neo4j 6-step graph model, 10 Cypher rules & GDS", 8)

    add_card(s8, 0.6, 1.5, 6.0, 5.15, border_rgb=VIOLET)
    tb = s8.shapes.add_textbox(Inches(0.85), Inches(1.7), Inches(5.5), Inches(0.4))
    r = tb.text_frame.paragraphs[0].add_run()
    r.text = "Dual Graph Model & Cypher Detections"
    r.font.name = FONT_HEAD
    r.font.size = Pt(19)
    r.font.bold = True
    r.font.color.rgb = VIOLET
    add_bullets(s8, 0.85, 2.2, 5.5, 4.3, [
        ("Weighted Flow Graph", "658,394 [:TRANSFERRED_TO] edges power fast multi-hop Cypher & GDS."),
        ("Ch. 5 Reification", "18,259 :Transaction nodes + 370 :LaunderingCase nodes preserve step-by-step audit trails."),
        ("Cycles & Fan-Out", "Detected 3-hop cycles up to $45.74M and Fan-Out hub 100428660 (236 targets, $104.4M)."),
        ("SAML-D Corridors", "UK → Nigeria (11.27%), UK → Morocco (11.18%), UK → UAE (10.26%) laundering rates."),
    ], font_size=14)

    add_card(s8, 6.85, 1.5, 5.85, 5.15, border_rgb=BLUE)
    tb2 = s8.shapes.add_textbox(Inches(7.1), Inches(1.7), Inches(5.35), Inches(0.4))
    r2 = tb2.text_frame.paragraphs[0].add_run()
    r2.text = "Graph Data Science (640,703 Nodes)"
    r2.font.name = FONT_HEAD
    r2.font.size = Pt(19)
    r2.font.bold = True
    r2.font.color.rgb = BLUE
    add_bullets(s8, 7.1, 2.2, 5.35, 4.3, [
        ("PageRank (4.05s)", "Top mule hub 81121FAB0 (score 16.91, National Bank of Laramie)."),
        ("WCC (363 ms)", "Isolated 64,414 distinct weakly connected laundering components."),
        ("Louvain (12.66s)", "179,914 communities with 0.9624 modularity; cluster #209136 has 66 suspicious accounts (352 alerts)."),
        ("Write-Back + Bloom", "GDS scores indexed on :Account nodes + Bloom perspective ready for live demo."),
    ], font_size=14)
    add_notes(s8, "Mouadh's pillar demonstrates why Neo4j shines for AML: reifying suspicious transactions gives forensic traceability while weighted edges let GDS PageRank, WCC, and Louvain run across 640K accounts in ~17 seconds.")

    # ---------- SLIDE 9: BADR — POLYGLOT BENCHMARKS ----------
    s9 = prs.slides.add_slide(blank)
    set_slide_bg(s9)
    add_header(s9, "08 · Badr's Benchmark Suite", "Head-to-head MongoDB vs. Neo4j performance evidence", 9)

    trav_img = BASE_DIR / "benchmarks" / "results" / "benchmark_traversal.png"
    roll_img = BASE_DIR / "benchmarks" / "results" / "benchmark_rollup.png"
    if trav_img.exists():
        s9.shapes.add_picture(str(trav_img), Inches(0.6), Inches(1.55), width=Inches(5.95))
    if roll_img.exists():
        s9.shapes.add_picture(str(roll_img), Inches(6.75), Inches(1.55), width=Inches(5.95))

    add_card(s9, 0.6, 5.15, 12.1, 1.65, border_rgb=AMBER)
    tb = s9.shapes.add_textbox(Inches(0.85), Inches(5.3), Inches(11.6), Inches(1.4))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    r = p.add_run()
    r.text = "Key Engineering Takeaway: "
    r.font.name = FONT_BODY
    r.font.size = Pt(14)
    r.font.bold = True
    r.font.color.rgb = AMBER
    r2 = p.add_run()
    r2.text = (
        "Neo4j stays virtually flat (30.5 → 31.6 ms) from 2 to 4 hops while exploring up to 1,366 distinct accounts without limit guardrails "
        "(whereas MongoDB $graphLookup requires $limit caps). For analytical rollups, MongoDB $out materialization serves executive KPIs in <4 ms."
    )
    r2.font.name = FONT_BODY
    r2.font.size = Pt(13)
    r2.font.color.rgb = TEXT_MAIN
    add_notes(s9, "These are our actual live benchmark charts generated by benchmarks/run_benchmarks.py. Explain the subtle engineering nuance clearly: MongoDB $graphLookup had a $limit:5 guardrail (returning 226–733 docs), whereas Neo4j traversed the full unrestricted graph (907–1,366 distinct accounts) in flat ~31ms time.")

    # ---------- SLIDE 10: STREAMLIT 5-PAGE PRESENTATION UI ----------
    s10 = prs.slides.add_slide(blank)
    set_slide_bg(s10)
    add_header(s10, "09 · Unified BI Dashboard", "5-page Streamlit 1.57 interface (anti-ui-slop verified)", 10)

    pages = [
        ("1. Project overview", "Defense landing page with live KPI strip, 4 team pillar cards, and syllabus badges.", BLUE),
        ("2. Executive KPIs", "MongoDB sparkline metrics, $lookup FX toggle, hourly bursts, corridors & bank risk table.", GREEN),
        ("3. Fraud ring explorer", "Pattern pills filter, PyVis ground-truth case graph & clickable PageRank mule rows.", VIOLET),
        ("4. Account 360°", "Polyglot view combining MongoDB profile + ledger with Neo4j GDS & 1-hop ego graph.", AMBER),
        ("5. Benchmarks & proofs", "COLLSCAN vs. IXSCAN 772.8× proof + head-to-head MongoDB vs. Neo4j charts.", RED),
    ]
    for i, (ptitle, pdesc, col) in enumerate(pages):
        y = 1.5 + i * 1.05
        add_card(s10, 0.6, y, 12.1, 0.9, border_rgb=col)
        tb = s10.shapes.add_textbox(Inches(0.85), Inches(y + 0.16), Inches(11.6), Inches(0.6))
        p = tb.text_frame.paragraphs[0]
        r1 = p.add_run()
        r1.text = f"{ptitle}    "
        r1.font.name = FONT_HEAD
        r1.font.size = Pt(16)
        r1.font.bold = True
        r1.font.color.rgb = col
        r2 = p.add_run()
        r2.text = pdesc
        r2.font.name = FONT_BODY
        r2.font.size = Pt(14)
        r2.font.color.rgb = TEXT_MAIN
    add_notes(s10, "Our dashboard was upgraded using Streamlit 1.57 best practices and anti-ui-slop: dark financial theme, Material Symbols, zero deprecated APIs, indexed /graph/rings (<5s cold load), and verified across all 5 pages in a live browser audit with 0 console or Streamlit errors.")

    # ---------- SLIDE 11: VERIFICATION & PARITY ----------
    s11 = prs.slides.add_slide(blank)
    set_slide_bg(s11)
    add_header(s11, "10 · Quality & Verification", "Automated parity testing & live browser QA", 11)

    add_card(s11, 0.6, 1.55, 5.9, 5.05, border_rgb=GREEN)
    tb = s11.shapes.add_textbox(Inches(0.85), Inches(1.75), Inches(5.4), Inches(0.4))
    r = tb.text_frame.paragraphs[0].add_run()
    r.text = "pytest — 4 / 4 Automated Tests Passed"
    r.font.name = FONT_HEAD
    r.font.size = Pt(19)
    r.font.bold = True
    r.font.color.rgb = GREEN
    add_bullets(s11, 0.85, 2.25, 5.4, 4.1, [
        ("MongoDB Parity", "Exact count match for 1M txns, 1M TS, 640,703 accounts, 163 FX, 370 cases."),
        ("KPI Materialization", "bi_kpi_snapshots matches $181.95B USD volume to the penny."),
        ("Neo4j & GDS Parity", "Exact node/edge counts, sum(tx_count)=1M, and non-null GDS PageRank."),
        ("FastAPI Smoke Tests", "All 6 core endpoints return HTTP 200 with valid polyglot payloads."),
    ], font_size=14)

    add_card(s11, 6.8, 1.55, 5.9, 5.05, border_rgb=BLUE)
    tb2 = s11.shapes.add_textbox(Inches(7.05), Inches(1.75), Inches(5.4), Inches(0.4))
    r2 = tb2.text_frame.paragraphs[0].add_run()
    r2.text = "Issues Caught & Fixed During QA"
    r2.font.name = FONT_HEAD
    r2.font.size = Pt(19)
    r2.font.bold = True
    r2.font.color.rgb = BLUE
    add_bullets(s11, 7.05, 2.25, 5.4, 4.1, [
        ("Port Collision", "Remapped Docker MongoDB to 27018:27017 to avoid local Windows MongoDB."),
        ("Neo4j Mount", "Removed :ro on /var/lib/neo4j/import so Neo4j entrypoint chown succeeds."),
        ("Cold-Start Timeout", "Indexed 3-hop cycle query in /graph/rings ({is_suspicious: true}) → 4.6s."),
        ("UI Polish", "Moved Plotly titles to card headers, removed colorbars & PyVis utils.js warning."),
    ], font_size=14)
    add_notes(s11, "Inspectors and professors love seeing real engineering discipline: we didn't just write code—we ran automated cross-database parity tests and a live browser QA pass that caught and resolved 4 real issues.")

    # ---------- SLIDE 12: RUNBOOK & LIVE DEMO ----------
    s12 = prs.slides.add_slide(blank)
    set_slide_bg(s12)
    add_header(s12, "11 · Live Demo & Runbook", "One-command reproducibility & live defense URLs", 12)

    add_card(s12, 0.6, 1.6, 6.3, 4.85, border_rgb=BLUE)
    tb = s12.shapes.add_textbox(Inches(0.85), Inches(1.85), Inches(5.8), Inches(4.4))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    r = p.add_run()
    r.text = "Exact Commands to Run & Verify"
    r.font.name = FONT_HEAD
    r.font.size = Pt(19)
    r.font.bold = True
    r.font.color.rgb = BLUE
    cmds = [
        ("Full Setup:", ".\\setup.ps1"),
        ("Start FastAPI:", "python -m uvicorn api.main:app --port 8000"),
        ("Start Streamlit:", "python -m streamlit run dashboard/app.py"),
        ("Verify Parity:", "python -m pytest -v tests/"),
        ("Backup Demo:", ".\\scripts\\backup_restore.ps1"),
    ]
    for lbl, cmd in cmds:
        p1 = tf.add_paragraph()
        p1.space_before = Pt(10)
        r1 = p1.add_run()
        r1.text = lbl
        r1.font.name = FONT_BODY
        r1.font.size = Pt(13)
        r1.font.bold = True
        r1.font.color.rgb = TEXT_MUTED
        p2 = tf.add_paragraph()
        r2 = p2.add_run()
        r2.text = f"  {cmd}"
        r2.font.name = "Courier New"
        r2.font.size = Pt(13)
        r2.font.color.rgb = GREEN

    add_card(s12, 7.2, 1.6, 5.5, 4.85, border_rgb=GREEN)
    tb2 = s12.shapes.add_textbox(Inches(7.45), Inches(1.85), Inches(5.0), Inches(4.4))
    tf2 = tb2.text_frame
    tf2.word_wrap = True
    p = tf2.paragraphs[0]
    r = p.add_run()
    r.text = "Live Defense Endpoints"
    r.font.name = FONT_HEAD
    r.font.size = Pt(19)
    r.font.bold = True
    r.font.color.rgb = GREEN
    urls = [
        ("Streamlit BI App", "http://localhost:8501"),
        ("FastAPI Swagger", "http://127.0.0.1:8000/docs"),
        ("Neo4j Browser", "http://localhost:7474"),
        ("Mongo Express", "http://localhost:8081"),
    ]
    for name, url in urls:
        p1 = tf2.add_paragraph()
        p1.space_before = Pt(14)
        r1 = p1.add_run()
        r1.text = name
        r1.font.name = FONT_BODY
        r1.font.size = Pt(14)
        r1.font.bold = True
        r1.font.color.rgb = TEXT_MAIN
        p2 = tf2.add_paragraph()
        r2 = p2.add_run()
        r2.text = url
        r2.font.name = "Courier New"
        r2.font.size = Pt(13)
        r2.font.color.rgb = BLUE
    add_notes(s12, "Transition directly into the live Streamlit demo at http://localhost:8501: show Page 1 Project Overview, Page 2 Executive KPIs, Page 3 Fraud Ring Explorer (click a mule row), Page 4 Account 360°, and Page 5 Benchmarks & Proofs. Thank you — ready for questions!")

    prs.save(str(out_path))
    print(f"Saved {out_path} ({len(prs.slides)} slides)")


def build_pdf(out_path: Path) -> None:
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
        title="AML Polyglot BI Platform — Project Handbook",
        author="Hassine, Bess, Mouadh & Badr",
    )
    styles = getSampleStyleSheet()
    navy = colors.HexColor("#0F172A")
    slate = colors.HexColor("#334155")
    accent = colors.HexColor("#2563EB")
    light_bg = colors.HexColor("#F1F5F9")

    h1 = ParagraphStyle("H1", parent=styles["Heading1"], fontName="Helvetica-Bold", fontSize=20, textColor=navy, spaceAfter=8)
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=14, textColor=accent, spaceBefore=14, spaceAfter=6)
    body = ParagraphStyle("Body", parent=styles["BodyText"], fontName="Helvetica", fontSize=10, leading=14.5, textColor=colors.HexColor("#1E293B"), spaceAfter=6)
    code_st = ParagraphStyle("Code", parent=styles["Code"], fontName="Courier", fontSize=8.8, leading=12, backColor=light_bg, borderPadding=6, spaceAfter=6)

    story = []
    # Title banner table
    banner = Table(
        [[Paragraph("<font color='white' size='18'><b>AML Polyglot BI Intelligence Platform</b></font><br/><font color='#93C5FD' size='10'>Project Handbook  ·  MongoDB 7 + Neo4j 5 GDS + FastAPI + Streamlit 1.57</font>", body)]],
        colWidths=[17.4 * cm],
    )
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), navy),
        ("TOPPADDING", (0, 0), (-1, -1), 16),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 16),
        ("LEFTPADDING", (0, 0), (-1, -1), 14),
        ("RIGHTPADDING", (0, 0), (-1, -1), 14),
    ]))
    story.append(banner)
    story.append(Spacer(1, 12))

    # 1. Executive Summary
    story.append(Paragraph("1. Executive Summary", h2))
    story.append(Paragraph(
        "This platform is an end-to-end <b>Anti-Money Laundering (AML) Business Intelligence & Graph Intelligence</b> system combining "
        "<b>MongoDB 7</b> and <b>Neo4j 5 (with APOC & Graph Data Science)</b> behind a unified <b>FastAPI</b> bridge and a 5-page <b>Streamlit 1.57</b> dashboard. "
        "It solves a core financial-crime engineering challenge: no single database excels at both high-volume multi-currency KPI rollups "
        "(<b>1,000,000 transactions</b> worth <b>$181.95B</b> across 163 currencies) and deep multi-hop fraud-ring detection "
        "(3-to-5 hop cycles, fan-out hubs, scatter-gather chains, and Louvain collusion clusters across <b>640,703 accounts</b>). "
        "Every layer is containerized in Docker Compose and verified with automated cross-database parity tests (4/4 pytest passing).",
        body,
    ))

    # Key Verified Metrics Table
    kpi_tbl = Table(
        [
            ["Metric", "Verified Value", "Engine / Source"],
            ["Unified Transactions", "1,000,000 (100% of 15,050 alerts)", "ETL = MongoDB = Neo4j"],
            ["FX-Normalized USD Volume", "$181,954,723,471.81 (163 currencies)", "MongoDB bi_kpi_snapshots"],
            ["MongoDB Index Speedup", "772.8x (3,091 ms -> 4 ms IXSCAN)", "mongo/indexes_explain.js"],
            ["Neo4j Graph & GDS", "640,703 accounts · 658,394 edges · Louvain 0.9624", "neo4j/gds_algorithms.cypher"],
            ["Backup & Restore", "1,897,473 documents restored (0 failures)", "scripts/backup_restore.ps1"],
        ],
        colWidths=[4.8 * cm, 7.6 * cm, 5.0 * cm],
    )
    kpi_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), navy),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, light_bg]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(kpi_tbl)
    story.append(Spacer(1, 10))

    # 2. Architecture & Pillars
    story.append(Paragraph("2. Polyglot Architecture & 4 Team Pillars", h2))
    pillars_tbl = Table(
        [
            ["Member", "Owned Pillar", "Core Deliverables & Verified Results"],
            ["Hassine", "ETL & DevOps", "docker-compose.yml (MongoDB on 27018, Neo4j 5 + APOC/GDS), clean_datasets.py (131.9s), load_mongo.py, load_neo4j.py, backup_restore.ps1, setup.ps1"],
            ["Bess", "MongoDB BI", "schemas.js ($jsonSchema + negative test), crud_demo.js, aggregations.js (9 pipelines + $facet/$out + Time-Series), indexes_explain.js (772.8x speedup)"],
            ["Mouadh", "Neo4j & GDS", "6-step model + reified :Transaction subgraph, 10 Cypher AML rules (cycles up to $45.7M, UK->Nigeria 11.27%), GDS PageRank/WCC/Louvain, Bloom perspective"],
            ["Badr", "API, Benchmarks & UI", "api/main.py (PyMongo + Bolt), run_benchmarks.py, 5-page Streamlit 1.57 dark dashboard (0 errors verified), pytest 4/4 parity suite, report & slides"],
        ],
        colWidths=[2.3 * cm, 3.2 * cm, 11.9 * cm],
    )
    pillars_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), accent),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, light_bg]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(pillars_tbl)

    # 3. Key Design Choices
    story.append(Paragraph("3. Key Engineering & UI Design Choices", h2))
    choices = [
        "<b>Embedding vs. Referencing (MongoDB Ch. 2):</b> accounts embeds 1..1 bank/entity metadata and laundering_cases embeds 2-30 pattern steps, while transactions is referenced to avoid MongoDB's 16 MB BSON document limit. Recommended sharding key: {from_bank_id: 1, timestamp: 1}.",
        "<b>Dual Graph Representation (Neo4j Ch. 5):</b> 658,394 weighted [:TRANSFERRED_TO] edges power fast multi-hop Cypher & GDS, while 18,259 reified :Transaction nodes preserve step-by-step audit trails for all laundering alerts and 370 ground-truth cases.",
        "<b>Real-World Debugging & QA:</b> Caught & resolved LI-Small vs. HI-Small dataset mismatch (restored 99.9998% join fidelity), remapped Docker MongoDB to port 27018 to avoid Windows host conflict, removed :ro on Neo4j import mount, and indexed /graph/rings ({is_suspicious: true}) to drop cold latency from >20s to 4.6s.",
        "<b>Streamlit 1.57 + Anti-UI-Slop:</b> Dark financial slate theme (.streamlit/config.toml), st.navigation across 5 pages, Material Symbols, sparkline KPIs, structured Account 360° cards (no raw JSON dumps), and clean Plotly card headers verified in a live browser audit.",
    ]
    for c in choices:
        story.append(Paragraph(f"• {c}", body))

    story.append(PageBreak())

    # 4. Benchmark Visuals
    story.append(Paragraph("4. Live Benchmark Evidence (MongoDB vs. Neo4j)", h2))
    story.append(Paragraph(
        "Neo4j stays virtually flat (30.5 -> 31.6 ms) from 2 to 4 hops while exploring up to 1,366 distinct accounts without limit guardrails, "
        "whereas MongoDB $graphLookup requires $limit caps. For high-volume BI rollups, MongoDB $out materialization serves executive KPIs in under 4 ms.",
        body,
    ))
    trav_img = BASE_DIR / "benchmarks" / "results" / "benchmark_traversal.png"
    roll_img = BASE_DIR / "benchmarks" / "results" / "benchmark_rollup.png"
    if trav_img.exists():
        story.append(RLImage(str(trav_img), width=15.0 * cm, height=8.5 * cm))
        story.append(Spacer(1, 8))
    if roll_img.exists():
        story.append(RLImage(str(roll_img), width=15.0 * cm, height=8.5 * cm))
        story.append(Spacer(1, 10))

    # 5. Run & Verify Guide
    story.append(Paragraph("5. Run & Verify Guide", h2))
    story.append(Paragraph(
        "# Full reproducible setup (Docker -> ETL -> MongoDB -> Neo4j -> GDS -> Benchmarks -> Pytest)<br/>"
        ".\\setup.ps1<br/><br/>"
        "# Launch FastAPI (Terminal 1) & Streamlit Dashboard (Terminal 2)<br/>"
        "python -m uvicorn api.main:app --host 127.0.0.1 --port 8000<br/>"
        "python -m streamlit run dashboard/app.py --server.port 8501<br/><br/>"
        "# Automated parity tests & MongoDB backup/restore demo<br/>"
        "python -m pytest -v tests/<br/>"
        ".\\scripts\\backup_restore.ps1",
        code_st,
    ))
    story.append(Paragraph(
        "<b>Live URLs:</b> Streamlit <b>http://localhost:8501</b> · FastAPI Docs <b>http://127.0.0.1:8000/docs</b> · "
        "Neo4j Browser <b>http://localhost:7474</b> · Mongo Express <b>http://localhost:8081</b>.",
        body,
    ))

    def add_page_num(canvas_obj, doc_obj):
        canvas_obj.saveState()
        canvas_obj.setFont("Helvetica", 8.5)
        canvas_obj.setFillColor(slate)
        canvas_obj.drawRightString(A4[0] - 1.8 * cm, 1.1 * cm, f"AML Polyglot BI Handbook  ·  Page {doc_obj.page}")
        canvas_obj.restoreState()

    doc.build(story, onFirstPage=add_page_num, onLaterPages=add_page_num)
    print(f"Saved {out_path}")


if __name__ == "__main__":
    build_pptx(BASE_DIR / "PROJECT_PRESENTATION.pptx")
    build_pdf(BASE_DIR / "PROJECT_HANDBOOK.pdf")
