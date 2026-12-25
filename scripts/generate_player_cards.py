#!/usr/bin/env python3
"""
Thunder Boards Lacrosse - player card generator.

Reads the NLL stats/ratings CSV and writes a print-ready PDF of player cards,
6 per US-letter page (2 across x 3 down), sized for 8.5" x 11" perforated
card stock that splits into six 4.25" x 3.667" cards.

    pip install reportlab pandas
    python generate_player_cards.py NLL_stats.csv -o thunder_boards_cards.pdf

Options:
    --team SD          only print one team (repeatable)
    --guides           draw thin cut guides (handy for test prints on plain paper)
"""

import argparse
import math

import pandas as pd
from reportlab.lib.colors import HexColor, white, black, Color
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas

# --------------------------------------------------------------------------
# Sheet layout - adjust here if your stock differs
# --------------------------------------------------------------------------
PAGE_W, PAGE_H = letter          # 8.5 x 11 in
COLS, ROWS = 2, 3
SHEET_MARGIN_X = 0.0 * inch      # perforated stock is edge-to-edge; raise if
SHEET_MARGIN_Y = 0.0 * inch      # your printer can't print to the edge
CARD_W = (PAGE_W - 2 * SHEET_MARGIN_X) / COLS   # 4.25 in
CARD_H = (PAGE_H - 2 * SHEET_MARGIN_Y) / ROWS   # 3.667 in
CARD_INSET = 0.25 * inch         # white border inside each perforated card, on all four sides.
                                 # Keeps artwork away from the sheet edge (printers can't print
                                 # there) and hides small perforation misalignment. Raise if
                                 # your printer still clips; 0 = full bleed.
SAFE = 0.10 * inch               # text padding inside the printed card artwork

# --------------------------------------------------------------------------
# Teams: (city shown on card, primary, accent, text-on-primary)
# Colors are approximations - tweak to taste.
# --------------------------------------------------------------------------
TEAMS = {
    "BUF": ("Buffalo",         "#F37021", "#111111", "#111111"),
    "CAL": ("Calgary",      "#D22630", "#111111", "#FFFFFF"),
    "COL": ("Colorado",        "#54585A", "#A6192E", "#FFFFFF"),
    "GEO": ("Georgia",           "#FFB81C", "#111111", "#111111"),
    "HFX": ("Halifax",    "#0B1F3A", "#00A3AD", "#FFFFFF"),
    "LV":  ("Las Vegas",   "#B5651D", "#1A1A1A", "#FFFFFF"),
    "OSH": ("Oshawa",       "#7A1C1C", "#C0C0C0", "#FFFFFF"),
    "OTT": ("Ottawa",      "#151515", "#C9A227", "#FFFFFF"),
    "PHI": ("Philadelphia",      "#9E1B32", "#E0B03A", "#FFFFFF"),
    "ROC": ("Rochester",   "#4B2E83", "#F2C230", "#FFFFFF"),
    "SAS": ("Saskatchewan",       "#00843D", "#111111", "#FFFFFF"),
    "SD":  ("San Diego",         "#0072CE", "#F2A900", "#FFFFFF"),
    "TOR": ("Toronto",            "#233E8B", "#D22630", "#FFFFFF"),
    "VAN": ("Vancouver",      "#2B2826", "#D9822B", "#FFFFFF"),
}
DEFAULT_TEAM = ("Free Agent", "#444444", "#999999", "#FFFFFF")

# --------------------------------------------------------------------------
# Game ratings, grouped. (column, label)
# --------------------------------------------------------------------------
RATING_GROUPS_LEFT = [
    ("SHOOTING", [("ShotCorn", "Corner Shot"), ("ShotNonCorn", "Non-Corner"),
                  ("Dunk", "Dunk"), ("CreateShot", "Create Shot")]),
    ("PASSING", [("StandardPass", "Standard Pass"), ("GreatPass", "Great Pass")]),
    ("BALL CARRY", [("Dodge", "Dodge"), ("Keep", "Keep"), ("Transition", "Transition")]),
]
RATING_GROUPS_RIGHT = [
    ("DEFENSE", [("LB", "Loose Balls"), ("CTO", "Caused TO"),
                 ("DefActiv", "Def. Activity"), ("DefActTeamAdj", "Def. Team-Adj")]),
    ("FACEOFF", [("FaceoffPower", "FO Power"), ("FaceoffWin", "FO Win")]),
    ("DISCIPLINE", [("Penalty", "Penalty"), ("Injury", "Injury")]),
]
RATING_MIN, RATING_MAX = 15, 28   # range observed in the data; used for bar length

# Bottom stat bar: (label, function(row) -> str)
def _pct(v, decimals=0):
    if pd.isna(v):
        return "-"
    s = str(v).strip().rstrip("%")
    try:
        return f"{float(s):.{decimals}f}%"
    except ValueError:
        return "-"

