# -*- coding: utf-8 -*-
"""Fantasy theme: what is written on the ball.

Nothing here fetches or parses match data. The plugin's main screen already builds one row
per match (refresh_ui -> entry tuple) and one snapshot per event (build_match_snapshot);
this file only turns those into cards, in the plugin's own order:

    entry[0] status     LIVE / FIN / SCH / CD|<minutes> / PPD / CAN / SUSP
    entry[2], [4]       team names (with a star for favourite teams)
    entry[5]            kick-off time or match clock      entry[8], [9], [14]  logo files
    entry[10], [11]     goals                             entry[15], [16]      red cards
    entry[17] - [24]    possession, shots, corners        entry[25], [26]      form
    entry[27], [28]     win chances                       entry[30]            side that just scored
    entry[32]           goals, cards, venue, TV and news of the match
"""
from __future__ import absolute_import, unicode_literals
import re
from . import globe
from .strings import tr
import sys
if sys.version_info[0] < 3:
    from ...dreamos import *            # DreamOS (Python 2.7): see dreamos.py

STAR = u"\u2605"
STATE_GROUP = {"live": "LIVE", "done": "FINISHED", "soon": "UPCOMING"}

# status texts on the side cards, by state
COLOURS = {"live": 0xFF7A92, "break": 0xFFC04A, "done": 0xAEBEE6, "soon": 0x79D8FF, "off": 0xFFA24A, "goal": 0xFFD75A, "menu": 0xC79BFF}


class Card(object):
    """One hexagon: a match, a racing row, or one of the two doors (Fans Zone, Global Soccer)."""
    __slots__ = ("row", "mid", "entry", "kind", "group", "title", "logo", "race_logo")

    def __init__(self, row, mid, entry, kind, group, title, logo=None, race_logo=None):
        self.row, self.mid, self.entry, self.kind = row, mid, entry, kind
        self.group, self.title, self.logo = group, title, logo      # what the signpost says about its row
        self.race_logo = race_logo

    def same(self, other):
        return other is not None and self.mid == other.mid and self.kind == other.kind


def state_of(status):
    if status == "LIVE":
        return "live"
    if status in ("FIN", "ONGOING"):
        return "done"
    if status in ("PPD", "CAN", "SUSP", "SUS"):
        return "off"
    return "soon"


def crowd(snap):
    """True for events with more than two sides (golf, cycling ...): shown like a race."""
    try:
        return len(snap["raw_event"]["competitions"][0]["competitors"]) > 2
    except (KeyError, IndexError, TypeError):
        return False


def build(P, rows, ids, nav_ids, snaps):
    """Cards from the hidden list. Matches first, then the doors, so that on the round ball
    the doors sit just left of the first match. Returns (cards, first card of every row)."""
    cards, doors, info = [], [], []
    race_logo = None
    league = None                         # (key, title, logo) of the current league strip
    favourites = True
    for i, row in enumerate(rows):
        try:
            e, mid = row[0], ids[i]
        except (IndexError, TypeError, KeyError):
            continue
        if not isinstance(e, (tuple, list)) or not e:
            continue
        status = e[0]
        if mid in nav_ids:
            back = mid == "__nav_return_main__"
            doors = [Card(i, mid, e, "global", "~doors", tr(P, "MORE")), Card(i, mid, e, "fans", "~doors", tr(P, "MORE"))]
            doors[0].title = tr(P, "Return to My Leagues") if back else tr(P, "Global Soccer Today")
        elif mid == "__info__" or status == "INFO":
            info.append(Card(i, mid, e, "info", "~info", u""))
        elif status == "LEAGUE_HEADER":
            league = (mid, e[2], e[14] if len(e) > 14 else None)
        elif status in ("SES", "DRV"):
            if status == "SES":
                league = (mid, e[2], None)
            cards.append(Card(i, mid, e, "session" if status == "SES" else "driver", league[0] if league else mid,
                              league[1] if league else u"", None, race_logo))
        else:
            race = len(e) > 33                # RacingListEntry rows carry their index at the end
            if race:
                league, race_logo = (mid, e[2], e[14]), e[14]
            race = race or crowd(snaps.get(str(mid)))
            if league:
                group, title, logo = league
            else:
                fav = STAR in (u"%s%s" % (e[2], e[4]))
                favourites = favourites and fav
                key = "FAVOURITES" if favourites else STATE_GROUP.get(state_of(status), "UPCOMING")
                group, title, logo = key, tr(P, key), None
            cards.append(Card(i, mid, e, "race" if race else "match", group, title, logo, race_logo))
    cards = (cards or info) + doors
    return cards, globe.make_rows([c.group for c in cards], whole=set(c.group for c in cards if c.kind != "match"))


