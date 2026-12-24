#!/usr/bin/env python3
"""termiball — NBA live tracker in the terminal"""

import colorsys, curses, subprocess, json, threading
from datetime import datetime

# ── config ────────────────────────────────────────────────────────────────────
ESPN_SCORE_URL   = "http://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard"
ESPN_SUMMARY_URL = "http://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={eid}"
REFRESH_SEC = 15

# ── pixel font ────────────────────────────────────────────────────────────────
PIXEL_DIGITS = {
    '0': ["███","█ █","█ █","█ █","███"],
    '1': [" ██","  █","  █","  █","  █"],
    '2': ["███","  █","███","█  ","███"],
    '3': ["███","  █","███","  █","███"],
    '4': ["█ █","█ █","███","  █","  █"],
    '5': ["███","█  ","███","  █","███"],
    '6': ["███","█  ","███","█ █","███"],
    '7': ["███","  █","  █","  █","  █"],
    '8': ["███","█ █","███","█ █","███"],
    '9': ["███","█ █","███","  █","███"],
    '-': ["   ","   ","███","   ","   "],
}

LOGO_LINES = [
    "  ████████╗███████╗██████╗ ███╗   ███╗██╗██████╗  █████╗ ██╗     ██╗       ",
    "  ╚══██╔══╝██╔════╝██╔══██╗████╗ ████║██║██╔══██╗██╔══██╗██║     ██║       ",
    "     ██║   █████╗  ██████╔╝██╔████╔██║██║██████╔╝███████║██║     ██║       ",
    "     ██║   ██╔══╝  ██╔══██╗██║╚██╔╝██║██║██╔══██╗██╔══██║██║     ██║       ",
    "     ██║   ███████╗██║  ██║██║ ╚═╝ ██║██║██████╔╝██║  ██║███████╗███████╗  ",
    "     ╚═╝   ╚══════╝╚═╝  ╚═╝╚═╝     ╚═╝╚═╝╚═════╝ ╚═╝  ╚═╝╚══════╝╚══════╝  ",
]

BALL_ART = [
    "   ███████   ",
    " ██╲     ╱██ ",
    "██  ╰───╯  ██",
    "██─────────██",
    "██  ╭───╮  ██",
    " ██╱     ╲██ ",
    "   ███████   ",
]

LABEL_MAP = {
    "MIN":"min","PTS":"pts","FG":"fg","3PT":"3p","FT":"ft",
    "REB":"reb","AST":"ast","TO":"to","STL":"stl","BLK":"blk","PF":"pf","+/-":"pm",
}

COLS = [
    ("NAME","name",20),("POS","pos",3),("MIN","min",5),("PTS","pts",4),
    ("REB","reb",4),("AST","ast",4),("STL","stl",4),("BLK","blk",4),
    ("TO","to",3),("FG","fg",6),("3PT","3p",5),("FT","ft",5),
    ("PF","pf",3),("+/-","pm",4),
]

# ── team colors (primary, secondary) keyed by ESPN abbreviation ───────────────
TEAM_COLORS = {
    "BOS": ("#007A33","#BA9653"), "BKN": ("#000000","#FFFFFF"), "NY":   ("#006BB6","#F58426"),
    "PHI": ("#006BB6","#ED174C"), "TOR": ("#CE1141","#000000"), "CHI":  ("#CE1141","#000000"),
    "CLE": ("#860038","#FDBB30"), "DET": ("#C8102E","#1D42BA"), "IND":  ("#002D62","#FDBB30"),
    "MIL": ("#00471B","#EEE1C6"), "ATL": ("#E03A3E","#C1D32F"), "CHA":  ("#1D1160","#00788C"),
    "MIA": ("#98002E","#F9A01B"), "ORL": ("#0077C0","#C4CED4"), "WSH":  ("#002B5C","#E31837"),
    "DEN": ("#0E2240","#FEC524"), "MIN": ("#0C2340","#236192"), "OKC":  ("#007AC1","#EF3B24"),
    "POR": ("#E03A3E","#000000"), "UTAH":("#002B5C","#00471B"), "GS":   ("#1D428A","#FFC72C"),
    "LAC": ("#C8102E","#1D428A"), "LAL": ("#552583","#FDB927"), "PHX":  ("#1D1160","#E56020"),
    "SAC": ("#5A2D81","#63727A"), "DAL": ("#00538C","#002B5E"), "HOU":  ("#CE1141","#000000"),
    "MEM": ("#5D76A9","#12173F"), "NO":  ("#0C2340","#C8102E"), "SA":   ("#C4CED4","#000000"),
}
MIN_CONTRAST = 4.5   # lowest contrast allowed between text and the background
MIN_TEAM_GAP = 110   # how different the two teams have to look from each other

