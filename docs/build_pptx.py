"""
Build the EY Techathon 7.0 (PS 3) Round 1 Idea Deck: KhaadyaSetu
Output: c:/Users/maaka/Documents/antigravity/busy-hopper/KhaadyaSetu_PS3_Idea_Deck.pptx
"""
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.chart.data import CategoryChartData

# ── Brand Palette (EY-inspired Modern Executive) ────────────────────────────
NAVY      = RGBColor(0x16, 0x16, 0x22)   # Deep dark slate
NAVY_SOFT = RGBColor(0x26, 0x26, 0x38)   # Secondary dark card
GOLD      = RGBColor(0xFF, 0xE6, 0x00)   # EY signature yellow accent
AMBER     = RGBColor(0xC9, 0x8A, 0x00)   # Readable amber on light bg
BG_LIGHT  = RGBColor(0xF7, 0xF8, 0xFA)   # Clean off-white canvas
WHITE     = RGBColor(0xFF, 0xFF, 0xFF)
TEXT_DARK = RGBColor(0x1E, 0x29, 0x3B)
TEXT_MUTED= RGBColor(0x64, 0x74, 0x8B)
BORDER    = RGBColor(0xE2, 0xE8, 0xF0)
TEAL      = RGBColor(0x0D, 0x94, 0x88)   # Verified / deterministic
TEAL_BG   = RGBColor(0xE6, 0xF7, 0xF5)
CORAL     = RGBColor(0xE1, 0x1D, 0x48)   # Risk / escalation
CORAL_BG  = RGBColor(0xFF, 0xF1, 0xF2)
INDIGO    = RGBColor(0x43, 0x38, 0xCA)   # AI / Voice layer
INDIGO_BG = RGBColor(0xEE, 0xF2, 0xFF)
GOLD_BG   = RGBColor(0xFF, 0xFB, 0xE6)

FONT = "Segoe UI"

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)

prs = Presentation()
prs.slide_width = SLIDE_W
prs.slide_height = SLIDE_H
BLANK = prs.slide_layouts[6]


# ── Helpers ──────────────────────────────────────────────────────────────────
def set_bg(slide, color):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_rect(slide, x, y, w, h, fill_color=None, line_color=None, line_pt=1.0, radius=False):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    s = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    if radius and len(s.adjustments) > 0:
        s.adjustments[0] = 0.06
    if fill_color is not None:
        s.fill.solid()
        s.fill.fore_color.rgb = fill_color
    else:
        s.fill.background()
    if line_color is not None:
        s.line.color.rgb = line_color
        s.line.width = Pt(line_pt)
    else:
        s.line.fill.background()
    s.shadow.inherit = False
    return s


def add_text(slide, x, y, w, h, text, size=14, bold=False, italic=False,
             color=TEXT_DARK, align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP,
             line_spacing=1.15):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.03)
    tf.margin_right = Inches(0.03)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = line_spacing
    r = p.add_run()
    r.text = text
    r.font.name = FONT
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.italic = italic
    r.font.color.rgb = color
    return tb