def message(text):
    """A card that only says something (nothing loaded yet)."""
    return Card(0, "__info__", ("INFO", "", text), "info", "~info", u"")


class Face(object):
    """Texts and pictures of a card."""

    def __init__(self):
        self.state = "soon"               # light and pill colour
        self.pill = u""                   # status: 67', HT, FT, in 45 min
        self.score = u""                  # score or kick-off time
        self.score_size = 60
        self.foot = u""                   # small line at the bottom of the front card
        self.home = self.away = u""       # short names
        self.home_logo = self.away_logo = None
        self.fav = 0                      # favourite teams: 1 home, 2 away, 3 both
        self.lead = 0                     # 1 home leads, 2 away leads (the other side is dimmed)
        self.fit = self.width = 0         # font size and box of the big text while the ball rolls (px)


# clubs of the Arabic source (Egyptian league) whose English name is too long for a card
SHORT = {
    "Ceramica Cleopatra": "Ceramica", "National Bank of Egypt": "Bank Ahly", "Tala'ea El Gaish": "El Gaish",
    "Ghazl El Mahalla": "Ghazl", "Baladiyat El Mahalla": "Baladiyat", "Haras El Hodoud": "El Hodoud",
    "Arab Contractors": "Mokawloon", "Modern Sport": "Modern", "Asyut Petroleum": "Asyut Petrol",
    "Abu Qir Fertilizers": "Abu Qir", "Misr El Makkasa": "Makkasa", "Eastern Company": "Eastern Co",
    "El Sekka El Hadid": "El Sekka", "Gomhoriat Shebin": "Shebin", "Al Nasr Lel Taa'den": "Al Nasr T.",
    "Telephonat Beni Suef": "Telephonat", "Kafr El Sheikh": "Kafr Sheikh", "Sporting Alexandria": "Sporting",
    "El Entag El Harby": "El Entag", "El Raja Marsa Matruh": "El Raja", "Aluminium Nag Hammadi": "Aluminium",
    "Montakhab El Suez": "Suez", "Kahrabaa Ismailia": "Kahrabaa", "El Merreikh Port Said": "El Merreikh",
}


def short_name(P, snap, side):
    """LIV, RMA ... - or the Arabic name when the plugin is in Arabic."""
    full = snap.get(side + "_name") or u""
    if P.PLUGIN_LANGUAGE == "ar":
        shown = snap.get(side + "_name_disp") or full
        if P._has_arabic(shown):
            return shown
    elif P._has_arabic(full):                     # Arabic source: no codes, and three Arabic letters say nothing
        shown = snap.get(side + "_name_disp") or full
        return SHORT.get(shown, shown)            # an unknown club keeps its whole Arabic name
    code = u"%s" % (snap.get(side + "_abbrev") or u"")
    if code:
        return code[:4].upper()
    if snap.get("sport_type") in (P.SPORT_TYPE_TENNIS, P.SPORT_TYPE_COMBAT):
        return full.split(u" ")[-1][:11]
    words = [w for w in re.split(r"[\s\-.]+", snap.get(side + "_name_short") or full) if w]
    if len(words) >= 3:
        return u"".join(w[0] for w in words[:3]).upper()
    return (words[0][:3] if words else u"?").upper()


