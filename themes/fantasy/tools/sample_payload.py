# -*- coding: utf-8 -*-
"""Sample match data for testing the Fantasy theme: ESPN-shaped scoreboard answers, exactly what the
plugin's fetchers receive. The fixtures, scores and scorers are invented.

    from sample_payload import scoreboards, world, race
    scoreboards(now)  -> [(json bytes, league name, league url)]   own leagues
    world(now, n)     -> one "all soccer" answer with n matches in 30 leagues
"""
import datetime, json, random

BASE = "https://site.api.espn.com/apis/site/v2/sports/"
IDS = {}


def _id(name):
    return IDS.setdefault(name, 9000 + len(IDS))


def _team(name, short, code, side, score, form, rec=None, stats=None):
    t = {"id": str(_id(name)), "homeAway": side, "score": str(score), "form": form,
         "team": {"id": str(_id(name)), "displayName": name, "shortDisplayName": short, "abbreviation": code,
                  "logo": "https://a.espncdn.com/i/teamlogos/soccer/500/%d.png" % _id(name)}}
    if rec:
        t["records"] = [{"summary": rec}]
    if stats:
        poss, shots, target, corners, fouls = stats
        t["statistics"] = [{"name": "possessionPct", "displayValue": str(poss)}, {"name": "totalShots", "displayValue": str(shots)},
                           {"name": "shotsOnTarget", "displayValue": str(target)}, {"name": "wonCorners", "displayValue": str(corners)},
                           {"name": "foulsCommitted", "displayValue": str(fouls)}]
    return t


def _status(state, clock="", detail=None, name=None, desc=""):
    return {"clock": 0, "displayClock": clock, "period": 1,
            "type": {"state": state, "name": name or {"pre": "STATUS_SCHEDULED", "in": "STATUS_IN_PROGRESS", "post": "STATUS_FULL_TIME"}[state],
                     "completed": state == "post", "description": desc, "detail": detail or clock, "shortDetail": detail or clock}}


def _goal(team, minute, who, kind="Goal", red=False):
    return {"type": {"text": "Red Card" if red else kind}, "clock": {"displayValue": "%s'" % minute}, "team": {"id": str(_id(team))},
            "scoringPlay": not red, "redCard": red, "yellowCard": False, "penaltyKick": "Penalty" in kind, "ownGoal": False,
            "athletesInvolved": [{"shortName": who, "displayName": who}]}


def match(eid, when, home, away, status, score=(0, 0), venue=None, tv=None, details=(), odds=None, news=(), stats=(None, None), forms=("", "")):
    comp = {"id": str(eid), "date": when.strftime("%Y-%m-%dT%H:%MZ"), "competitors": [
        _team(home[0], home[1], home[2], "home", score[0], forms[0], stats=stats[0]), _team(away[0], away[1], away[2], "away", score[1], forms[1], stats=stats[1])],
        "details": list(details), "status": status}
    if venue:
        comp["venue"] = {"fullName": venue[0], "address": {"city": venue[1]}}
    if tv:
        comp["broadcasts"] = [{"names": list(tv)}]
    if odds:
        comp["odds"] = [{"homeTeamOdds": {"moneyLine": odds[0]}, "awayTeamOdds": {"moneyLine": odds[1]}, "drawOdds": {"moneyLine": odds[2]}}]
    if news:
        comp["notes"] = [{"headline": n} for n in news]
    return {"id": str(eid), "date": comp["date"], "name": "%s at %s" % (away[0], home[0]), "shortName": "%s @ %s" % (away[2], home[2]),
            "status": status, "competitions": [comp]}