# ── shared live state ─────────────────────────────────────────────────────────
LOCK = threading.Lock()
DEFAULTS = {
    "home_name":"", "away_name":"", "home_abbr":"", "away_abbr":"",
    "home_score":0,  "away_score":0,  "home_qs":[],   "away_qs":[],
    "home_players":[], "away_players":[], "home_team_stats":{}, "away_team_stats":{},
    "plays":[], "period":0, "clock":"--:--",
    "status":"Scheduled", "status_type":"scheduled",
    "game_title":"", "game_detail":"", "updated":"Never", "error":None,
}
LIVE = dict(DEFAULTS)

# ── curses color pair indices ─────────────────────────────────────────────────
C_HEADER=1; C_HOME=2; C_AWAY=3; C_WARN=4; C_NORMAL=5; C_DIM=6; C_LIVE=7
C_LOGO=8; C_ACCENT=9

# ── curses helpers ────────────────────────────────────────────────────────────
def sadd(win, y, x, text, attr=0):
    h, w = win.getmaxyx()
    if y < 0 or y >= h or x < 0: return
    avail = w - x - 1
    if avail <= 0: return
    try: win.addstr(y, x, str(text)[:avail], attr)
    except curses.error: pass

def hl(win, y, char=None):
    h, w = win.getmaxyx()
    if char is None: char = curses.ACS_HLINE
    if 0 <= y < h:
        try: win.hline(y, 0, char, w-1)
        except curses.error: pass

# ── color setup ───────────────────────────────────────────────────────────────
def _parse_hex(h):
    h = (h or "").lstrip("#")
    if len(h) != 6: return None
    return int(h[0:2],16), int(h[2:4],16), int(h[4:6],16)

def _luminance(rgb):
    r,g,b = (c/12.92 if c <= 0.03928 else ((c+0.055)/1.055)**2.4 for c in (v/255 for v in rgb))
    return 0.2126*r + 0.7152*g + 0.0722*b

def _contrast(rgb):
    # against #0C0C0C, the background Windows Terminal uses
    return (_luminance(rgb)+0.05) / (_luminance((12,12,12))+0.05)

def _readable(rgb):
    """Brighten a color a little at a time until it's easy to read on black."""
    h, l, s = colorsys.rgb_to_hls(*(c/255 for c in rgb))
    while _contrast(rgb) < MIN_CONTRAST and l < 1:
        l   = min(1, l + 0.01)
        rgb = tuple(round(c*255) for c in colorsys.hls_to_rgb(h, l, s))
    return rgb

def _color_gap(a, b):
    # weighted distance, closer to how different two colors look
    rm = (a[0]+b[0]) / 2
    dr, dg, db = (x-y for x,y in zip(a,b))
    return ((2+rm/256)*dr*dr + 4*dg*dg + (2+(255-rm)/256)*db*db) ** 0.5

def _team_options(abbr, espn_hex, espn_alt):
    """Readable colors for a team, best one first."""
    main, alt = (_parse_hex(c) for c in TEAM_COLORS.get(abbr, (espn_hex, espn_alt)))
    opts = [c for c in (main, alt) if c]
    # primary is too dark to recognize once brightened, so lead with the secondary
    if main and alt and _contrast(main) < 1.8 <= _contrast(alt):
        opts.reverse()
    # near black has no real color left to brighten
    return [_readable(c) for c in opts if max(c) > 40] + [(255,255,255)]