def is_soccer(snap):
    url = snap.get("league_url") or ""
    return "soccer" in url or url.startswith(("epl://", "isl://"))


def tv_of(event):
    """'beIN SPORTS 1 HD, Sky Sports' from the event, or ''."""
    names = []
    try:
        for b in event.get("competitions", [{}])[0].get("broadcasts") or []:
            names += b.get("names") or [x for x in ((b.get("media") or {}).get("shortName"),) if x]
    except (AttributeError, IndexError, TypeError):
        pass
    return u", ".join(u"%s" % n for n in names[:2])


def periods(P, event):
    """Points by quarter / period of basketball, American football and ice hockey, in the shape of
    wc_match_stats(): [(caption, home, away, home bar, away bar)], the last four."""
    out = []
    try:
        url = event.get("league_url") or ""
        letter = u"P" if "hockey" in url else (u"Q" if "basketball" in url or "football/" in url else u"")
        teams = event["competitions"][0]["competitors"]
        home = next(t for t in teams if t.get("homeAway") == "home")
        away = next(t for t in teams if t.get("homeAway") == "away")
        lines = list(zip(home.get("linescores") or [], away.get("linescores") or []))
        regular = 3 if letter == u"P" else 4
        for i, (a, b) in enumerate(lines if letter else []):
            ha, aw = [int(float(x.get("value", x.get("displayValue", 0)) or 0)) for x in (a, b)]
            top = float(max(ha, aw, 1))
            out.append((u"%s%d" % (letter, i + 1) if i < regular else u"OT", str(ha), str(aw), ha / top, aw / top))
    except (KeyError, IndexError, StopIteration, TypeError, ValueError, AttributeError):
        pass
    return out[-4:]


def leaders(event, side):
    """['L. James  28 Pts', ...]: the best players of one side ('home' / 'away') in those sports."""
    out = []
    try:
        team = next(t for t in event["competitions"][0]["competitors"] if t.get("homeAway") == side)
        for cat in (team.get("leaders") or [])[:3]:
            best = (cat.get("leaders") or [{}])[0]
            name = (best.get("athlete") or {}).get("shortName") or (best.get("athlete") or {}).get("displayName")
            if name and cat.get("name") != "rating":
                out.append(u"%s  %s %s" % (name, best.get("displayValue") or u"", cat.get("abbreviation") or cat.get("shortDisplayName") or u""))
    except (KeyError, IndexError, StopIteration, TypeError, AttributeError):
        pass
    return out


def last_goal(km):
    """'51' H. Barnes' from the match's key moments, or ''."""
    out = u""
    for it in (km if isinstance(km, (list, tuple)) else []):
        if isinstance(it, (list, tuple)) and len(it) > 2 and it[0] == "goal":
            out = (u"%s' %s" % (it[1], it[2]) if it[1] else u"%s" % it[2]).strip()
    return out


def event_of(P, monitor, mid):
    ev = monitor.event_map.get(mid)
    if ev is None:
        ev = next((x for x in (monitor.cached_events or []) if str(x.get("id", "")) == str(mid)), None)
    return ev