T = dict((k[2], k) for k in (
    ("Liverpool", "Liverpool", "LIV"), ("Newcastle United", "Newcastle", "NEW"), ("Manchester City", "Man City", "MNC"), ("Arsenal", "Arsenal", "ARS"),
    ("Chelsea", "Chelsea", "CHE"), ("Tottenham Hotspur", "Tottenham", "TOT"), ("Aston Villa", "Aston Villa", "AVL"), ("Brighton & Hove Albion", "Brighton", "BHA"),
    ("Real Madrid", "Real Madrid", "RMA"), ("Barcelona", "Barcelona", "BAR"), ("Atlético Madrid", "Atlético", "ATM"), ("Sevilla", "Sevilla", "SEV"),
    ("Villarreal", "Villarreal", "VIL"), ("Real Betis", "Real Betis", "BET"), ("Internazionale", "Inter", "INT"), ("AC Milan", "AC Milan", "MIL"),
    ("Juventus", "Juventus", "JUV"), ("Napoli", "Napoli", "NAP"), ("AS Roma", "Roma", "ROMA"), ("Atalanta", "Atalanta", "ATA"),
    ("Al Shorta", "Al Shorta", "SHR"), ("Al Zawraa", "Al Zawraa", "ZAW"), ("Al Quwa Al Jawiya", "Al Quwa", "QWJ"), ("Al Talaba", "Al Talaba", "TAL"),
    ("Bayern Munich", "Bayern", "MUN"), ("Paris Saint-Germain", "PSG", "PSG"), ("Borussia Mönchengladbach", "M'gladbach", "BMG"), ("Wolverhampton Wanderers", "Wolves", "WOL"),
    ("Los Angeles Lakers", "Lakers", "LAL"), ("Boston Celtics", "Celtics", "BOS"), ("Golden State Warriors", "Warriors", "GS"), ("Denver Nuggets", "Nuggets", "DEN")))


def box_score(ev, home, away, stars):
    """points by quarter and the best players, as in ESPN's basketball scoreboard"""
    for t, q, st in zip(ev["competitions"][0]["competitors"], (home, away), stars):
        t["linescores"] = [{"value": float(x)} for x in q]
        t["leaders"] = [{"name": n, "abbreviation": a, "leaders": [{"displayValue": v, "athlete": {"shortName": w, "displayName": w}}]} for n, a, v, w in st]
    return ev


def board(league, lid, slug, events, sport="soccer", logo=None):
    url = "isl://sports/soccer/%s/scoreboard" % slug if slug.startswith("isl.") else BASE + "%s/%s/scoreboard" % (sport, slug)
    data = {"leagues": [{"id": str(lid), "name": league, "logos": [{"href": "https://a.espncdn.com/i/leaguelogos/%s/500/%s.png" % (sport, logo or lid)}]}], "events": events}
    return json.dumps(data).encode("utf-8"), league, url