STAT_BAR = [
    ("GP",   lambda r: f"{int(r['GP'])}"),
    ("G",    lambda r: f"{int(r['G'])}"),
    ("A",    lambda r: f"{int(r['A'])}"),
    ("PTS",  lambda r: f"{int(r['Pts'])}"),
    ("SOG",  lambda r: f"{int(r['SOG'])}"),
    ("SH%",  lambda r: _pct(r["SH%"]) if r["SOG"] > 0 else "-"),
    ("LB/G", lambda r: f"{float(r['LB/G']):.1f}"),
    ("CTO/G", lambda r: f"{float(r['CTO/Game']):.1f}"),
    ("PIM",  lambda r: f"{int(r['PIM'])}"),
    ("FOW",  lambda r: f"{int(r['FOW'])}"),
    ("FO%",  lambda r: _pct(r["FO%"]) if r["FOA"] > 0 else "-"),
]

SEASON_LABEL = "2025-26 Season"

# relative column widths in the stat bar (anything not listed = 1.0)
STAT_WIDTH = {"SH%": 1.15, "FO%": 1.15}


# --------------------------------------------------------------------------
def parse_teams(s):
    teams = [t.strip() for t in str(s).split(",") if t.strip()]
    current = teams[1] if len(teams) > 1 else (teams[0] if teams else "")
    return teams, current


def mix(hex_a, hex_b, t):
    a, b = HexColor(hex_a), HexColor(hex_b)
    return Color(a.red + (b.red - a.red) * t,
                 a.green + (b.green - a.green) * t,
                 a.blue + (b.blue - a.blue) * t)


def fit_font(c, text, font, size, max_w, min_size=7):
    while size > min_size and c.stringWidth(text, font, size) > max_w:
        size -= 0.5
    return size


def fmt_rating(v):
    if pd.isna(v):
        return "-"
    v = float(v)
    return f"{v:.0f}" if v == int(v) else f"{v:.1f}"



def _avg(vals):
    vals = [float(v) for v in vals if not pd.isna(v)]
    return sum(vals) / len(vals) if vals else None


