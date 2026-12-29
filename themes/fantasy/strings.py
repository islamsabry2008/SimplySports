# -*- coding: utf-8 -*-
"""Arabic texts of the Fantasy theme.

They stay in here: "FINAL" on a card means that the match is over, but elsewhere in the plugin it is
the final of a cup. Only the names that plugin.py shows in its own menus go into its dictionary."""
from __future__ import absolute_import, unicode_literals

MENU = {
    "Fantasy": u"\u0641\u0627\u0646\u062a\u0627\u0632\u064a",
    "Fantasy Theme Style": u"\u0645\u0638\u0647\u0631 \u062b\u064a\u0645 \u0641\u0627\u0646\u062a\u0627\u0632\u064a",
}
ARABIC = {
    "FANTASY": u"\u0641\u0627\u0646\u062a\u0627\u0632\u064a",
    "Ball motion": u"\u062d\u0631\u0643\u0629 \u0627\u0644\u0643\u0631\u0629",
    "Ball finish": u"\u0634\u0643\u0644 \u0627\u0644\u0643\u0631\u0629",
    "Auto (follows the speed of the receiver)": u"\u062a\u0644\u0642\u0627\u0626\u064a (\u062d\u0633\u0628 \u0633\u0631\u0639\u0629 \u0627\u0644\u062c\u0647\u0627\u0632)",
    "Smooth": u"\u0633\u0644\u0633\u0629",
    "Instant (for slow receivers)": u"\u0641\u0648\u0631\u064a\u0629 (\u0644\u0644\u0623\u062c\u0647\u0632\u0629 \u0627\u0644\u0628\u0637\u064a\u0626\u0629)",
    "Neon night": u"\u0646\u064a\u0648\u0646 \u0644\u064a\u0644\u064a",
    "Classic black and white": u"\u0643\u0644\u0627\u0633\u064a\u0643\u064a\u0629 \u0623\u0628\u064a\u0636 \u0648\u0623\u0633\u0648\u062f",
    "HT": u"\u0627\u0633\u062a\u0631\u0627\u062d\u0629",
    "FINAL": u"\u0627\u0646\u062a\u0647\u062a",
    "WIN CHANCE": u"\u0641\u0631\u0635\u0629 \u0627\u0644\u0641\u0648\u0632",
    "FAVOURITES": u"\u0627\u0644\u0645\u0641\u0636\u0644\u0629",
    "MORE": u"\u0627\u0644\u0645\u0632\u064a\u062f",
    "RED CARD": u"\u0628\u0637\u0627\u0642\u0629 \u062d\u0645\u0631\u0627\u0621",
    "MATCHES": u"\u0645\u0628\u0627\u0631\u064a\u0627\u062a",
    "MATCH": u"\u0645\u0628\u0627\u0631\u0627\u0629",
    "PREDICTIONS": u"\u0627\u0644\u062a\u0648\u0642\u0639\u0627\u062a",
    "CORRECT": u"\u0627\u0644\u0635\u062d\u064a\u062d\u0629",
    "POINTS": u"\u0627\u0644\u0646\u0642\u0627\u0637",
    "YOUR PICKS": u"\u062a\u0648\u0642\u0639\u0627\u062a\u0643",
    "TOP PLAYERS": u"\u0623\u0641\u0636\u0644 \u0627\u0644\u0644\u0627\u0639\u0628\u064a\u0646",
    "POSITION": u"\u0627\u0644\u0645\u0631\u0643\u0632",
    "Global Soccer": u"\u0627\u0644\u0643\u0631\u0629 \u0627\u0644\u0639\u0627\u0644\u0645\u064a\u0629",
    "Predict scores": u"\u062a\u0648\u0642\u0639 \u0627\u0644\u0646\u062a\u0627\u0626\u062c",
}


def tr(plugin, text):
    """The theme's own text, or the plugin's."""
    return ARABIC.get(text) or plugin._t(text) if plugin.PLUGIN_LANGUAGE == "ar" else plugin._t(text)