def scoreboards(now, basketball=False):
    """now: current UTC time"""
    h = lambda x: now + datetime.timedelta(minutes=x)
    live = lambda c: _status("in", c, c)
    ft = lambda: _status("post", "90'+4'", "FT", desc="Full Time")
    pre = lambda: _status("pre", "0'", "Scheduled")
    out = [
        board("Premier League", 700, "eng.1", [
            match(1001, h(-85), T["LIV"], T["NEW"], live("67'"), (2, 1), ("Anfield", "Liverpool"), ("beIN SPORTS 1 HD",),
                  [_goal("Liverpool", 23, "M. Salah"), _goal("Newcastle United", 51, "H. Barnes"), _goal("Liverpool", 64, "M. Salah", "Penalty - Scored")],
                  stats=((58, 14, 6, 7, 9), (42, 9, 3, 3, 12)), forms=("WWDWL", "LWWDW")),
            match(1002, h(-62), T["MNC"], T["ARS"], _status("in", "45'", "HT", "STATUS_HALFTIME", "Halftime"), (0, 0), ("Etihad Stadium", "Manchester"), ("beIN SPORTS 2 HD",),
                  [_goal("Arsenal", 38, "W. Saliba", red=True)], stats=((63, 8, 2, 5, 4), (37, 3, 1, 1, 7)), forms=("WWWDW", "WDWWW")),
            match(1003, h(105), T["CHE"], T["TOT"], pre(), venue=("Stamford Bridge", "London"), tv=("beIN SPORTS 1 HD", "Sky Sports"), odds=(-120, 290, 260),
                  news=("London derby: both sides are unbeaten in their last five matches",), forms=("DWWLW", "WLDWW")),
            match(1004, h(-200), T["AVL"], T["BHA"], ft(), (3, 1), ("Villa Park", "Birmingham"), None,
                  [_goal("Aston Villa", 12, "O. Watkins"), _goal("Aston Villa", 40, "J. McGinn"), _goal("Brighton & Hove Albion", 71, "J. Pedro"), _goal("Aston Villa", 88, "O. Watkins")],
                  forms=("WDWWL", "LDWLD")),
        ]),
        board("La Liga", 740, "esp.1", [
            match(2001, h(-20), T["RMA"], T["SEV"], live("12'"), (1, 0), ("Santiago Bernabéu", "Madrid"), ("beIN SPORTS 3 HD",), [_goal("Real Madrid", 9, "V. Júnior")],
                  stats=((61, 4, 3, 2, 1), (39, 1, 0, 0, 3)), forms=("WWWWD", "LDLWW")),
            match(2002, h(25), T["BAR"], T["ATM"], pre(), venue=("Spotify Camp Nou", "Barcelona"), tv=("beIN SPORTS 1 HD",), odds=(-140, 340, 300), forms=("WWWLW", "WDWWW"),
                  news=("Top of the table: only two points separate the sides", "The home side is without two first-choice defenders")),
            match(2003, h(-230), T["VIL"], T["BET"], ft(), (1, 1), ("Estadio de la Cerámica", "Villarreal"), None,
                  [_goal("Villarreal", 33, "G. Moreno"), _goal("Real Betis", 90, "Isco")], forms=("DWLWW", "DDWWL")),
        ]),
        board("Serie A", 730, "ita.1", [
            match(3001, h(-215), T["INT"], T["JUV"], ft(), (4, 4), ("San Siro", "Milan"), None, [_goal("Internazionale", 11, "L. Martínez"), _goal("Juventus", 20, "D. Vlahovic")], forms=("WWWDW", "DDDWD")),
            match(3002, h(85), T["NAP"], T["ROMA"], pre(), venue=("Stadio Diego Armando Maradona", "Naples"), odds=(110, 260, 230), forms=("WLWWW", "LWLWD")),
            match(3003, h(130), T["ATA"], T["MIL"], _status("pre", "0'", "Postponed", "STATUS_POSTPONED", "Postponed"), venue=("Gewiss Stadium", "Bergamo"), forms=("WWWWW", "DWDLW")),
        ]),
        board("Iraq Stars League", 0, "isl.1", [
            match(4001, h(-48), T["SHR"], T["ZAW"], live("45'+2'"), (0, 1), ("Al-Shaab Stadium", "Baghdad"), ("Al Iraqiya Sports",), [_goal("Al Zawraa", 31, "M. Qasim")], forms=("WWWDW", "WLWWD")),
            match(4002, h(-190), T["QWJ"], T["TAL"], ft(), (2, 0), ("Al-Madina Stadium", "Baghdad"), None, [_goal("Al Quwa Al Jawiya", 55, "A. Hussein"), _goal("Al Quwa Al Jawiya", 79, "S. Ali")], forms=("LWWWW", "LLDWD")),
        ], logo="isl"),
    ]
    if basketball:
        out.append(board("NBA", 46, "nba", [
            box_score(match(5001, h(-70), T["LAL"], T["BOS"], _status("in", "4:32", "4th Qtr 4:32"), (104, 98), ("Crypto.com Arena", "Los Angeles"), ("beIN SPORTS NBA",)),
                      (31, 24, 29, 20), (22, 33, 25, 18), ((("points", "Pts", "31", "L. Dončić"), ("rebounds", "Reb", "11", "D. Ayton"), ("assists", "Ast", "9", "L. James")),
                                                           (("points", "Pts", "28", "J. Brown"), ("rebounds", "Reb", "8", "N. Queta"), ("assists", "Ast", "7", "D. White")))),
            match(5002, h(-230), T["GS"], T["DEN"], _status("post", "0:00", "Final", "STATUS_FINAL", "Final"), (121, 118), ("Chase Center", "San Francisco")),
        ], sport="basketball"))
    return out