def match_face(P, screen, card):
    f = Face()
    e = card.entry
    mon = screen.monitor
    snap = mon.match_snapshots.get(str(card.mid)) or {}
    status = e[0]
    f.state = state_of(status)
    f.home, f.away = short_name(P, snap, "h"), short_name(P, snap, "a")
    f.fav = (1 if STAR in u"%s" % e[2] else 0) | (2 if STAR in u"%s" % e[4] else 0)
    # logos that arrived after the row was built are used too (and missing ones are fetched)
    f.home_logo = e[8] or screen.get_logo_path(snap.get("h_logo_url"), snap.get("h_logo_id"))
    f.away_logo = e[9] or screen.get_logo_path(snap.get("a_logo_url"), snap.get("a_logo_id"))
    goals = P._wc_scores(e)
    clock = (u"%s" % (e[5] or u"")).strip()
    if goals and f.state != "off":
        f.score = u"%d - %d" % goals
        f.lead = 1 if goals[0] > goals[1] else (2 if goals[1] > goals[0] else 0)
    elif f.state == "off":
        f.score, f.score_size = u"- : -", 44
    else:
        f.score, f.score_size = clock, 52
    if f.state == "live":
        if clock.upper() in ("HT", "HALFTIME", "HALF TIME"):
            f.state, f.pill = "break", tr(P, "HT")
        else:
            f.pill = clock or tr(P, "LIVE")
        if len(e) > 30 and e[30]:
            f.state, f.pill = "goal", tr(P, "GOAL!") + (u"  " + clock if clock else u"")
        f.foot = last_goal(e[32] if len(e) > 32 else None) or tv_of(snap.get("raw_event") or {}) or P._league_name(snap.get("league_name") or u"")
    elif f.state == "done":
        f.pill = tr(P, "FT") if is_soccer(snap) else tr(P, "FINAL")
        f.foot = tr(P, "FULL TIME")
    elif f.state == "off":
        f.pill = tr(P, {"PPD": "Postponed", "CAN": "Cancelled"}.get(status, "Suspended")).upper()
        f.foot = screen.fx_day_label()
    else:
        soon = P.countdown_label(status)
        f.pill = soon or tr(P, "UPCOMING")
        f.foot = P.wc_countdown(e[5]) if mon.ch_day_offset == 0 and not soon else u""
        f.foot = f.foot or tv_of(snap.get("raw_event") or {}) or screen.fx_day_label()
    return f


def door_face(P, screen, card):
    f = Face()
    f.state = "menu"
    f.score_size = 40
    if card.kind == "fans":
        f.pill, f.score, f.foot = tr(P, "FANS"), tr(P, "Fans Zone"), tr(P, "Predict scores")
    elif card.mid == "__nav_return_main__":
        f.pill, f.score, f.foot = tr(P, "LEAGUES"), tr(P, "My Leagues"), tr(P, "OK: Open")
    else:
        f.pill, f.score, f.foot = tr(P, "GLOBAL"), tr(P, "Global Soccer"), tr(P, "50+ leagues worldwide")
    return f


def race_face(P, screen, card):
    f = Face()
    e = card.entry
    f.score_size = 34
    if card.kind == "race":
        f.state = state_of({"FIN": "FIN", "LIVE": "LIVE", "ONGOING": "FIN"}.get(e[3], "SCH"))
        f.pill = {"FIN": tr(P, "FINAL"), "LIVE": tr(P, "LIVE")}.get(e[3], u"%s" % (e[5] or u""))
        f.score, f.foot = u"%s" % e[2], u"%s" % (e[4] if e[4] != "Event" else u"")
    elif card.kind == "session":
        info = [t.strip() for t in (u"%s" % e[4]).split(u"|")]
        f.state = state_of(info[0] if info else "")
        f.pill = {"FIN": tr(P, "FINAL"), "LIVE": tr(P, "LIVE")}.get(info[0] if info else "", tr(P, "UPCOMING"))
        f.score, f.foot = u"%s" % e[2], info[-1] if len(info) > 1 else u""
    else:
        rank = re.search(r"_drv_(\d+)$", str(card.mid))
        f.state = "done"
        f.pill, f.score, f.score_size = u"P%s" % (rank.group(1) if rank else u"-"), u"%s" % e[2], 30
        f.foot = u"%s" % (e[4] or u"")
    return f


def info_face(P, screen, card):
    f = Face()
    f.state, f.score, f.score_size = "menu", u"%s" % (card.entry[2] or u""), 34
    return f


def face(P, screen, card):
    make = {"match": match_face, "global": door_face, "fans": door_face, "info": info_face}.get(card.kind, race_face)
    try:
        return make(P, screen, card)
    except Exception as ex:
        P.log_dbg("[Fantasy] card %s: %s" % (card.mid, ex))
        f = Face()
        f.score, f.score_size = u"%s" % (card.entry[2] if len(card.entry) > 2 else u""), 34
        return f
