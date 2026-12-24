"""Puts the folder with globe.py on the import path (tools/ next to themes/, as in the zip and on GitHub)."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.join(HERE, '..', 'themes', 'fantasy'), os.path.join(HERE, '..', 'pkg', 'themes', 'fantasy'), os.path.join(HERE, '..')):
    if os.path.exists(os.path.join(p, 'globe.py')):
        THEME = os.path.abspath(p); sys.path.insert(0, THEME); break