def add_rich_bullets(slide, x, y, w, h, items, size=12, color=TEXT_DARK, space_after=6, bullet="▪ "):
    """items: list of (bold_prefix, rest_text) or plain str."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    for idx, item in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = 1.18
        if bullet:
            rb = p.add_run()
            rb.text = bullet
            rb.font.name = FONT
            rb.font.size = Pt(size)
            rb.font.bold = True
            rb.font.color.rgb = AMBER
        if isinstance(item, tuple):
            r1 = p.add_run()
            r1.text = item[0]
            r1.font.name = FONT
            r1.font.size = Pt(size)
            r1.font.bold = True
            r1.font.color.rgb = color
            r2 = p.add_run()
            r2.text = item[1]
            r2.font.name = FONT
            r2.font.size = Pt(size)
            r2.font.color.rgb = color
        else:
            r = p.add_run()
            r.text = item
            r.font.name = FONT
            r.font.size = Pt(size)
            r.font.color.rgb = color
    return tb


def add_header(slide, kicker, title, slide_num, total=12, dark=False):
    set_bg(slide, NAVY if dark else BG_LIGHT)
    # Top accent bar
    add_rect(slide, 0, 0, 13.333, 0.08, fill_color=GOLD)
    # Kicker pill
    add_text(slide, 0.6, 0.30, 6.0, 0.28, kicker.upper(),
             size=10, bold=True, color=GOLD if dark else AMBER)
    # Title
    add_text(slide, 0.6, 0.56, 11.5, 0.55, title,
             size=24, bold=True, color=WHITE if dark else NAVY)
    # Subtle divider line
    add_rect(slide, 0.6, 1.16, 12.13, 0.02, fill_color=NAVY_SOFT if dark else BORDER)
    # Footer
    fc = RGBColor(0x94, 0xA3, 0xB8) if dark else TEXT_MUTED
    add_text(slide, 0.6, 7.05, 8.5, 0.3,
             "EY Techathon 7.0  |  Problem Statement 3: AI for Every Business  |  KhaadyaSetu (FSSAI Voice Navigator)",
             size=9, color=fc)
    add_text(slide, 11.4, 7.05, 1.33, 0.3, f"{slide_num} / {total}",
             size=9, bold=True, color=fc, align=PP_ALIGN.RIGHT)


def add_card(slide, x, y, w, h, fill=WHITE, border=BORDER, top_stripe=None):
    c = add_rect(slide, x, y, w, h, fill_color=fill, line_color=border, line_pt=1.0, radius=True)
    if top_stripe is not None:
        add_rect(slide, x, y, w, 0.07, fill_color=top_stripe)
    return c


def add_badge(slide, x, y, w, h, text, bg_color, text_color, size=9):
    s = add_rect(slide, x, y, w, h, fill_color=bg_color, radius=True)
    add_text(slide, x, y, w, h, text, size=size, bold=True,
             color=text_color, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    return s


def style_table_cell(cell, text, size=10, bold=False, italic=False, color=TEXT_DARK,
                     bg_color=None, align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.MIDDLE):
    if bg_color is not None:
        cell.fill.solid()
        cell.fill.fore_color.rgb = bg_color
    cell.vertical_anchor = valign
    cell.margin_left = Inches(0.10)
    cell.margin_right = Inches(0.10)
    cell.margin_top = Inches(0.06)
    cell.margin_bottom = Inches(0.06)
    tf = cell.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = 1.12
    r = p.add_run()
    r.text = text
    r.font.name = FONT
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.italic = italic
    r.font.color.rgb = color


# ═════════════════════════════════════════════════════════════════════════════
# SLIDE 1: TITLE SLIDE
# ═════════════════════════════════════════════════════════════════════════════
s1 = prs.slides.add_slide(BLANK)
set_bg(s1, NAVY)
add_rect(s1, 0, 0, 13.333, 0.12, fill_color=GOLD)

# Geometric accent block on right
add_rect(s1, 8.95, 0.12, 4.383, 7.38, fill_color=NAVY_SOFT)
add_rect(s1, 8.95, 0.12, 0.06, 7.38, fill_color=GOLD)

# Left main title block
add_badge(s1, 0.75, 1.35, 3.65, 0.40, "EY TECHATHON 7.0  ·  ROUND 1 PROPOSAL", GOLD, NAVY, size=10)
add_text(s1, 0.75, 2.05, 7.7, 1.15, "KhaadyaSetu", size=52, bold=True, color=WHITE)
add_text(s1, 0.75, 3.05, 7.7, 0.55, "खाद्यसेतु  ·  Bridge to Food Compliance",
         size=20, italic=True, color=GOLD)
add_text(s1, 0.75, 3.75, 7.6, 1.15,
         "A voice-first Hinglish Government Interface Navigator that guides Indian MSMEs through FSSAI (FoSCoS) registration & licensing — deterministically, transparently, and at 1/200th the cost of a middleman.",
         size=15, color=RGBColor(0xCB, 0xD5, 0xE1), line_spacing=1.35)

# Track meta tags
add_rect(s1, 0.75, 5.25, 7.4, 0.02, fill_color=RGBColor(0x3F, 0x3F, 0x52))
add_text(s1, 0.75, 5.45, 2.5, 0.65, "CHALLENGE III (PS 3)\nAI for Every Business", size=12, bold=True, color=WHITE, line_spacing=1.3)
add_text(s1, 3.35, 5.45, 2.5, 0.65, "REGULATORY JOURNEY\nFSSAI / FoSCoS Compliance", size=12, bold=True, color=WHITE, line_spacing=1.3)
add_text(s1, 5.95, 5.45, 2.5, 0.65, "VOICE LANGUAGE\nHinglish (Hindi + English)", size=12, bold=True, color=WHITE, line_spacing=1.3)

# Right panel: 4 Headline Snapshot Stats
add_text(s1, 9.45, 1.30, 3.4, 0.35, "WHY THIS MATTERS (2026)", size=10, bold=True, color=GOLD)
stats = [
    ("74.33 L", "Active FSSAI registrations & licenses in India (83% are Basic)"),
    ("10+ Cr", "Formalized MSMEs via Udyam & UAP (99.4% micro-enterprises)"),
    ("₹1K–₹3K", "Consultant fee charged for a ₹100/yr Basic FSSAI filing"),
    ("~₹4–₹6", "Target KhaadyaSetu AI operating cost per full MSME journey"),
]
sy = 1.85
for big, desc in stats:
    add_rect(s1, 9.45, sy, 3.35, 1.12, fill_color=NAVY, line_color=RGBColor(0x3A, 0x3A, 0x52), radius=True)
    add_text(s1, 9.65, sy + 0.12, 2.95, 0.45, big, size=24, bold=True, color=GOLD)
    add_text(s1, 9.65, sy + 0.58, 2.95, 0.48, desc, size=10, color=RGBColor(0xCB, 0xD5, 0xE1), line_spacing=1.18)
    sy += 1.28

add_text(s1, 0.75, 6.85, 7.6, 0.35,
         "Round 1 Idea Submission  ·  Proposal anchored on official March/April 2026 FSSAI & MoMSME data",
         size=9.5, color=RGBColor(0x94, 0xA3, 0xB8))


# ═════════════════════════════════════════════════════════════════════════════
# SLIDE 2: THE PROBLEM & MARKET REALITY
# ═════════════════════════════════════════════════════════════════════════════
s2 = prs.slides.add_slide(BLANK)
add_header(s2, "01 · Problem & Market Research", "83% of India's Food Businesses Are Micro-Units Paying a 'Compliance Tax'", 2)

# Top KPI row (4 cards)
kpis = [
    ("74.33 Lakh", "Active FSSAI Licenses\n(Mid-2026, FoSCoS)", TEAL),
    ("61.79 Lakh", "Basic Registrations\n(83% of all FBOs)", GOLD),
    ("37.8%", "Women-Led MSMEs\n(Udyam / PMFME wave)", INDIGO),
    ("30 Days", "FoSCoS Auto-Rejection\nwindow after Reversion", CORAL),
]
kx = 0.6
for val, lbl, stripe in kpis:
    add_card(s2, kx, 1.40, 2.86, 1.20, top_stripe=stripe)
    add_text(s2, kx + 0.18, 1.58, 2.50, 0.50, val, size=24, bold=True, color=NAVY)
    add_text(s2, kx + 0.18, 2.08, 2.50, 0.45, lbl, size=10.5, color=TEXT_MUTED, line_spacing=1.15)
    kx += 3.09

# Left: Chart — Cost Asymmetry (Govt Fee vs Consultant Fee vs KhaadyaSetu)
add_card(s2, 0.6, 2.85, 6.25, 3.95)
add_text(s2, 0.85, 3.02, 5.8, 0.35, "THE MIDDLEMAN MARKUP: OFFICIAL FEE VS. CONSULTANT CHARGE (₹)", size=10, bold=True, color=NAVY)
chart_data = CategoryChartData()
chart_data.categories = ["Basic Registration\n(Form A)", "State License\n(Form B - Mid)", "Central License\n(Form B)"]
chart_data.add_series("Official Govt Fee (1 yr)", (100, 3000, 7500))
chart_data.add_series("Typical Consultant Fee", (2000, 5500, 15000))
chart_frame = s2.shapes.add_chart(
    XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.82), Inches(3.42), Inches(5.8), Inches(3.05), chart_data
)
chart = chart_frame.chart
chart.has_legend = True
chart.legend.position = XL_LEGEND_POSITION.BOTTOM
chart.legend.include_in_layout = False
chart.legend.font.name = FONT
chart.legend.font.size = Pt(10)
plot = chart.plots[0]
plot.gap_width = 85
plot.series[0].format.fill.solid()
plot.series[0].format.fill.fore_color.rgb = TEAL
plot.series[1].format.fill.solid()
plot.series[1].format.fill.fore_color.rgb = CORAL
chart.value_axis.tick_labels.font.size = Pt(9)
chart.category_axis.tick_labels.font.size = Pt(9.5)
add_text(s2, 0.85, 6.48, 5.8, 0.25,
         "Source: FSSAI FoSCoS fee schedule & India compliance consultant midpoints (2025–2026).",
         size=8.5, italic=True, color=TEXT_MUTED)

# Right: 4 Root Causes of MSME Friction
add_card(s2, 7.10, 2.85, 5.63, 3.95, top_stripe=NAVY)
add_text(s2, 7.35, 3.05, 5.15, 0.35, "WHY MICRO-FBOs STRUGGLE ON FoSCoS", size=10, bold=True, color=NAVY)
add_rich_bullets(s2, 7.35, 3.50, 5.10, 3.15, [
    ("Institutional English Barrier: ", "Forms, KoB (Kind of Business) taxonomy, and food category codes are dense English legal jargon — alienating tier-2/3 founders."),
    ("10x–30x Consultant Markup: ", "Micro-vendors pay ₹1,000–₹3,000 for a ₹100 Basic Registration purely for navigation help and document formatting."),
    ("High Reversion & Auto-Reject Risk: ", "Tiny mismatches across PAN, Aadhaar, electricity bills & Udyam trigger 'Reverted for Clarification' — forfeited after 30 days."),
    ("Outdated Guidance Trap: ", "Even paid consultants and generic chatbots still quote pre-2026 thresholds (₹12L / ₹20Cr) instead of the new ₹1.5Cr / ₹50Cr limits."),
], size=11.5, space_after=12)


# ═════════════════════════════════════════════════════════════════════════════
# SLIDE 3: REGULATORY SHIFT — WHY NOW? (APRIL 2026 REFORM)
# ═════════════════════════════════════════════════════════════════════════════
s3 = prs.slides.add_slide(BLANK)
add_header(s3, "02 · Regulatory Timing & Originality", "Why Now? The April 2026 FSSAI Reform Changed Every Rule Overnight", 3)

add_text(s3, 0.6, 1.32, 12.1, 0.45,
         "In March 2026 (effective April 1, 2026), MoHFW & FSSAI overhauled licensing thresholds per NITI Aayog's committee recommendations — creating a massive information gap for 74+ lakh existing and new food businesses.",
         size=12.5, color=TEXT_DARK)

# Comparison table
rows, cols = 6, 4
tbl_shape = s3.shapes.add_table(rows, cols, Inches(0.6), Inches(1.92), Inches(12.13), Inches(3.25))
tbl = tbl_shape.table
col_widths = [2.45, 2.55, 3.15, 3.98]
for i, w in enumerate(col_widths):
    tbl.columns[i].width = Inches(w)

headers = ["FSSAI Dimension", "Pre-2026 Rule (Outdated)", "New Rule (Eff. April 1, 2026)", "Why Generic LLMs & Blogs Fail"]
for c, h in enumerate(headers):
    style_table_cell(tbl.cell(0, c), h, size=11, bold=True, color=WHITE, bg_color=NAVY)

data_rows = [
    ("Basic Registration\n(Form A · ₹100/yr)", "Turnover up to ₹12 Lakh", "Turnover up to ₹1.5 Crore\n(12.5× threshold expansion!)", "LLMs trained pre-2026 wrongly push ₹15L–₹1.5Cr firms into expensive State Licenses."),
    ("State License\n(Form B · ₹2K–₹5K/yr)", "₹12 Lakh to ₹20 Crore", "Above ₹1.5 Crore to ₹50 Crore", "Incorrectly flags blueprint, water-test & FSMP burdens on newly exempt micro-FBOs."),
    ("Central License\n(Form B · ₹7.5K/yr)", "Above ₹20 Crore\n(+ special categories)", "Above ₹50 Crore\n(+ mandatory importers, e-comm, multi-state)", "Misses turnover-independent triggers like Swiggy/Zomato/Amazon onboarding."),
    ("License Validity", "1–5 year periodic renewal\n(risk of lapse penalty)", "Perpetual validity\n(annual compliance fees still apply)", "Gives outdated renewal checklists instead of annual return/fee obligations."),
    ("Tatkal Pathway", "Standard queue only", "Instant issuance for eligible\nlow-risk categories (2024+)", "Fails to surface faster Tatkal eligibility for petty retailers/transporters."),
]
for r_idx, row in enumerate(data_rows, start=1):
    bg = WHITE if r_idx % 2 == 1 else RGBColor(0xF1, 0xF5, 0xF9)
    style_table_cell(tbl.cell(r_idx, 0), row[0], size=10.5, bold=True, color=NAVY, bg_color=bg)
    style_table_cell(tbl.cell(r_idx, 1), row[1], size=10, color=TEXT_MUTED, bg_color=bg)
    style_table_cell(tbl.cell(r_idx, 2), row[2], size=10, bold=True, color=TEAL, bg_color=TEAL_BG if r_idx <= 3 else bg)
    style_table_cell(tbl.cell(r_idx, 3), row[3], size=9.8, color=CORAL, bg_color=bg)

# Bottom callout strip
add_card(s3, 0.6, 5.42, 12.13, 1.32, fill=NAVY, border=NAVY)
add_rect(s3, 0.6, 5.42, 0.10, 1.32, fill_color=GOLD)
add_text(s3, 0.92, 5.60, 11.5, 0.30, "STRATEGIC ADVANTAGE FOR KHAADYASETU", size=10, bold=True, color=GOLD)
add_text(s3, 0.92, 5.92, 11.5, 0.65,
         "Because KhaadyaSetu stores regulatory thresholds inside a versioned, deterministic policy file (fssai_rules_2026_04.yaml) with effective dates and PIB/FSSAI clause citations, policy updates take 5 minutes — NOT model retraining. Every answer shows which rule version and official gazette notification backs it.",
         size=12, color=WHITE, line_spacing=1.28)


# ═════════════════════════════════════════════════════════════════════════════
# SLIDE 4: USER PERSONA & HINGLISH VOICE JOURNEY
# ═════════════════════════════════════════════════════════════════════════════
s4 = prs.slides.add_slide(BLANK)
add_header(s4, "03 · Target User & Journey", "End-to-End Voice-First Flow: Unstructured Hinglish to Decision Pack", 4)

# Persona banner
add_card(s4, 0.6, 1.35, 12.13, 1.15, fill=GOLD_BG, border=RGBColor(0xF5, 0xD7, 0x6E))
add_badge(s4, 0.85, 1.52, 1.55, 0.32, "SAMPLE MSME", NAVY, GOLD, size=9)
add_text(s4, 0.85, 1.88, 11.6, 0.50,
         "Sunita Sharma — \"Maa Ki Rasoi Pickles & Spices\", Jaipur (Udyam Micro-Enterprise)  ·  Plans to sell homemade achaar locally (~₹40L projected annual turnover) and soon list on Amazon/Flipkart. Speaks natural Hinglish; no CA on retainer.",
         size=11.5, bold=False, color=NAVY, line_spacing=1.22)

# 5-Step horizontal journey flow
steps = [
    ("1", "SPEAK NEED\n(Hinglish)", "User speaks casually:\n\"Didi, mera achaar ka kaam hai, saal ka 40 lakh tak jayega. License kaunsa lagega?\"", "Sarvam Saaras STT\nHandles code-mix & noise", INDIGO),
    ("2", "CLARIFY\nMISSING FACTS", "Asks only required facts:\n• KoB (Manufacture vs Retail)?\n• Any e-comm/interstate sale?\n• Water used as ingredient?", "Minimum-data intake\n(No Aadhaar dumps)", NAVY),
    ("3", "EVALUATE\nPATHWAY", "Deterministic Engine runs 2026 rules:\n₹40L Mfg → Basic Reg (Form A) — OR flips to Central if selling via e-commerce.", "Zero LLM guessing\nExact clause cited", TEAL),
    ("4", "CHECK DOCS\n& CONFLICTS", "OCR scans ID, electricity bill & Udyam. Flags mismatch:\n\"'Sunita Devi' vs 'Sunita Sharma' — FoSCoS reversion risk!\"", "Anti-Reversion Shield\n30-day trap avoided", CORAL),
    ("5", "DECISION PACK\n& ESCALATION", "Generates:\n• Verified checklist\n• Mock Form A / B JSON+PDF\n• Escalation memo if unclear", "No real submission\nClear human handoff", AMBER),
]
sx = 0.6
for i, (num, title, body, foot, col) in enumerate(steps):
    add_card(s4, sx, 2.80, 2.26, 3.85, top_stripe=col)
    badge_bg = col
    badge_txt = WHITE
    circle = s4.shapes.add_shape(MSO_SHAPE.OVAL, Inches(sx + 0.16), Inches(3.00), Inches(0.42), Inches(0.42))
    circle.fill.solid()
    circle.fill.fore_color.rgb = badge_bg
    circle.line.fill.background()
    add_text(s4, sx + 0.16, 3.00, 0.42, 0.42, num, size=14, bold=True, color=badge_txt, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    add_text(s4, sx + 0.66, 2.97, 1.48, 0.50, title, size=10.5, bold=True, color=NAVY, line_spacing=1.1)
    add_text(s4, sx + 0.16, 3.62, 1.94, 2.05, body, size=10.2, color=TEXT_DARK, line_spacing=1.28)
    add_rect(s4, sx + 0.16, 5.78, 1.94, 0.02, fill_color=BORDER)
    add_text(s4, sx + 0.16, 5.88, 1.94, 0.60, foot, size=9.2, bold=True, color=col, line_spacing=1.2)
    if i < 4:
        arr = s4.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(sx + 2.29), Inches(4.55), Inches(0.16), Inches(0.24))
        arr.fill.solid()
        arr.fill.fore_color.rgb = GOLD
        arr.line.fill.background()
    sx += 2.465


# ═════════════════════════════════════════════════════════════════════════════
# SLIDE 5: PROPOSED SOLUTION & PS3 GUARDRAILS
# ═════════════════════════════════════════════════════════════════════════════
s5 = prs.slides.add_slide(BLANK)
add_header(s5, "04 · Proposed Solution", "KhaadyaSetu: Neuro-Symbolic Navigator Within Strict PS 3 Guardrails", 5)

# Left: What KhaadyaSetu IS
add_card(s5, 0.6, 1.42, 5.9, 5.30, top_stripe=TEAL)
add_badge(s5, 0.85, 1.65, 2.7, 0.34, "WHAT KHAADYASETU IS", TEAL_BG, TEAL, size=9.5)
add_text(s5, 0.85, 2.12, 5.4, 0.40, "Built to satisfy every PS 3 requirement", size=16, bold=True, color=NAVY)
add_rich_bullets(s5, 0.85, 2.65, 5.35, 3.8, [
    ("One Narrow Journey: ", "Deep, end-to-end mastery of FSSAI Registration & Licensing (FoSCoS Form A / Form B / Tatkal) — zero generic sprawl."),
    ("Voice-First & Code-Mix Native: ", "Built for spoken Hinglish with background kitchen/shop noise handling, short follow-up prompts & spoken read-backs."),
    ("Deterministic Core: ", "Strict separation between LLM conversation and YAML/JSON eligibility rules. Reproducible, auditable, zero hallucinated thresholds."),
    ("Document-Aware: ", "Extracts key fields from uploaded ID/utility/Udyam/layout docs and flags cross-document spelling & address mismatches before filing."),
    ("Decision-Ready Output: ", "Produces a structured Regulatory-Readiness Decision Pack (JSON + PDF) plus a draft mock submission or official escalation memo."),
    ("Explainability Built In: ", "Separates Applicable, Conditional, Inapplicable, and Unresolved items — each linked to official FSSAI source clauses."),
], size=11.5, space_after=11)

# Right: What KhaadyaSetu is NOT
add_card(s5, 6.83, 1.42, 5.9, 5.30, top_stripe=CORAL)
add_badge(s5, 7.08, 1.65, 3.1, 0.34, "STRICT NON-GOALS (EXCLUSIONS)", CORAL_BG, CORAL, size=9.5)
add_text(s5, 7.08, 2.12, 5.4, 0.40, "Explicitly avoids PS 3 disqualifiers", size=16, bold=True, color=NAVY)
add_rich_bullets(s5, 7.08, 2.65, 5.35, 3.8, [
    ("NO Live Government Submission: ", "Never connects to live FoSCoS APIs or submits forms/payments on behalf of the MSME."),
    ("NO Implied Approval or Certification: ", "Never states \"You are approved\" or \"You are fully compliant\" — always uses readiness/advisory framing."),
    ("NO General MSME Chatbot: ", "Refuses out-of-scope requests (GST filing, income tax, loans, sales/marketing) with a clean redirect notice."),
    ("NO Link-Wrapper FAQ Bot: ", "Never dumps URLs to foscos.fssai.gov.in; resolves the exact applicable pathway and personalized checklist."),
    ("NO Unverified Guessing: ", "If a rule is ambiguous, multi-category, or facts conflict, status becomes UNRESOLVED → Human/Officer Escalation."),
    ("NO Speculative PII Hoarding: ", "Masks PAN/Aadhaar numbers in logs; collects only facts legally required to determine FSSAI pathway."),
], size=11.5, space_after=11)


# ═════════════════════════════════════════════════════════════════════════════
# SLIDE 6: KEY FEATURES (6 PILLARS)
# ═════════════════════════════════════════════════════════════════════════════
s6 = prs.slides.add_slide(BLANK)
add_header(s6, "05 · Key Features", "Six Differentiated Capabilities Built for Real-World MSMEs", 6)

features = [
    ("01", "Hinglish Voice & Noise Intake", "Real-time Sarvam Saaras STT + Bulbul TTS supporting natural Hindi-English mixing, numbers/lakhs/crores, and noisy shop environments with push-to-talk fallback.", INDIGO, "Criterion: Indian Speech (20%)"),
    ("02", "Official-Source Grounded RAG", "Indexes only official FSSAI Act, FoSCoS manuals, PIB March 2026 notifications & Schedule 4 rules. Every explanation carries an inline clause citation.", TEAL, "Criterion: Reliability (15%)"),
    ("03", "Deterministic Policy Engine", "Pure Python + versioned YAML rule evaluator classifies Basic / State / Central / Tatkal independently of the LLM — 100% auditable decision traces.", NAVY, "Criterion: Outcome Quality (25%)"),
    ("04", "Anti-Reversion Doc Checker", "OCR + fuzzy entity matching compares Trade Name, Legal Name, PAN & Address across Aadhaar, Bill, Rent Deed & Udyam to prevent the 30-day rejection trap.", CORAL, "Real MSME Pain Killer"),
    ("05", "Live 'What-If' Pathway Flip", "When a business fact changes mid-call (e.g., adding Swiggy/Amazon or crossing ₹1.5 Cr), rules instantly re-run and diff old vs. new requirements.", AMBER, "Mandatory PS 3 Stress Test"),
    ("06", "Decision Pack & Escalation Memo", "Exports JSON + printable PDF with Applicable / Conditional / Inapplicable / Unresolved status, Draft Mock Form A/B, and officer clarification brief.", TEAL, "Decision-Ready Output"),
]

positions = [(0.6, 1.45), (4.73, 1.45), (8.86, 1.45), (0.6, 4.18), (4.73, 4.18), (8.86, 4.18)]
for (num, title, desc, col, tag), (px, py) in zip(features, positions):
    add_card(s6, px, py, 3.87, 2.48, top_stripe=col)
    add_text(s6, px + 0.20, py + 0.20, 0.55, 0.40, num, size=18, bold=True, color=col)
    add_text(s6, px + 0.72, py + 0.24, 2.95, 0.36, title, size=13, bold=True, color=NAVY)
    add_text(s6, px + 0.20, py + 0.72, 3.47, 1.15, desc, size=10.6, color=TEXT_DARK, line_spacing=1.24)
    add_badge(s6, px + 0.20, py + 1.98, 2.40, 0.30, tag, RGBColor(0xF1, 0xF5, 0xF9), col, size=8.5)


# ═════════════════════════════════════════════════════════════════════════════
# SLIDE 7: DETERMINISTIC FSSAI POLICY ENGINE & RULE MATRIX
# ═════════════════════════════════════════════════════════════════════════════
s7 = prs.slides.add_slide(BLANK)
add_header(s7, "06 · Core Innovation", "Deterministic FSSAI Rule Matrix: Zero LLM Hallucination", 7)

add_text(s7, 0.6, 1.32, 12.1, 0.40,
         "The LLM NEVER decides license type. It only extracts structured JSON facts; the versioned rule engine returns one of four explicit requirement states.",
         size=12, color=TEXT_DARK)

# Rule flow pills
pills = [
    ("Spoken Fact JSON", "turnover: ₹40L\necomm_sale: True\nkob: Manufacturer", INDIGO_BG, INDIGO),
    ("→", "", BG_LIGHT, NAVY),
    ("Versioned Policy YAML", "fssai_rules_2026_04.yaml\nEff: 01 Apr 2026", GOLD_BG, AMBER),
    ("→", "", BG_LIGHT, NAVY),
    ("4-State Classification", "Applicable · Conditional\nInapplicable · Unresolved", TEAL_BG, TEAL),
]
px = 0.6
for t1, t2, bgc, tc in pills:
    if t1 == "→":
        add_text(s7, px, 1.85, 0.45, 0.85, "→", size=24, bold=True, color=NAVY, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        px += 0.48
    else:
        add_rect(s7, px, 1.82, 3.62, 0.90, fill_color=bgc, line_color=tc, line_pt=1.2, radius=True)
        add_text(s7, px + 0.16, 1.92, 3.30, 0.28, t1, size=11, bold=True, color=tc, align=PP_ALIGN.CENTER)
        add_text(s7, px + 0.16, 2.22, 3.30, 0.44, t2, size=9.5, color=TEXT_DARK, align=PP_ALIGN.CENTER, line_spacing=1.18)
        px += 3.68

# Classification Table
t_shape = s7.shapes.add_table(5, 4, Inches(0.6), Inches(2.96), Inches(12.13), Inches(3.22))
t = t_shape.table
for i, w in enumerate([2.05, 3.20, 3.88, 3.00]):
    t.columns[i].width = Inches(w)

for c, h in enumerate(["Requirement Status", "Trigger Condition (Rule)", "Example FSSAI Requirement", "System Action & UI Badge"]):
    style_table_cell(t.cell(0, c), h, size=10.5, bold=True, color=WHITE, bg_color=NAVY)

matrix_rows = [
    ("APPLICABLE\n(Confirmed)", "Verified fact meets official threshold\n(e.g., E-comm/Importer OR >₹50Cr)", "Central License (Form B, ₹7,500/yr), PAN, Premises Proof, Constitution Deed", "Green badge · Added to mandatory checklist + Mock Form B"),
    ("CONDITIONAL\n(Depends on Fact)", "Applies only if sub-activity exists\n(e.g., water used as ingredient)", "NABL Water Testing Report, Dimensioned Layout Plan, Machinery HP list", "Amber badge · Asks targeted yes/no question before locking"),
    ("INAPPLICABLE\n(Excluded)", "Explicitly outside tier threshold\n(e.g., ≤₹1.5Cr non-ecomm retail)", "Central License Fee, Import-Export Code (IEC), Multi-state head office reg.", "Gray badge · Hidden from effort list with reason cited"),
    ("UNRESOLVED\n(Escalate)", "Conflicting docs, hybrid KoB,\nor ambiguous product standard", "Proprietary/novel food approval, mismatched address on Udyam vs. Bill", "Red badge · Blocks mock filing; generates Officer Escalation Memo"),
]
row_colors = [TEAL_BG, GOLD_BG, RGBColor(0xF1, 0xF5, 0xF9), CORAL_BG]
text_colors = [TEAL, AMBER, TEXT_MUTED, CORAL]
for r_idx, row in enumerate(matrix_rows, start=1):
    style_table_cell(t.cell(r_idx, 0), row[0], size=10, bold=True, color=text_colors[r_idx-1], bg_color=row_colors[r_idx-1])
    style_table_cell(t.cell(r_idx, 1), row[1], size=9.8, color=TEXT_DARK, bg_color=WHITE)
    style_table_cell(t.cell(r_idx, 2), row[2], size=9.8, color=TEXT_DARK, bg_color=WHITE)
    style_table_cell(t.cell(r_idx, 3), row[3], size=9.8, color=TEXT_DARK, bg_color=WHITE)

add_text(s7, 0.6, 6.38, 12.1, 0.42,
         "Why judges love this: Every single decision output prints a rule_id (e.g., FSSAI-2026-CENT-ECOM-04), the exact official citation (PIB/MoHFW March 2026 Notice / FSS Licensing Regs), and confidence score.",
         size=10, italic=True, color=TEXT_MUTED)


# ═════════════════════════════════════════════════════════════════════════════
# SLIDE 8: UI WIREFRAME WALKTHROUGH (3 MOBILE/WEB SCREENS)
# ═════════════════════════════════════════════════════════════════════════════
s8 = prs.slides.add_slide(BLANK)
add_header(s8, "07 · Product Wireframes", "Three Core Screens: Voice Intake, Conflict Guard & Decision Pack", 8)

# Phone Frame helper
def add_phone_frame(slide, x, y, w, h, header_title, step_label):
    add_rect(slide, x, y, w, h, fill_color=NAVY, line_color=RGBColor(0x33, 0x41, 0x55), line_pt=1.5, radius=True)
    add_rect(slide, x + 0.14, y + 0.14, w - 0.28, h - 0.28, fill_color=WHITE, radius=True)
    # App top bar
    add_rect(slide, x + 0.14, y + 0.14, w - 0.28, 0.56, fill_color=NAVY)
    add_rect(slide, x + 0.14, y + 0.68, w - 0.28, 0.04, fill_color=GOLD)
    add_text(slide, x + 0.28, y + 0.23, w - 0.56, 0.36, header_title, size=11, bold=True, color=WHITE, valign=MSO_ANCHOR.MIDDLE)
    # Step caption below phone
    add_text(slide, x, y + h + 0.08, w, 0.32, step_label, size=10.5, bold=True, color=NAVY, align=PP_ALIGN.CENTER)

# Screen 1: Hinglish Voice & Slot Collector
add_phone_frame(s8, 0.72, 1.42, 3.65, 5.05, "KhaadyaSetu  ·  Voice Intake", "Screen 1: Hinglish Voice Conversation")
# Chat bubbles
add_rect(s8, 1.02, 2.28, 2.85, 0.85, fill_color=INDIGO_BG, radius=True)
add_text(s8, 1.12, 2.34, 2.65, 0.72, "👤 \"Mera achaar business hai Jaipur mein. Saal ka 40 lakh turnover hai, aur ab Amazon pe bhi bechungi.\"", size=9, color=NAVY, line_spacing=1.18)
add_rect(s8, 1.25, 3.26, 2.85, 0.90, fill_color=TEAL_BG, radius=True)
add_text(s8, 1.35, 3.32, 2.65, 0.78, "🤖 \"Samajh gaya! Amazon jaise e-commerce ke liye turnover ₹40L hone par bhi Central License (Form B) zaroori hai. Kya manufacturing mein paani ingredient hai?\"", size=8.8, color=NAVY, line_spacing=1.18)
# Extracted slots card
add_rect(s8, 1.02, 4.30, 3.08, 1.18, fill_color=BG_LIGHT, line_color=BORDER, radius=True)
add_text(s8, 1.14, 4.38, 2.84, 0.24, "LIVE EXTRACTED FACTS (JSON)", size=8, bold=True, color=TEXT_MUTED)
add_text(s8, 1.14, 4.63, 2.84, 0.80, "✓ State: Rajasthan (Jaipur)\n✓ KoB: Manufacturer · ₹40L\n⚡ E-Commerce: YES  [Flipped → Central]\n? Water Test: Pending user answer", size=8.8, color=TEXT_DARK, line_spacing=1.25)
# Mic bar
add_rect(s8, 1.45, 5.66, 2.20, 0.44, fill_color=GOLD, radius=True)
add_text(s8, 1.45, 5.66, 2.20, 0.44, "🎙  Tap / Speak Hinglish", size=9.5, bold=True, color=NAVY, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

# Screen 2: Cross-Doc Mismatch Shield
add_phone_frame(s8, 4.84, 1.42, 3.65, 5.05, "Anti-Reversion Doc Check", "Screen 2: Cross-Document Conflict Alert")
add_rect(s8, 5.14, 2.28, 3.05, 0.72, fill_color=CORAL_BG, line_color=CORAL, radius=True)
add_text(s8, 5.26, 2.36, 2.82, 0.56, "⚠  2 BLOCKERS DETECTED\nFix before filing to avoid 30-day FoSCoS auto-rejection!", size=8.8, bold=True, color=CORAL, line_spacing=1.22)
# Doc list
docs_ui = [
    ("✓  PAN Card (Masked: XXXX4K)", "Name: Sunita Sharma · Verified", TEAL_BG, TEAL),
    ("⚠  Electricity Bill (JVVNL)", "Address: 'Plot 14B' vs '14-B' mismatch", CORAL_BG, CORAL),
    ("⚠  Udyam Certificate", "Name: 'Sunita Devi' ≠ PAN 'Sharma'", CORAL_BG, CORAL),
    ("⏳  NABL Water Test Report", "Missing — Conditional (confirm water use)", GOLD_BG, AMBER),
]
dy = 3.16
for dt, ds, dbg, dtc in docs_ui:
    add_rect(s8, 5.14, dy, 3.05, 0.62, fill_color=dbg, radius=True)
    add_text(s8, 5.26, dy + 0.08, 2.82, 0.24, dt, size=8.8, bold=True, color=dtc)
    add_text(s8, 5.26, dy + 0.31, 2.82, 0.24, ds, size=8.2, color=TEXT_DARK)
    dy += 0.72
add_rect(s8, 5.14, 6.02, 3.05, 0.14, fill_color=WHITE)
add_badge(s8, 5.14, 5.66, 3.05, 0.42, "Generate Correction Checklist →", NAVY, GOLD, size=9)

# Screen 3: Decision Pack & Mock Submission
add_phone_frame(s8, 8.96, 1.42, 3.65, 5.05, "Regulatory-Readiness Pack", "Screen 3: Decision Pack & Mock Form")
add_rect(s8, 9.26, 2.28, 3.05, 0.62, fill_color=TEAL_BG, line_color=TEAL, radius=True)
add_text(s8, 9.38, 2.34, 2.82, 0.50, "PATHWAY: CENTRAL LICENSE (FORM B)\nRule ID: FSSAI-2026-CENT-ECOM-04\nEst. Govt Fee: ₹7,500 / yr  (Perpetual)", size=8.3, bold=True, color=TEAL, line_spacing=1.2)
add_rect(s8, 9.26, 3.04, 3.05, 1.46, fill_color=BG_LIGHT, line_color=BORDER, radius=True)
add_text(s8, 9.38, 3.12, 2.82, 0.22, "MOCK SUBMISSION SUMMARY (DRAFT)", size=8, bold=True, color=NAVY)
add_text(s8, 9.38, 3.36, 2.82, 1.06, "Entity: Maa Ki Rasoi Pickles\nAuthority: FSSAI Central (Region North)\nChecklist: 6 Ready · 2 Fix · 1 Pending\nStatus: NOT SUBMITTED (Draft Only)\nCitation: PIB Mar 2026 / FSS Regs", size=8.4, color=TEXT_DARK, line_spacing=1.26)
add_rect(s8, 9.26, 4.64, 3.05, 0.86, fill_color=GOLD_BG, line_color=AMBER, radius=True)
add_text(s8, 9.38, 4.72, 2.82, 0.70, "DISCLAIMER & AUTHORITY LIMIT\nAdvisory readiness pack only. Does NOT certify compliance or submit to FoSCoS.", size=8.2, bold=True, color=NAVY, line_spacing=1.24)
add_badge(s8, 9.26, 5.66, 1.48, 0.42, "Export JSON", NAVY, WHITE, size=8.8)
add_badge(s8, 10.83, 5.66, 1.48, 0.42, "Download PDF", TEAL, WHITE, size=8.8)


# ═════════════════════════════════════════════════════════════════════════════
# SLIDE 9: ALL 5 MANDATORY PS 3 DEMO SCENARIOS
# ═════════════════════════════════════════════════════════════════════════════
s9 = prs.slides.add_slide(BLANK)
add_header(s9, "08 · Mandatory Stress Conditions", "Complete Coverage of All 5 Required PS 3 Demonstration Scenarios", 9)

t9_shape = s9.shapes.add_table(6, 4, Inches(0.6), Inches(1.42), Inches(12.13), Inches(4.78))
t9 = t9_shape.table
for i, w in enumerate([2.55, 3.05, 3.68, 2.85]):
    t9.columns[i].width = Inches(w)

for c, h in enumerate(["PS 3 Mandatory Scenario", "Hinglish User Input / Trigger", "Deterministic System Behavior", "Audit Output Produced"]):
    style_table_cell(t9.cell(0, c), h, size=10.5, bold=True, color=WHITE, bg_color=NAVY)

scenarios = [
    ("1. Fact Change Flips\nRegulatory Pathway", "\"Ab hum Amazon aur Swiggy pe bhi sell karne ki soch rahe hain\"", "Re-runs rule engine live: turnover ₹40L alone was Basic (Form A), e-commerce flag flips pathway → Central License (Form B).", "Pathway Diff Log:\nBasic → Central (+₹7,400 fee diff, +4 docs)"),
    ("2. Missing Information\nor Documentation", "User hasn't uploaded premises rent agreement / water test report", "Refuses to finalize mock submission. Marks status Incomplete, explains exact format & where to obtain it in simple Hinglish.", "Pending Checklist Item\nwith blocker tag & source"),
    ("3. Ambiguous Eligibility\nor Rule Condition", "\"Homemade fermented achaar + herbal immunity powder mix\"", "Detects hybrid food + nutraceutical/proprietary ambiguity. Cannot cleanly map standard KoB product code.", "Status: UNRESOLVED\nFlags for official clarity"),
    ("4. MSME Does Not Meet\nPrescribed Requirement", "Applying for Tatkal issuance while operating as a food manufacturer", "Deterministically rejects Tatkal path (reserved for low-risk retail/wholesale/transport) and routes to standard Form B queue.", "Ineligible Tag + Exact\nFSSAI Tatkal Clause Cited"),
    ("5. Authority Clarification\n/ Human Escalation", "Udyam name 'Sunita Devi' ≠ PAN 'Sunita Sharma' + proprietary claim", "Halts draft filing, surfaces confidence drop, and refuses to certify eligibility. Generates structured escalation package.", "Draft Officer Escalation\nMemo (JSON + PDF)"),
]
for r_idx, row in enumerate(scenarios, start=1):
    bg = WHITE if r_idx % 2 == 1 else RGBColor(0xF8, 0xFA, 0xFC)
    style_table_cell(t9.cell(r_idx, 0), row[0], size=9.8, bold=True, color=NAVY, bg_color=bg)
    style_table_cell(t9.cell(r_idx, 1), row[1], size=9.5, italic=True, color=INDIGO, bg_color=bg)
    style_table_cell(t9.cell(r_idx, 2), row[2], size=9.5, color=TEXT_DARK, bg_color=bg)
    style_table_cell(t9.cell(r_idx, 3), row[3], size=9.3, bold=True, color=TEAL, bg_color=bg)

add_card(s9, 0.6, 6.36, 12.13, 0.52, fill=GOLD_BG, border=AMBER)
add_text(s9, 0.85, 6.46, 11.6, 0.32,
         "Bonus Resilience Test:  Every demo run also injects ambient kitchen/traffic noise + mid-sentence Hindi/English code-switching to prove Indian Speech robustness (20% judging weight).",
         size=10, bold=True, color=NAVY, valign=MSO_ANCHOR.MIDDLE)


# ═════════════════════════════════════════════════════════════════════════════
# SLIDE 10: TECHNICAL ARCHITECTURE & IMPLEMENTATION APPROACH
# ═════════════════════════════════════════════════════════════════════════════
s10 = prs.slides.add_slide(BLANK)
add_header(s10, "09 · Architecture & Build Plan", "Layered Neuro-Symbolic Architecture & 4-Phase Implementation", 10)

# Architecture layers (top visual block)
layers = [
    ("1. VOICE & DOC INTAKE", "Sarvam Saaras STT (Hinglish)\nBulbul V4 Flash TTS (<250ms)\nOCR (PaddleOCR / DocTR)\nWeb + Mobile Mic UI", INDIGO, 0.6),
    ("2. STATE & ORCHESTRATION", "LangGraph State Machine\nSlot Collector (min facts)\nPII Masking Middleware\nSession Audit Logger", NAVY, 3.66),
    ("3. POLICY + RAG CORE", "Deterministic Python Engine\n(fssai_rules_2026_04.yaml)\nCited Qdrant Vector Store\n(FSSAI / PIB Official Only)", TEAL, 6.72),
    ("4. OUTPUT & ESCALATION", "Decision Pack (JSON + PDF)\nMock Form A / B Draft\nConflict Diff Engine\nOfficer Escalation Memo", AMBER, 9.78),
]
for ltitle, lbody, lcol, lx in layers:
    add_card(s10, lx, 1.42, 2.95, 1.98, top_stripe=lcol)
    add_text(s10, lx + 0.16, 1.58, 2.63, 0.30, ltitle, size=9.5, bold=True, color=lcol)
    add_text(s10, lx + 0.16, 1.95, 2.63, 1.30, lbody, size=10.2, color=TEXT_DARK, line_spacing=1.32)
    if lx < 9.5:
        arr = s10.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(lx + 2.98), Inches(2.30), Inches(0.10), Inches(0.20))
        arr.fill.solid()
        arr.fill.fore_color.rgb = GOLD
        arr.line.fill.background()

# Governance strip
add_rect(s10, 0.6, 3.55, 12.13, 0.44, fill_color=NAVY, radius=True)
add_text(s10, 0.85, 3.63, 11.6, 0.28,
         "HORIZONTAL TRUST LAYER:   Strict Authority Guardrails   ·   Versioned Source Citations   ·   Zero Live Govt API Calls   ·   Full Append-Only Audit Trail (JSONL)",
         size=9.5, bold=True, color=GOLD, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

# 4-Phase Implementation Roadmap
add_text(s10, 0.6, 4.22, 6.0, 0.32, "IMPLEMENTATION ROADMAP (PROTOTYPE TO PILOT)", size=10.5, bold=True, color=NAVY)
phases = [
    ("PHASE 1 · Wk 1–2", "Rulebook & Corpus", "• Encode 2026 FSSAI YAML rules\n• Ingest PIB/FoSCoS PDFs\n• Unit-test 40 edge cases", TEAL),
    ("PHASE 2 · Wk 3–4", "Voice + Orchestrator", "• Integrate Sarvam STT/TTS\n• Build LangGraph slot flow\n• Add mid-call pathway flip", INDIGO),
    ("PHASE 3 · Wk 5–6", "Docs & Pack Export", "• OCR + fuzzy mismatch gate\n• PDF/JSON Decision Pack\n• Mock Form A/B & Escalation", AMBER),
    ("PHASE 4 · Wk 7–8", "Red-Team & Eval", "• Noisy Hinglish WER tests\n• Baseline vs KhaadyaSetu\n• Latency & cost profiling", CORAL),
]
px = 0.6
for ptitle, psub, pbody, pcol in phases:
    add_card(s10, px, 4.62, 2.86, 2.15, top_stripe=pcol)
    add_badge(s10, px + 0.16, 4.82, 1.55, 0.28, ptitle, pcol, WHITE, size=8.3)
    add_text(s10, px + 0.16, 5.18, 2.54, 0.30, psub, size=12, bold=True, color=NAVY)
    add_text(s10, px + 0.16, 5.52, 2.54, 1.15, pbody, size=10, color=TEXT_DARK, line_spacing=1.30)
    px += 3.09


# ═════════════════════════════════════════════════════════════════════════════
# SLIDE 11: EVALUATION HARNESS, LATENCY & UNIT ECONOMICS
# ═════════════════════════════════════════════════════════════════════════════
s11 = prs.slides.add_slide(BLANK)
add_header(s11, "10 · Evidence & Unit Economics", "Economically Viable at ₹4–₹6 per Journey vs. ₹1,000–₹3,000 Consultants", 11)

# Left: Unit economics table
add_card(s11, 0.6, 1.42, 6.25, 3.62, top_stripe=TEAL)
add_text(s11, 0.85, 1.62, 5.8, 0.32, "EST. COST PER COMPLETE 6-MINUTE MSME SESSION", size=10, bold=True, color=NAVY)

tu_shape = s11.shapes.add_table(6, 3, Inches(0.82), Inches(2.02), Inches(5.80), Inches(2.45))
tu = tu_shape.table
for i, w in enumerate([2.50, 2.00, 1.30]):
    tu.columns[i].width = Inches(w)
for c, h in enumerate(["Component", "Published Rate (2026)", "Est. Cost"]):
    style_table_cell(tu.cell(0, c), h, size=9.8, bold=True, color=WHITE, bg_color=NAVY)
econ_rows = [
    ("STT: Sarvam Saaras (4 min user)", "~₹0.50 / min (₹30/hr)", "₹2.00"),
    ("TTS: Bulbul V4 Flash (~1K chars)", "~₹2.00 / 1,000 chars", "₹2.00"),
    ("LLM Extraction & Explanation", "~6K–8K tokens / session", "₹0.80"),
    ("OCR + Rule Engine + PDF Export", "Self-hosted / lightweight", "₹0.30"),
    ("TOTAL PER FULL JOURNEY", "99.7% cheaper than ₹2K agent", "₹5.10"),
]
for r_idx, row in enumerate(econ_rows, start=1):
    is_tot = r_idx == 5
    bg = TEAL_BG if is_tot else (WHITE if r_idx % 2 == 1 else RGBColor(0xF8, 0xFA, 0xFC))
    style_table_cell(tu.cell(r_idx, 0), row[0], size=9.4, bold=is_tot, color=TEAL if is_tot else TEXT_DARK, bg_color=bg)
    style_table_cell(tu.cell(r_idx, 1), row[1], size=9.2, color=TEXT_MUTED if not is_tot else TEAL, bg_color=bg)
    style_table_cell(tu.cell(r_idx, 2), row[2], size=9.6, bold=True, color=TEAL if is_tot else NAVY, bg_color=bg, align=PP_ALIGN.RIGHT)
add_text(s11, 0.85, 4.58, 5.8, 0.35,
         "Optional Bhashini fallback: Free for POC/govt pilots; Sarvam used for sub-250ms production TTS.",
         size=8.6, italic=True, color=TEXT_MUTED)

# Right: Latency & Performance Targets + Chart
add_card(s11, 7.10, 1.42, 5.63, 3.62, top_stripe=INDIGO)
add_text(s11, 7.35, 1.62, 5.15, 0.32, "TARGET LATENCY BUDGET (END-TO-END TURN)", size=10, bold=True, color=NAVY)
lat_items = [
    ("STT Streaming Transcript", "450 ms", 0.32, INDIGO),
    ("Intent + JSON Slot Extract", "550 ms", 0.39, NAVY),
    ("Deterministic Rule Check", "15 ms", 0.04, TEAL),
    ("TTS First-Byte Audio", "240 ms", 0.17, AMBER),
]
ly = 2.15
for lname, lval, frac, lcol in lat_items:
    add_text(s11, 7.35, ly, 3.3, 0.28, lname, size=10, color=TEXT_DARK)
    add_text(s11, 11.45, ly, 1.0, 0.28, lval, size=10, bold=True, color=lcol, align=PP_ALIGN.RIGHT)
    add_rect(s11, 7.35, ly + 0.30, 5.10, 0.16, fill_color=RGBColor(0xE2, 0xE8, 0xF0), radius=True)
    add_rect(s11, 7.35, ly + 0.30, max(0.18, 5.10 * frac), 0.16, fill_color=lcol, radius=True)
    ly += 0.62
add_text(s11, 7.35, 4.60, 5.10, 0.32,
         "Total perceived voice turn-around:  ~1.25 – 1.80 seconds  (real-time conversational)",
         size=9.5, bold=True, color=NAVY)

# Bottom: Evaluation Harness Plan
add_card(s11, 0.6, 5.26, 12.13, 1.54, fill=NAVY, border=NAVY)
add_text(s11, 0.88, 5.42, 11.5, 0.28, "EVALUATION HARNESS & FAILURE DISCLOSURE PLAN (10% RUBRIC WEIGHT)", size=10, bold=True, color=GOLD)
ev_cols = [
    ("Benchmark Dataset", "50 scripted Hinglish journeys (clean, noisy kitchen, regional accent) + 20 adversarial edge cases."),
    ("Baseline Comparison", "Compare KhaadyaSetu vs. vanilla LLM RAG prompt (no deterministic engine) on pathway accuracy."),
    ("Key Metrics Tracked", "Pathway F1 (target ≥98%), Doc-mismatch recall (≥95%), Citation faithfulness (100%), WER under noise."),
    ("Failure Disclosure", "Publish every misheard number/crore-lakh error, ambiguous food code & escalation fallback openly."),
]
ex = 0.88
for et, ed in ev_cols:
    add_text(s11, ex, 5.76, 2.75, 0.25, et, size=10, bold=True, color=WHITE)
    add_text(s11, ex, 6.02, 2.75, 0.65, ed, size=9.0, color=RGBColor(0xCB, 0xD5, 0xE1), line_spacing=1.2)
    ex += 2.95


# ═════════════════════════════════════════════════════════════════════════════
# SLIDE 12: RUBRIC ALIGNMENT, ROADMAP & SOURCES
# ═════════════════════════════════════════════════════════════════════════════
s12 = prs.slides.add_slide(BLANK)
add_header(s12, "11 · Rubric Fit & Citations", "Aligned to Every EY Techathon 7.0 Evaluation Criterion", 12, dark=True)

# Rubric checklist cards (left)
add_card(s12, 0.6, 1.42, 7.25, 5.32, fill=NAVY_SOFT, border=RGBColor(0x3A, 0x3A, 0x52), top_stripe=GOLD)
add_text(s12, 0.85, 1.62, 6.7, 0.32, "COMMON EVALUATION CRITERIA MAPPING (100% COVERAGE)", size=10, bold=True, color=GOLD)
rubric = [
    ("Outcome Quality", "25%", "Correct April 2026 FSSAI pathway + personalized checklist + Mock Form A/B."),
    ("Indian Speech", "20%", "Hinglish code-mix via Sarvam Saaras/Bulbul + noise & number verification."),
    ("Reliability & Safe Fail", "15%", "4-state rule output, conflict gate, no live submission, explicit escalation."),
    ("Technical Execution", "15%", "Neuro-symbolic LangGraph + versioned YAML policy + append-only audit log."),
    ("Evidence & Evaluation", "10%", "50-case Hinglish eval set, vanilla-LLM baseline, honest failure log."),
    ("Latency & Cost", "10%", "~1.5s turn-around; ₹5.10/session vs. ₹1,000–₹3,000 consultant fee."),
    ("Billion Voices Test", "5%", "Unseen Hinglish scenario handled safely by deterministic fallback rules."),
]
ry = 2.08
for name, wt, desc in rubric:
    add_badge(s12, 0.85, ry, 0.72, 0.34, wt, GOLD, NAVY, size=9.5)
    add_text(s12, 1.72, ry, 1.95, 0.34, name, size=10.5, bold=True, color=WHITE, valign=MSO_ANCHOR.MIDDLE)
    add_text(s12, 3.68, ry, 3.92, 0.38, desc, size=9.5, color=RGBColor(0xCB, 0xD5, 0xE1), valign=MSO_ANCHOR.MIDDLE, line_spacing=1.15)
    ry += 0.63

# Right: Scale Vision + Market Research Sources
add_card(s12, 8.15, 1.42, 4.58, 2.30, fill=NAVY_SOFT, border=RGBColor(0x3A, 0x3A, 0x52), top_stripe=TEAL)
add_text(s12, 8.40, 1.62, 4.10, 0.30, "FUTURE SCALE (POST-TECHATHON)", size=10, bold=True, color=TEAL)
add_rich_bullets(s12, 8.40, 2.00, 4.08, 1.60, [
    ("More Languages: ", "Plug-in Bhashini / Sarvam packs for Marathi, Tamil, Telugu & Bengali."),
    ("Ecosystem Partners: ", "Deploy at CSCs, PMFME district offices & SIDBI/bank onboarding desks."),
    ("Modular Rulepacks: ", "Reuse the exact same engine for GST, Trade License & SPCB consents."),
], size=10, color=RGBColor(0xE2, 0xE8, 0xF0), space_after=8)

add_card(s12, 8.15, 3.96, 4.58, 2.78, fill=NAVY_SOFT, border=RGBColor(0x3A, 0x3A, 0x52), top_stripe=AMBER)
add_text(s12, 8.40, 4.16, 4.10, 0.30, "VERIFIED MARKET & POLICY SOURCES", size=10, bold=True, color=GOLD)
sources = [
    "• MoHFW / PIB (Mar 2026): FSSAI turnover reform eff. Apr 1, 2026 & perpetual validity.",
    "• FSSAI FoSCoS Portal (foscos.fssai.gov.in): 74.33L active licenses/regs (mid-2026), Tatkal rules & fee schedule.",
    "• MoMSME Udyam & UAP (late 2026): 10+ Cr registrations; 99.39% micro; 37.8% women-led.",
    "• Sarvam AI / Bhashini (2026): Published STT (₹30/hr), TTS (₹2/1K chars) & sub-250ms latency.",
    "• EY Techathon 7.0: Official Problem Statement 3 Case Study PDF.",
]
add_text(s12, 8.40, 4.52, 4.08, 2.10, "\n".join(sources), size=8.8, color=RGBColor(0xCB, 0xD5, 0xE1), line_spacing=1.28)


# ── Save ─────────────────────────────────────────────────────────────────────
out_path = r"c:\Users\maaka\Documents\antigravity\busy-hopper\KhaadyaSetu_PS3_Idea_Deck.pptx"
prs.save(out_path)
print("Saved PPTX:", out_path)
