# -*- coding: utf-8 -*-
"""Add-on themes for the SimplySports main screen.

Every folder in here is one self-contained theme: its own Python code, skin and pictures.
plugin.py only talks to this file, and a theme that is missing or can't be loaded simply
isn't offered - the built-in themes (Default, Stadium) never depend on it.

To add a theme: create a folder with these names in its __init__.py and list it in THEMES.
    TITLE                    name in Settings > Change Interface Theme (translated with _t)
    available()              True when all of its files are installed
    add_translations(table)  adds the names shown in the plugin's own menus to its TRANSLATIONS
    main_screen()            Screen class to open instead of SimpleSportsScreen
    open_options(screen)     its own settings menu (Settings > "<TITLE> Theme Style")
"""
from __future__ import absolute_import, unicode_literals
import importlib

THEMES = ("fantasy",)
_loaded = {}


def get(key):
    """The theme package for a theme_mode value, or None (built-in, missing or broken)."""
    if key not in THEMES:
        return None
    if key not in _loaded:
        try:
            theme = importlib.import_module("." + key, __name__)
            _loaded[key] = theme if theme.available() else None
        except Exception as e:
            print("[SimplySports] theme '%s' not loaded: %s" % (key, e))
            _loaded[key] = None
    return _loaded[key]


def installed():
    """[(key, title)] of the add-on themes that can be used."""
    return [(k, get(k).TITLE) for k in THEMES if get(k) is not None]


def add_translations(table):
    for key, _title in installed():
        get(key).add_translations(table)
