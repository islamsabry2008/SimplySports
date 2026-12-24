#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Registers the add-on themes in SimplySports' plugin.py (made for v7.6).

    python3 register.py [plugin.py]             add the hooks (does nothing when they are there)
    python3 register.py --check [plugin.py]     only say whether they would fit
    python3 register.py --remove [plugin.py]    put the file from before back

Without a path the plugin.py next to the themes folder is used. Ten small edits are made
at exact places; if one of the places can't be found once and only once, nothing is changed.
The .ipk also brings the whole current plugin.py (themes/base/plugin.py), which takes the place of
a v7.5, v7.6 or older v7.7. Nothing but plugin.py changed since v7.5.
The original is kept as plugin.py.before-themes.
"""
from __future__ import print_function
import hashlib
import io
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MARK = "ADD-ON THEMES (themes/ folder)"
KNOWN = "ffef3ce64950e25dfa6c7e0906a629c27aab0c47"                                   # sha1 of the published v7.6 (tested: no syntax check needed)

HOOKS = u'''# ==============================================================================
# ADD-ON THEMES (themes/ folder) - v7.7: "Fantasy", the football globe
# Optional: without the folder the plugin offers Default and Stadium, exactly as before.
# ==============================================================================
try:
    from . import themes as _addon_themes
    _addon_themes.add_translations(TRANSLATIONS)
except Exception as _themes_error:
    log_dbg("[Themes] not available: {}".format(_themes_error))
    _addon_themes = None


def ss_addon_themes():
    """[(key, title)] of the installed add-on themes."""
    try:
        return _addon_themes.installed() if _addon_themes else []
    except Exception as e:
        log_dbg("[Themes] {}".format(e))
        return []


def ss_main_screen():
    """Main screen of the chosen theme. SimpleSportsScreen for Default and Stadium, and whenever
    an add-on theme can't be used."""
    try:
        theme = _addon_themes.get(global_sports_monitor.theme_mode) if _addon_themes else None
        if theme:
            return theme.main_screen()
    except Exception as e:
        log_dbg("[Themes] {}".format(e))
    return SimpleSportsScreen


