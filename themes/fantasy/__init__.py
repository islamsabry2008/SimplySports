# -*- coding: utf-8 -*-
"""Fantasy: the main screen as a football globe. See README.md in this folder."""
from __future__ import absolute_import, unicode_literals
import os

TITLE = "Fantasy"
FOLDER = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(FOLDER, "assets")

# (setting, choices); the first choice is the default
OPTIONS = (("motion", ("auto", "smooth", "instant")),
           ("ball", ("neon", "classic")))
LABELS = {
    "motion": "Ball motion", "ball": "Ball finish",
    "auto": "Auto (follows the speed of the receiver)", "smooth": "Smooth", "instant": "Instant (for slow receivers)",
    "neon": "Neon night", "classic": "Classic black and white",
}


def available():
    need = (os.path.join(FOLDER, "skin.xml"), os.path.join(ASSETS, "stage_1920.jpg"),
            os.path.join(ASSETS, "ball", "neon", "u_876.png"), os.path.join(ASSETS, "ball", "neon", "d_876.png"))
    return all(os.path.exists(p) for p in need)


def _plugin():
    from ... import plugin          # imported on use: plugin.py itself imports this package
    return plugin


def add_translations(table):
    from .strings import MENU
    for key, text in MENU.items():
        table.setdefault(key, {"ar": text})


def main_screen():
    from .screen import FantasyGlobeScreen
    return FantasyGlobeScreen


# ---- settings, kept in the plugin's own config file (simply_sports.json > theme_options)
def option(key):
    choices = dict(OPTIONS)[key]
    try:
        value = (_plugin().global_sports_monitor.theme_options.get("fantasy") or {}).get(key)
    except Exception:
        value = None
    return value if value in choices else choices[0]


def set_option(key, value):
    mon = _plugin().global_sports_monitor
    every = dict(getattr(mon, "theme_options", None) or {})
    mine = dict(every.get("fantasy") or {})
    mine[key] = value
    every["fantasy"] = mine
    mon.theme_options = every
    mon.save_config()


def open_options(screen):
    """Settings > Fantasy Theme Style."""
    P = _plugin()
    ChoiceBox = P.ChoiceBox
    from .strings import tr
    menu = [(u"%s: %s" % (tr(P, LABELS[k]), tr(P, LABELS[option(k)])), k) for k, _c in OPTIONS]

    def pick_value(selection):
        if not selection:
            return
        key = selection[1]
        choices = dict(OPTIONS)[key]
        extra = {"selection": choices.index(option(key))} if P._choicebox_takes_selection() else {}

        def store(answer):
            if not answer or answer[1] == option(key):
                return
            set_option(key, answer[1])
            if getattr(screen, "_fx_on", False):
                screen.fx_options_changed()
            else:
                open_options(screen)
        screen.session.openWithCallback(store, ChoiceBox, title=tr(P, LABELS[key]),
                                        list=[(tr(P, LABELS[c]), c) for c in choices], **extra)
    screen.session.openWithCallback(pick_value, ChoiceBox, title=P._t("Fantasy Theme Style"), list=menu)