def pick_team_colors(home, away):
    """Each arg is (abbr, espn color, espn alt color). Never returns two colors that look alike."""
    home_rgb  = _team_options(*home)[0]
    away_opts = _team_options(*away) + [(255,199,44)]
    away_rgb  = next((c for c in away_opts if _color_gap(c, home_rgb) >= MIN_TEAM_GAP), away_opts[0])
    return home_rgb, away_rgb

def _nearest_256(rgb):
    """Closest color in the standard 256 color palette."""
    steps = (0,95,135,175,215,255)
    cube  = [(16+36*r+6*g+b, (steps[r],steps[g],steps[b])) for r in range(6) for g in range(6) for b in range(6)]
    grays = [(232+i, (8+10*i,)*3) for i in range(24)]
    return min(cube+grays, key=lambda c: _color_gap(c[1], rgb))[0]

def set_team_colors(home, away):
    if curses.COLORS < 256: return
    for pair, rgb in zip((C_HOME, C_AWAY), pick_team_colors(home, away)):
        idx = _nearest_256(rgb)
        # exact color where the terminal allows it, closest match where it doesn't
        if curses.can_change_color():
            try: curses.init_color(idx, *(c*1000//255 for c in rgb))
            except curses.error: pass
        curses.init_pair(pair, idx, curses.COLOR_BLACK)

def init_colors():
    curses.start_color()
    bg  = curses.COLOR_BLACK
    dim = 248 if curses.COLORS >= 256 else curses.COLOR_WHITE
    # don't use A_BOLD with C_HEADER, C_HOME or C_AWAY, some terminals swap the color when it's bold
    curses.init_pair(C_HEADER, curses.COLOR_BLACK,   curses.COLOR_WHITE)
    curses.init_pair(C_HOME,   curses.COLOR_CYAN,    bg)
    curses.init_pair(C_AWAY,   curses.COLOR_MAGENTA, bg)
    curses.init_pair(C_WARN,   curses.COLOR_RED,     bg)
    curses.init_pair(C_NORMAL, curses.COLOR_WHITE,   bg)
    curses.init_pair(C_DIM,    dim,                  bg)
    curses.init_pair(C_LIVE,   curses.COLOR_GREEN,   bg)
    curses.init_pair(C_LOGO,   curses.COLOR_YELLOW,  bg)
    curses.init_pair(C_ACCENT, curses.COLOR_YELLOW,  bg)

# ── pixel font renderer ───────────────────────────────────────────────────────
def pixel_number(num_str):
    rows = ["","","","",""]
    for ch in num_str:
        g = PIXEL_DIGITS.get(ch, PIXEL_DIGITS['-'])
        for i in range(5): rows[i] += g[i] + " "
    return rows

# ── network ───────────────────────────────────────────────────────────────────
def curl_get(url):
    r = subprocess.run(["curl","-s","--max-time","10",url], capture_output=True, text=True)
    if r.returncode != 0 or not r.stdout.strip():
        raise RuntimeError(f"curl failed rc={r.returncode}")
    return json.loads(r.stdout)

# ── ESPN data parsing ─────────────────────────────────────────────────────────
def parse_players(team_box):
    players = []
    for block in team_box.get("statistics",[]):
        labels = block.get("names",[])
        for entry in block.get("athletes",[]):
            if entry.get("didNotPlay",False): continue
            if not any(v not in ("0","-","0-0","0:00","") for v in entry.get("stats",[])): continue
            athlete = entry.get("athlete",{})
            stat    = {LABEL_MAP.get(l,l.lower()):v for l,v in zip(labels, entry.get("stats",[]))}
            pos_raw = athlete.get("position",{})
            players.append({
                "name":     athlete.get("displayName","?"),
                "pos":      pos_raw.get("abbreviation","-") if isinstance(pos_raw,dict) else str(pos_raw),
                "starter":  entry.get("starter",False),
                "on_court": entry.get("active",False),
                **{k: stat.get(k,"-") for k in ["min","pts","reb","ast","stl","blk","to","fg","3p","ft","pf","pm"]},
            })
    players.sort(key=lambda p:(not p["starter"],-(int(p["pts"]) if str(p["pts"]).lstrip("-").isdigit() else 0)))
    return players

def parse_team_stats(summary, home_abbr):
    hts, ats = {}, {}
    for team in summary.get("boxscore",{}).get("teams",[]):
        abbr  = team.get("team",{}).get("abbreviation","")
        stats = {s["name"]: s.get("displayValue","-") for s in team.get("statistics",[])}
        if abbr == home_abbr: hts = stats
        else: ats = stats
    return hts, ats

def parse_plays(summary):
    plays = []
    for play in summary.get("plays",[])[-40:]:
        text = play.get("text","").strip()
        if not text: continue
        while text and text[0].islower():
            text = text[1:].lstrip()
        if not text: continue
        period = play.get("period",{}).get("number","")
        clock  = str(play.get("clock",{}).get("displayValue",""))
        hs, as_ = play.get("homeScore",""), play.get("awayScore","")
        score   = f" [{as_}-{hs}]" if hs != "" else ""
        qlbl    = f"Q{period} {clock}" if period else ""
        plays.append(f"{qlbl:<11}{text}{score}")
    plays.reverse()
    return plays

def fetch_games():
    games = []
    for e in curl_get(ESPN_SCORE_URL).get("events",[]):
        c    = e["competitions"][0]
        home = next((t for t in c["competitors"] if t["homeAway"]=="home"), c["competitors"][0])
        away = next((t for t in c["competitors"] if t["homeAway"]=="away"), c["competitors"][1])
        st   = e["status"]
        games.append({
            "id": e["id"], "name": e.get("name",""),
            "home_name":      home["team"]["displayName"],
            "away_name":      away["team"]["displayName"],
            "home_abbr":      home["team"]["abbreviation"],
            "away_abbr":      away["team"]["abbreviation"],
            "home_score":     home.get("score",""),
            "away_score":     away.get("score",""),
            "home_color":     home["team"].get("color",""),
            "home_alt_color": home["team"].get("alternateColor",""),
            "away_color":     away["team"].get("color",""),
            "away_alt_color": away["team"].get("alternateColor",""),
            "status_type":    st["type"]["state"],
            "detail":         st["type"].get("shortDetail", st["type"]["description"]),
        })
    return games

# ── background poll thread ────────────────────────────────────────────────────
def poll(event_id, stop):
    while not stop.is_set():
        try:
            event = comp = None
            for e in curl_get(ESPN_SCORE_URL).get("events",[]):
                if e["id"] == event_id:
                    event, comp = e, e["competitions"][0]
                    break
            if event is None or comp is None:
                with LOCK:
                    if stop.is_set(): return
                    LIVE["error"]   = "Game not found in today's schedule."
                    LIVE["updated"] = datetime.now().strftime("%H:%M:%S")
                stop.wait(REFRESH_SEC); continue

            summary = curl_get(ESPN_SUMMARY_URL.format(eid=event_id))
            with LOCK:
                # user may have gone back while this was loading
                if stop.is_set(): return
                LIVE["error"]   = None
                LIVE["updated"] = datetime.now().strftime("%H:%M:%S")
                st = event["status"]
                LIVE["status_type"] = st["type"]["state"]
                LIVE["status"]      = st["type"]["description"]
                LIVE["period"]      = st.get("period",0)
                LIVE["clock"]       = st.get("displayClock","--:--")
                LIVE["game_detail"] = st["type"].get("shortDetail","")
                LIVE["game_title"]  = event.get("name","")
                home = next(c for c in comp["competitors"] if c["homeAway"]=="home")
                away = next(c for c in comp["competitors"] if c["homeAway"]=="away")
                LIVE["home_name"]  = home["team"]["displayName"]
                LIVE["away_name"]  = away["team"]["displayName"]
                LIVE["home_abbr"]  = home["team"]["abbreviation"]
                LIVE["away_abbr"]  = away["team"]["abbreviation"]
                LIVE["home_score"] = int(home.get("score") or 0)
                LIVE["away_score"] = int(away.get("score") or 0)
                LIVE["home_qs"]    = [int(l["value"]) for l in home.get("linescores",[])]
                LIVE["away_qs"]    = [int(l["value"]) for l in away.get("linescores",[])]
                for tb in summary.get("boxscore",{}).get("players",[]):
                    abbr   = tb.get("team",{}).get("abbreviation","")
                    parsed = parse_players(tb)
                    if abbr == LIVE["home_abbr"]: LIVE["home_players"] = parsed
                    else:                          LIVE["away_players"] = parsed
                hts, ats = parse_team_stats(summary, LIVE["home_abbr"])
                LIVE["home_team_stats"] = hts
                LIVE["away_team_stats"] = ats
                LIVE["plays"]           = parse_plays(summary)
        except Exception as e:
            with LOCK:
                if stop.is_set(): return
                LIVE["error"]   = str(e)[:80]
                LIVE["updated"] = datetime.now().strftime("%H:%M:%S")
        stop.wait(REFRESH_SEC)

# ── box score table ───────────────────────────────────────────────────────────
def fmt_row(p, header=False):
    parts = []
    for hdr, key, w in COLS:
        val = hdr if header else str(p.get(key,"-"))
        parts.append(val[:w].ljust(w) if key=="name" else val[:w].rjust(w))
    return "  ".join(parts)

def draw_box(scr, players, color, abbr, score, ts, row):
    h, _ = scr.getmaxyx()
    fg,tp,ft,reb,ast,to_,pip = (ts.get(k,"-") for k in
        ["fieldGoalPct","threePointFieldGoalPct","freeThrowPct",
         "totalRebounds","assists","turnovers","pointsInPaint"])
    sadd(scr, row, 2,
         f"{abbr}  {score} PTS  │  FG%:{fg}  3P%:{tp}  FT%:{ft}  REB:{reb}  AST:{ast}  TO:{to_}  Paint:{pip}",
         curses.color_pair(color))
    row += 1; hl(scr, row); row += 1
    sadd(scr, row, 5, fmt_row(None, header=True), curses.color_pair(C_DIM)|curses.A_BOLD)
    row += 1; hl(scr, row); row += 1
    bench_shown = False
    for p in players:
        if row >= h-2: break
        if not p["starter"] and not bench_shown:
            sadd(scr, row, 2, "── BENCH " + "─"*60, curses.color_pair(C_DIM))
            row += 1; bench_shown = True
        if p["on_court"]:
            sadd(scr, row, 2, "*", curses.color_pair(C_LIVE)|curses.A_BOLD)
        sadd(scr, row, 5, fmt_row(p), curses.color_pair(color))
        row += 1

# ── splash / game picker ──────────────────────────────────────────────────────
def _exit_msg(scr, msg):
    h, _ = scr.getmaxyx()
    scr.erase()
    sadd(scr, h//2,   2, msg,                     curses.color_pair(C_WARN))
    sadd(scr, h//2+1, 2, "Press any key to exit.", curses.color_pair(C_DIM))
    scr.refresh(); scr.getch()

def draw_logo(scr, start_row):
    h, w = scr.getmaxyx()
    for i, line in enumerate(LOGO_LINES):
        sadd(scr, start_row+i, max(0,(w-len(line))//2), line, curses.color_pair(C_LOGO)|curses.A_BOLD)
    ball_x = min(w-16, w-14)
    if ball_x > 0:
        for i, line in enumerate(BALL_ART):
            sadd(scr, start_row+i, ball_x, line, curses.color_pair(C_ACCENT))

def pick_game(scr, last_id=None):
    init_colors()
    # always a dark background, so light themes don't end up with white on white
    scr.bkgd(" ", curses.color_pair(C_NORMAL))
    curses.curs_set(0); curses.noecho(); scr.timeout(-1)
    h, w = scr.getmaxyx()
    scr.clear()
    draw_logo(scr, 2)
    loading = "  Fetching today's games..."
    sadd(scr, 10, (w-len(loading))//2, loading, curses.color_pair(C_DIM))
    sadd(scr, 11, (w-10)//2, "Loading...", curses.color_pair(C_ACCENT))
    scr.refresh()

    try: games = fetch_games()
    except Exception as e:
        _exit_msg(scr, f"Error fetching schedule: {e}"); return None
    if not games:
        _exit_msg(scr, "No NBA games scheduled today."); return None

    sel = next((i for i, g in enumerate(games) if g["id"] == last_id), 0)
    while True:
        scr.erase(); h, w = scr.getmaxyx()
        draw_logo(scr, 1)
        logo_end = 1 + len(LOGO_LINES)
        subtitle = "  NBA LIVE TRACKER  ·  Select a Game  "
        hint     = "↑/↓  j/k  navigate    ENTER  select    Q  quit"
        sadd(scr, logo_end+1, (w-len(subtitle))//2, subtitle, curses.color_pair(C_HEADER))
        sadd(scr, logo_end+2, (w-len(hint))//2,     hint,     curses.color_pair(C_DIM))
        hl(scr, logo_end+3)

        for i, g in enumerate(games):
            row = logo_end + 4 + i*2
            if row >= h-2: break
            stype = g["status_type"]
            if   "in"   in stype: slbl, scol = f"[LIVE]  {g['away_score']}-{g['home_score']}", C_LIVE
            elif "post" in stype: slbl, scol = f"  FINAL  {g['away_score']}-{g['home_score']}", C_DIM
            else:                  slbl, scol = f"  {g['detail']}", C_NORMAL
            matchup = f"{g['away_abbr']}  @  {g['home_abbr']}   {g['away_name']} at {g['home_name']}"
            if i == sel:
                sadd(scr, row, 2, ">", curses.color_pair(C_ACCENT)|curses.A_BOLD)
                sadd(scr, row, 4, matchup, curses.color_pair(C_HEADER))
            else:
                sadd(scr, row, 4, matchup, curses.color_pair(C_NORMAL))
            sadd(scr, row, 4+len(matchup)+3, slbl,
                 curses.color_pair(scol)|(curses.A_BOLD if "in" in stype else 0))

        scr.refresh()
        key = scr.getch()
        if   key in (curses.KEY_UP,   ord("k")) and sel > 0:            sel -= 1
        elif key in (curses.KEY_DOWN, ord("j")) and sel < len(games)-1: sel += 1
        elif key in (curses.KEY_ENTER, 10, 13):  return games[sel]
        elif key in (ord("q"), ord("Q")):         return None

# ── scoreboard ────────────────────────────────────────────────────────────────
def draw_scoreboard(scr, s, status_str):
    h, w  = scr.getmaxyx()
    mid   = w // 2
    row   = 2

    home_name = s["home_name"].upper()
    away_name = s["away_name"].upper()
    home_rows = [r[:-1] for r in pixel_number(str(s["home_score"]))]
    away_rows = [r[:-1] for r in pixel_number(str(s["away_score"]))]

    # both sides sit the same distance from the middle, with room for the status
    side   = max(len(home_name), len(away_name), len(home_rows[0]), len(away_rows[0]))
    offset = (len(status_str)+1)//2 + 3 + side//2
    def centered(y, cx, text, attr): sadd(scr, y, max(0, cx - len(text)//2), text, attr)

    for cx, name, rows, pair in ((mid-offset, home_name, home_rows, C_HOME),
                                 (mid+offset, away_name, away_rows, C_AWAY)):
        centered(row, cx, name, curses.color_pair(pair))
        for i, line in enumerate(rows):
            centered(row+2+i, cx, line, curses.color_pair(pair))
    centered(row+4, mid, status_str, curses.color_pair(C_ACCENT)|curses.A_BOLD)
    row += 8

    hqs, aqs = s["home_qs"], s["away_qs"]
    num_q    = max(len(hqs), len(aqs), 4)
    def qlabel(i): return f"OT{i-3}" if i >= 4 else f"Q{i+1}"
    parts  = [f"{qlabel(i)}: {hqs[i] if i<len(hqs) else '-'}-{aqs[i] if i<len(aqs) else '-'}" for i in range(num_q)]
    q_line = "   ".join(parts)
    centered(row, mid, q_line, curses.color_pair(C_DIM))
    return row + 2

# ── main draw loop ────────────────────────────────────────────────────────────
def draw(scr, tab):
    scr.erase(); h, w = scr.getmaxyx()
    with LOCK:
        s     = dict(LIVE)
        hp    = list(s["home_players"]); ap  = list(s["away_players"])
        plays = list(s["plays"])
        hts   = dict(s["home_team_stats"]); ats = dict(s["away_team_stats"])

    stype, period = s["status_type"], s["period"]
    if   "half" in s["status"].lower():                     status_str = "HALFTIME"
    elif "in"   in stype:                                   status_str = f"LIVE  {'Q'+str(period) if period<=4 else 'OT'+str(period-4)}  {s['clock']}"
    elif "post" in stype or "final" in s["status"].lower(): status_str = "FINAL"
    else:                                                    status_str = s["game_detail"] or s["status"].upper()

    title = s["game_title"].upper() or "NBA LIVE TRACKER"
    sadd(scr, 0, 0, f"  {title}  │  Updated: {s['updated']}  ".ljust(w),
         curses.color_pair(C_HEADER))

    row = draw_scoreboard(scr, s, status_str)
    hl(scr, row); row += 1

    tabs = [f" 1  {s['home_abbr']} Box Score ", f" 2  {s['away_abbr']} Box Score ", " 3  Play Feed "]
    tx = 2
    for i, t in enumerate(tabs):
        sadd(scr, row, tx, t, curses.color_pair(C_HEADER if i==tab else C_DIM))
        tx += len(t) + 2
    row += 1; hl(scr, row); row += 1

    if tab == 0:
        if hp: draw_box(scr, hp, C_HOME, s["home_abbr"], s["home_score"], hts, row)
        else:  sadd(scr, row, 2, "Waiting for box score...", curses.color_pair(C_DIM))
    elif tab == 1:
        if ap: draw_box(scr, ap, C_AWAY, s["away_abbr"], s["away_score"], ats, row)
        else:  sadd(scr, row, 2, "Waiting for box score...", curses.color_pair(C_DIM))
    elif tab == 2:
        sadd(scr, row, 2, "Recent Plays  (newest first)", curses.color_pair(C_NORMAL)|curses.A_UNDERLINE)
        row += 2
        for play in plays:
            if row >= h-2: break
            scoring = "[" in play
            sadd(scr, row, 2, play.ljust(w-4),
                 curses.color_pair(C_NORMAL if scoring else C_DIM)|(curses.A_BOLD if scoring else 0))
            row += 1
        if not plays:
            sadd(scr, row, 2, "Play-by-play will appear once the game starts.", curses.color_pair(C_DIM))

    if s["error"]:
        sadd(scr, h-2, 2, f"[!] {s['error']}", curses.color_pair(C_WARN))
    else:
        sadd(scr, h-1, 0,
             f"  1 {s['home_abbr']} Box   2 {s['away_abbr']} Box   3 Play Feed   │  * on court   │  refresh {REFRESH_SEC}s   │  B all games   │  Q quit  ".ljust(w),
             curses.color_pair(C_DIM))
    scr.refresh()

# ── entry point ───────────────────────────────────────────────────────────────
def watch_game(scr, game):
    """Show one game. Returns True to go back to the list, False to quit."""
    with LOCK:
        LIVE.clear(); LIVE.update(DEFAULTS)
        for k in ("home_name","away_name","home_abbr","away_abbr"):
            LIVE[k] = game[k]
        LIVE["game_title"] = game["name"]
    set_team_colors((game["home_abbr"], game["home_color"], game["home_alt_color"]),
                    (game["away_abbr"], game["away_color"], game["away_alt_color"]))
    scr.timeout(1000)
    stop = threading.Event()
    threading.Thread(target=poll, args=(game["id"], stop), daemon=True).start()
    tab = 0
    try:
        while True:
            draw(scr, tab)
            key = scr.getch()
            if   key in (ord("q"), ord("Q")): return False
            elif key in (ord("b"), ord("B"), curses.KEY_BACKSPACE, 8, 127): return True
            elif key == ord("1"): tab = 0
            elif key == ord("2"): tab = 1
            elif key == ord("3"): tab = 2
    finally:
        stop.set()

def main(scr):
    last_id = None
    while True:
        game = pick_game(scr, last_id)
        if game is None: return
        last_id = game["id"]
        if not watch_game(scr, game): return

if __name__ == "__main__":
    curses.wrapper(main)