'''

# (what, old text, new text, how often it must be there)
EDITS = [
    ("launch: main screen of the theme", u"session.openWithCallback(launch_plugin, SimpleSportsScreen)",
     u"session.openWithCallback(launch_plugin, ss_main_screen())", 3),
    ("the hooks themselves", u"def main(session, **kwargs):\n    # The callback handles the plugin restart.\n",
     HOOKS + u"def main(session, **kwargs):\n    # The callback handles the plugin restart.\n", 1),
    ("theme switcher", u"        self.session.openWithCallback(self.theme_selected, ChoiceBox, title=_t(\"Select Theme\"), list=menu_list)\n",
     u"        menu_list += [(_t(title), key) for key, title in ss_addon_themes()]     # v7.7: Fantasy\n"
     u"        self.session.openWithCallback(self.theme_selected, ChoiceBox, title=_t(\"Select Theme\"), list=menu_list)\n", 1),
    ("settings entry", u"        self.session.openWithCallback(self.settings_menu_callback, ChoiceBox, title=_t(\"Settings & Tools\"), list=menu_options)\n",
     u"        menu_options[4:4] = [(_t(title + \" Theme Style\"), \"addon_style:\" + key) for key, title in ss_addon_themes()]\n"
     u"        self.session.openWithCallback(self.settings_menu_callback, ChoiceBox, title=_t(\"Settings & Tools\"), list=menu_options)\n", 1),
    ("settings action", u"            elif action == \"wc_style\": self.open_wc_style_menu()\n",
     u"            elif action == \"wc_style\": self.open_wc_style_menu()\n"
     u"            elif action.startswith(\"addon_style:\"): _addon_themes.get(action.split(\":\", 1)[1]).open_options(self)\n", 1),
    ("alerts are allowed on the new screens", u"            \"SimpleSportsScreen\",\n            \"AllSoccerMatchesScreen\",\n",
     u"            \"SimpleSportsScreen\",\n            \"AllSoccerMatchesScreen\",\n            \"FantasyGlobeScreen\",\n            \"FantasyGlobeAllScreen\",\n", 1),
    ("config: first value", u"        self.highlighter_mode = \"glare\"   # v7.5 Match Highlighter: glare / flash / off\n",
     u"        self.highlighter_mode = \"glare\"   # v7.5 Match Highlighter: glare / flash / off\n"
     u"        self.theme_options = {}           # v7.7 settings of the add-on themes: {theme: {setting: value}}\n", 1),
    ("config: load", u"                    # Arena View Preference\n                    self.arena_view_preference = data.get(\"arena_view_preference\", \"heading_only\")\n",
     u"                    # v7.7 settings of the add-on themes\n"
     u"                    self.theme_options = data.get(\"theme_options\") if isinstance(data.get(\"theme_options\"), dict) else {}\n\n"
     u"                    # Arena View Preference\n                    self.arena_view_preference = data.get(\"arena_view_preference\", \"heading_only\")\n", 1),
    ("config: defaults", u"        self.main_bg_color = \"default\"\n        self.highlighter_mode = \"glare\"\n        self.wc_accent",
     u"        self.main_bg_color = \"default\"\n        self.highlighter_mode = \"glare\"; self.theme_options = {}\n        self.wc_accent", 1),
    ("config: save", u"            \"highlighter_mode\": getattr(self, \"highlighter_mode\", \"glare\"),\n",
     u"            \"highlighter_mode\": getattr(self, \"highlighter_mode\", \"glare\"),\n"
     u"            \"theme_options\": getattr(self, \"theme_options\", {}),\n", 1),
]
TAIL = b'return list'                       # last line of plugin.py: the file is complete
VERSION = (u"CURRENT_VERSION = \"7.6\"\n",
           u"CURRENT_VERSION = \"7.7\"\n"
           u"# v7.7: Fantasy theme - the main screen as a football globe: every match is a panel of the ball, LEFT/RIGHT roll it\n"
           u"#       to the next match, UP/DOWN to the next group or league (Settings > Change Interface Theme > Fantasy;\n"
           u"#       Settings > Fantasy Theme Style: ball motion and finish). Lives in themes/fantasy; the other themes are unchanged.\n")


def sha1(data):
    return hashlib.sha1(data).hexdigest()


def patch(raw):
    """New content of plugin.py (bytes), or None when it is registered already. ValueError: doesn't fit."""
    text = raw.decode("utf-8")
    crlf = u"\r\n" in text
    text = text.replace(u"\r\n", u"\n")
    if MARK in text:
        return None
    wrong = ["%s (found %d times, expected %d)" % (what, text.count(old), n) for what, old, _new, n in EDITS if text.count(old) != n]
    if wrong:
        raise ValueError("this plugin.py is different at: " + "; ".join(wrong))
    for _what, old, new, _n in EDITS:
        text = text.replace(old, new)
    if text.count(VERSION[0]) == 1:
        text = text.replace(*VERSION)
    if crlf:
        text = text.replace(u"\n", u"\r\n")
    out = text.encode("utf-8")
    if sha1(raw) != KNOWN:
        compile(out, "plugin.py", "exec")           # a version this was not tested with: check the syntax
    return out


def version_of(raw):
    found = re.search(b'(?m)^CURRENT_VERSION *= *["\']([0-9.]+)', raw)
    return tuple(int(x) for x in found.group(1).decode("ascii").split(".") if x) if found else ()


def whole(raw):
    """The complete plugin.py of the package for an older one since v7.5, or None."""
    base = os.path.join(HERE, "base", "plugin.py")
    if not os.path.exists(base):
        return None
    with io.open(base, "rb") as f:
        out = f.read()
    complete = MARK.encode("utf-8") in out and out.rstrip().endswith(TAIL)
    return out if complete and (7, 5) <= version_of(raw) < version_of(out) else None


def main(argv):
    names = [a for a in argv if not a.startswith("--")]
    path = names[0] if names else os.path.join(os.path.dirname(HERE), "plugin.py")
    backup, note = path + ".before-themes", path + ".themes.json"
    with io.open(path, "rb") as f:
        raw = f.read()
    if "--remove" in argv:
        try:
            with io.open(note, "r", encoding="utf-8") as f:
                done = json.load(f)
        except (IOError, OSError, ValueError):
            print("themes were not registered by this script: nothing to do")
            return 0
        if done.get("sha1") == sha1(raw) and os.path.exists(backup):
            shutil.copyfile(backup, path)
            print("plugin.py is back to what it was")
        else:
            print("plugin.py has been updated since: left as it is (it works without the themes folder)")
        for p in (backup, note):
            if os.path.exists(p):
                os.remove(p)
        return 0
    out = whole(raw)
    if out is not None:
        for name in ("isl_league.py",):              # part of SimplySports since v7.5; only where it is missing
            source, target = os.path.join(HERE, "base", name), os.path.join(os.path.dirname(os.path.abspath(path)), name)
            if "--check" not in argv and os.path.exists(source) and not os.path.exists(target):
                shutil.copyfile(source, target)
        print("SimplySports is updated to v%s" % ".".join(str(n) for n in version_of(out)))
    else:
        try:
            out = patch(raw)
        except (ValueError, SyntaxError) as e:
            print("NOT registered, nothing was changed: %s" % e)
            return 2
    if out is None:
        print("themes are registered already")
        return 0
    if "--check" in argv:
        print("fits")
        return 0
    if not (os.path.exists(backup) and MARK.encode("utf-8") in raw):      # keep the oldest one
        shutil.copyfile(path, backup)
    with io.open(path + ".new", "wb") as f:
        f.write(out)
    os.rename(path + ".new", path) if os.name != "nt" else (os.remove(path), os.rename(path + ".new", path))
    with io.open(note, "w", encoding="utf-8") as f:
        f.write(u"%s" % json.dumps({"sha1": sha1(out)}))
    print("themes registered in %s" % path)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