def world(now, n=130, seed=5):
    """An 'All soccer' answer: many leagues in one list, every event names its own league."""
    rnd = random.Random(seed)
    leagues = [("Premier League", 700, "eng.1"), ("La Liga", 740, "esp.1"), ("Serie A", 730, "ita.1"), ("German Bundesliga", 720, "ger.1"),
               ("French Ligue 1", 710, "fra.1"), ("Dutch Eredivisie", 725, "ned.1"), ("Portuguese Primeira Liga", 715, "por.1"), ("Turkish Super Lig", 750, "tur.1"),
               ("Saudi Pro League", 2488, "ksa.1"), ("Egyptian Premier League", 5337, "egy.1"), ("MLS", 770, "usa.1"), ("Mexican Liga BBVA MX", 760, "mex.1"),
               ("Brazilian Serie A", 630, "bra.1"), ("Argentine Liga Profesional", 745, "arg.1"), ("Scottish Premiership", 735, "sco.1"), ("Belgian Pro League", 755, "bel.1"),
               ("Greek Super League", 805, "gre.1"), ("Austrian Bundesliga", 780, "aut.1"), ("Swiss Super League", 790, "sui.1"), ("Danish Superliga", 800, "den.1")]
    names = list(T.values())[:28] + [("%s %s" % (a, b), a, (a[:2] + b[0]).upper()) for a in ("Nordvik", "Costa Azul", "Ríoalto", "Ostrava", "Kalmar", "Vitória", "Santa Rosa", "Dunmore", "Zagora", "Halden")
                                     for b in ("FC", "United", "City", "Sporting")]
    events = []
    for i in range(n):
        name, lid, slug = leagues[(i * 7) % len(leagues)] if i % 3 else leagues[rnd.randrange(6)]
        a, b = rnd.sample(names, 2)
        k = rnd.random()
        start = now + datetime.timedelta(minutes=rnd.choice(range(-240, 180, 15)))
        if k < .22:
            c = "%d'" % rnd.randint(2, 89); st, sc = _status("in", c, c), (rnd.randint(0, 4), rnd.randint(0, 3))
        elif k < .55:
            st, sc, start = _status("post", "90'", "FT"), (rnd.randint(0, 4), rnd.randint(0, 3)), now - datetime.timedelta(minutes=rnd.randint(110, 400))
        else:
            st, sc, start = _status("pre", "0'", "Scheduled"), (0, 0), now + datetime.timedelta(minutes=rnd.randint(5, 170))
        ev = match(7000 + i, start, a, b, st, sc, venue=("%s Arena" % a[1], a[1]), forms=("".join(rnd.choice("WDL") for _ in range(5)), "".join(rnd.choice("WDL") for _ in range(5))))
        ev["league_name"], ev["league_url"] = name, BASE + "soccer/%s/scoreboard" % slug
        ev["l_logo_url"], ev["l_logo_id"] = "https://a.espncdn.com/i/leaguelogos/soccer/500/%d.png" % lid, "league_%d" % lid
        events.append(ev)
    return json.dumps({"leagues": [{"id": "all", "name": "All"}], "events": events}).encode("utf-8")


def race(now):
    """A Formula 1 weekend: sessions with their top drivers."""
    drivers = (("Max Verstappen", "Netherlands"), ("Lando Norris", "United Kingdom"), ("Charles Leclerc", "Monaco"), ("Lewis Hamilton", "United Kingdom"), ("Oscar Piastri", "Australia"))
    def session(sid, text, when, state):
        return {"id": sid, "date": when.strftime("%Y-%m-%dT%H:%MZ"), "type": {"abbreviation": text, "text": text}, "status": _status(state, "", text),
                "competitors": [{"id": str(50 + k), "order": k + 1, "winner": k == 0, "athlete": {"id": str(50 + k), "displayName": d, "shortName": d, "flag": {"alt": c, "href": ""}}} for k, (d, c) in enumerate(drivers)],
                "broadcasts": [{"names": ["beIN SPORTS"]}], "venue": {"fullName": "Yas Marina Circuit", "address": {"city": "Abu Dhabi"}}}
    d = datetime.timedelta
    ev = {"id": "8001", "date": now.strftime("%Y-%m-%dT%H:%MZ"), "name": "Abu Dhabi Grand Prix", "shortName": "Abu Dhabi GP", "status": _status("in", "", "Lap 23"),
          "circuit": {"fullName": "Yas Marina Circuit", "address": {"city": "Abu Dhabi", "country": "UAE"}},
          "competitions": [session("81", "FP1", now - d(hours=50), "post"), session("82", "Qualifying", now - d(hours=24), "post"), session("83", "Race", now - d(minutes=40), "in")]}
    return json.dumps({"leagues": [{"id": "2030", "name": "Formula 1", "logos": [{"href": "https://a.espncdn.com/i/leaguelogos/racing/500/f1.png"}]}], "events": [ev]}).encode("utf-8"), "Formula 1", BASE + "racing/f1/scoreboard"