def round_tenth(v):
    """Round to the nearest tenth, with halves rounding up (15.25 -> 15.3)."""
    if v is None:
        return None
    from decimal import Decimal, ROUND_HALF_UP
    return float(Decimal(repr(v)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def overall_ratings(r):
    """OFF = (2 x Shooting avg + Passing avg + Ball Carry avg) / 4
       DEF = average of the Defense ratings"""
    g = {name: _avg([r.get(col) for col, _ in items])
         for name, items in RATING_GROUPS_LEFT + RATING_GROUPS_RIGHT}
    parts = [(g["SHOOTING"], 2), (g["PASSING"], 1), (g["BALL CARRY"], 1)]
    if any(v is None for v, _ in parts):
        off = None
    else:
        off = sum(v * w for v, w in parts) / 4
    return round_tenth(off), round_tenth(g["DEFENSE"])

def draw_card(c, x, y, r, card_no):
    teams, cur = parse_teams(r["Teams"])
    tname, primary, accent, on_primary = TEAMS.get(cur, DEFAULT_TEAM)
    x, y = x + CARD_INSET, y + CARD_INSET
    W, H = CARD_W - 2 * CARD_INSET, CARD_H - 2 * CARD_INSET
    ix, iw = x + SAFE, W - 2 * SAFE

    TXT = black

    # background -----------------------------------------------------------
    c.setFillColor(white)
    c.rect(x, y, W, H, stroke=0, fill=1)

    # header: white, framed by team-color stripes --------------------------
    head_h = 0.76 * inch
    hy = y + H - head_h
    top_band = 0.09 * inch                      # thin color band along the top edge
    c.setFillColor(HexColor(primary))
    c.rect(x, y + H - top_band, W, top_band, stroke=0, fill=1)
    c.rect(x, hy - 0.06 * inch, W, 0.06 * inch, stroke=0, fill=1)
    c.setFillColor(HexColor(accent))
    c.rect(x, hy - 0.09 * inch, W, 0.03 * inch, stroke=0, fill=1)

    # overall ratings (top right) -----------------------------------------
    off_r, def_r = overall_ratings(r)
    badge_w, badge_h, badge_gap = 0.44 * inch, 0.44 * inch, 0.06 * inch
    by = y + H - top_band - 0.05 * inch - badge_h
    badges_left = x + W - SAFE - 2 * badge_w - badge_gap
    for k, (lab, val) in enumerate((("OFF", off_r), ("DEF", def_r))):
        bx = badges_left + k * (badge_w + badge_gap)
        c.setFillColor(mix(primary, "#FFFFFF", 0.78))
        c.setStrokeColor(HexColor(primary))
        c.setLineWidth(1.4)
        c.roundRect(bx, by, badge_w, badge_h, 4, stroke=1, fill=1)
        c.setFillColor(black)
        c.setFont("Helvetica-Bold", 6.5)
        c.drawCentredString(bx + badge_w / 2, by + badge_h - 9, lab)
        txt_val = "-" if val is None else f"{val:.1f}"
        c.setFont("Helvetica-Bold", fit_font(c, txt_val, "Helvetica-Bold", 15, badge_w - 4, 9))
        c.drawCentredString(bx + badge_w / 2, by + 8, txt_val)

    # name block -----------------------------------------------------------
    c.setFillColor(TXT)
    top = y + H - SAFE - 0.03 * inch
    first = str(r["First Name"]).upper()
    c.setFont("Helvetica", 9)
    c.drawString(ix, top - 8, first)
    is_rookie = str(r["Rookie?"]).strip().lower().startswith("y")
    last = str(r["Last Name"]).upper()
    name_max_w = badges_left - ix - 6
    fs = fit_font(c, last, "Helvetica-Bold", 20, name_max_w, 11)
    c.setFillColor(TXT)
    c.setFont("Helvetica-Bold", fs)
    c.drawString(ix, top - 8 - fs * 0.95, last)

    c.setFont("Helvetica-Bold", 7.5)
    team_line = tname.upper()
    if len(teams) > 1:
        team_line += f"   (ALSO {', '.join(t for t in teams if t != cur)})"
    c.drawString(ix, hy + 4, team_line)
    if is_rookie:   # small badge just after the team name
        rbx = ix + c.stringWidth(team_line, "Helvetica-Bold", 7.5) + 9
        rbw, rbh = 0.42 * inch, 0.14 * inch
        c.setFillColor(mix(primary, "#FFFFFF", 0.80))
        c.setStrokeColor(HexColor(primary))
        c.setLineWidth(0.8)
        c.roundRect(rbx, hy + 1.6, rbw, rbh, 2.5, stroke=1, fill=1)
        c.setFillColor(TXT)
        c.setFont("Helvetica-Bold", 6.3)
        c.drawCentredString(rbx + rbw / 2, hy + 4.3, "ROOKIE")

    # card number, bottom-right of header
    c.setFont("Helvetica", 6.5)
    c.drawRightString(x + W - SAFE, hy + 4, f"#{card_no:03d}")

    # bottom stat bar: white with a team-color rule on top -----------------
    bar_h = 0.46 * inch
    c.setFillColor(HexColor(primary))
    c.rect(x, y + bar_h, W, 0.05 * inch, stroke=0, fill=1)

    c.setFillColor(TXT)
    c.setFont("Helvetica-Bold", 5.2)
    c.drawString(ix, y + bar_h - 8, SEASON_LABEL)
    c.drawRightString(x + W - SAFE, y + bar_h - 8, "THUNDER BOARDS LACROSSE")

    # wider columns for stats that print longer values
    weights = [STAT_WIDTH.get(lab, 1.0) for lab, _ in STAT_BAR]
    unit = iw / sum(weights)
    left = ix
    for i, (lab, fn) in enumerate(STAT_BAR):
        cw = unit * weights[i]
        cx = left + cw / 2
        left += cw
        try:
            val = fn(r)
        except Exception:
            val = "-"
        c.setFillColor(TXT)
        c.setFont("Helvetica-Bold", fit_font(c, val, "Helvetica-Bold", 10, cw - 2, 7))
        c.drawCentredString(cx, y + SAFE + 5.5, val)
        c.setFont("Helvetica", 5.5)
        c.drawCentredString(cx, y + SAFE - 1, lab)

    # ratings body ---------------------------------------------------------
    body_top = hy - 0.09 * inch - 5
    body_bot = y + bar_h + 0.05 * inch + 5
    col_gap = 0.16 * inch
    col_w = (iw - col_gap) / 2
    rows_left = sum(1 + len(g[1]) for g in RATING_GROUPS_LEFT)
    rows_right = sum(1 + len(g[1]) for g in RATING_GROUPS_RIGHT)
    row_h = (body_top - body_bot) / max(rows_left, rows_right)
    bar_fill = HexColor(primary) if primary != "#FFB81C" else mix(primary, "#000000", 0.25)

    for col_i, groups in enumerate((RATING_GROUPS_LEFT, RATING_GROUPS_RIGHT)):
        cx0 = ix + col_i * (col_w + col_gap)
        cy = body_top
        for gname, items in groups:
            cy -= row_h
            c.setFillColor(TXT)
            c.setFont("Helvetica-Bold", 6.3)
            c.drawString(cx0, cy + row_h * 0.22, gname)
            c.setStrokeColor(HexColor(primary))
            c.setLineWidth(0.6)
            gw = c.stringWidth(gname, "Helvetica-Bold", 6.3)
            c.line(cx0 + gw + 3, cy + row_h * 0.22 + 2.2, cx0 + col_w, cy + row_h * 0.22 + 2.2)
            for col, label in items:
                cy -= row_h
                v = r.get(col)
                # label
                c.setFillColor(TXT)
                c.setFont("Helvetica", 6.6)
                c.drawString(cx0 + 3, cy + row_h * 0.25, label)
                # value box: team-color border + light tint so black text reads
                box_w = 0.27 * inch
                bx = cx0 + col_w - box_w
                c.setFillColor(mix(primary, "#FFFFFF", 0.78))
                c.setStrokeColor(HexColor(primary))
                c.setLineWidth(1)
                c.roundRect(bx, cy + 1.3, box_w, row_h - 2.6, 2, stroke=1, fill=1)
                c.setFillColor(TXT)
                c.setFont("Helvetica-Bold", 7.6)
                c.drawCentredString(bx + box_w / 2, cy + row_h * 0.27, fmt_rating(v))
                # bar between label and box
                bar_x = cx0 + 0.66 * inch
                bar_w = bx - 3 - bar_x
                c.setFillColor(mix(primary, "#FFFFFF", 0.80))
                c.rect(bar_x, cy + row_h * 0.33, bar_w, 2.6, stroke=0, fill=1)
                if not pd.isna(v):
                    frac = (float(v) - RATING_MIN + 1) / (RATING_MAX - RATING_MIN + 1)
                    frac = max(0.0, min(1.0, frac))
                    c.setFillColor(bar_fill)
                    c.rect(bar_x, cy + row_h * 0.33, bar_w * frac, 2.6, stroke=0, fill=1)


def draw_guides(c):
    c.setStrokeColor(HexColor("#BBBBBB"))
    c.setLineWidth(0.3)
    c.setDash(2, 3)
    for i in range(1, COLS):
        gx = SHEET_MARGIN_X + i * CARD_W
        c.line(gx, 0, gx, PAGE_H)
    for j in range(1, ROWS):
        gy = SHEET_MARGIN_Y + j * CARD_H
        c.line(0, gy, PAGE_W, gy)
    c.setDash()


def make_cards(data, out="thunder_boards_cards.pdf", teams=None, guides=False):
    """Build the PDF. `data` is a pandas DataFrame or a path to the CSV.
    Call this directly from a notebook (Colab/Jupyter)."""
    df = data.copy() if isinstance(data, pd.DataFrame) else pd.read_csv(data)
    df["_cur"] = df["Teams"].map(lambda s: parse_teams(s)[1])
    if teams:
        if isinstance(teams, str):
            teams = [teams]
        df = df[df["_cur"].isin([t.upper() for t in teams])]
    df = df.sort_values(["_cur", "Last Name", "First Name"]).reset_index(drop=True)

    c = canvas.Canvas(out, pagesize=letter)
    c.setTitle("Thunder Boards Lacrosse - Player Cards")
    per_page = COLS * ROWS
    for i, (_, r) in enumerate(df.iterrows()):
        slot = i % per_page
        if slot == 0 and i > 0:
            if guides:
                draw_guides(c)
            c.showPage()
        col, row = slot % COLS, slot // COLS
        x = SHEET_MARGIN_X + col * CARD_W
        y = PAGE_H - SHEET_MARGIN_Y - (row + 1) * CARD_H
        draw_card(c, x, y, r, i + 1)
    if guides:
        draw_guides(c)
    c.save()
    print(f"Wrote {len(df)} cards on {math.ceil(len(df) / per_page)} pages -> {out}")
    return out


def _in_notebook():
    try:
        from IPython import get_ipython
        return get_ipython() is not None and "IPKernelApp" in get_ipython().config
    except Exception:
        return False


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("-o", "--out", default="thunder_boards_cards.pdf")
    ap.add_argument("--team", action="append", help="only include this team (current team)")
    ap.add_argument("--guides", action="store_true", help="draw dashed cut guides")
    args, _unknown = ap.parse_known_args(argv)   # ignore extra args (e.g. Colab's -f)
    make_cards(args.csv, args.out, args.team, args.guides)


# In a notebook: if a DataFrame named `df` already exists, it is used.
# Otherwise the CSV at CSV_PATH is read.
CSV_PATH = "NLL_stats_2025-2026_8.0_withRatings_simplifiedView.csv"

if __name__ == "__main__":
    if _in_notebook():
        _existing = globals().get("df")
        make_cards(_existing if isinstance(_existing, pd.DataFrame) else CSV_PATH)
    else:
        main()
