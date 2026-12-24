# Fantasy: the SimplySports main screen as a football globe

Every match is a panel of a 3D football. LEFT / RIGHT roll the ball to the next match, UP / DOWN turn it to
the next group (Live, Finished, Upcoming) or league, OK opens the match. All other keys work as before.

Made for SimplySports v7.6 (becomes v7.7). Python 2.7 and 3, standard enigma2 widgets only, no PIL.

## 1. Architecture

### The ball

A football has 12 black pentagons and 20 white hexagons. **The hexagons are the cards**, so cards tile the
surface and can never overlap, whether there is 1 match or 150.

    spherical coordinates   the 20 panel centres: latitudes +-52.6 and +-10.8 degrees, 72 degrees apart   globe.PANELS
    rotation matrix         R = pitch(lat) * yaw(lon); a roll about an axis in the screen plane           globe.view(), roll()
    projection              k = focal / (camera - z);  x' = cx + x*k*r;  y' = cy - y*k*r                  globe.Projector.point()
    depth and size          z of the panel centre: 1 in front, 0 at the outline, < 0 behind
                            size = 1 - 1.49 * (1 - z): 1.00 in front, 0.62 one panel away                 globe.card_size()

With a hexagon in front and upright, the ball can only look **two** ways: `U` (black pentagon below the front
card) or `D` (above it). Every roll over a seam (41.8 degrees) leads from one to the other, and so does the
long way over a pentagon (138.2 degrees). So two still pictures and four short films (11 to 15 pictures) show
every possible rotation; a film played backwards is the opposite move. The receiver never renders anything.

The match on a panel is chosen while that panel is behind the ball ("endless ball"), so left and right go
round through all matches. Long leagues are cut into rows of five cards.

### Z-order

Back-facing cards are not drawn at all (depth below 0.52). The rest has fixed layers in `skin.xml`:
0 stadium, 1 ball, 2 light on the front panel, 3 - 6 side cards, 7 - 9 front card.

### Widget pool

Nothing is created or destroyed after the skin is applied. There are three card slots (front, left, right),
one signpost for the next row and one ball. During a roll only seven widgets move (ball picture, 2 x 2 crests,
2 x score); names, status and side panels are filled in when the ball has landed.

### Motion

A damped spring (`globe.Motion`), aimed slightly past the panel and stopped on it: quick start, short ease-out,
about 0.3 seconds per roll. Keys pressed during a turn carry the speed over. The position depends on time, not on the number of pictures, so a slow
receiver shows fewer pictures but arrives at the same moment.

`Settings > Fantasy Theme Style > Ball motion`:

| Setting | What it does |
|---|---|
| Auto (default) | starts from the measured picture speed, then follows the real CPU load after every turn; steps instantly when a picture would take more than 120 ms |
| Smooth | always animated |
| Instant | no animation, the ball steps to the next match |

`Ball finish` is Neon night (default) or Classic black and white; both change at once, without a restart.

### How it fits into the plugin

`FantasyGlobeScreen` *is* `SimpleSportsScreen` with another skin. The parent still fetches, sorts and filters the
matches and owns the ActionMap. Its match list is hidden and serves as the selection: turning the ball moves the
selection, so OK, RED, GREEN, YELLOW, BLUE, MENU, INFO, 0 - 9 and CH+/- run the plugin's own functions.
Only LEFT / RIGHT have their own small ActionMap: the plugin's one also listens to `InfobarSeekActions`, which sends
both keys a second time when they are released, and the ball would move two matches per press.
If anything fails while the screen is set up, the default look stays in place.

## 2. Files

    themes/
      __init__.py          registry of add-on themes (plugin.py only talks to this file)
      register.py          adds the hooks to plugin.py, checks them, or takes them out again
      fantasy/
        __init__.py        name, settings, entry points
        globe.py           geometry, projection, motion, paging (no enigma2 import)
        cards.py           plugin rows and snapshots -> card texts
        pictures.py        picture cache (ball films, crests)
        screen.py          the screen: widget pool, keys, motion timer, side panels
        strings.py         Arabic texts
        skin.xml           layout at 1920x1080
        assets/            pictures, see 4.
        tools/             for the PC only: asset generator, sample data, tests

## 3. Registering the theme

With the .ipk nothing has to be done (on v7.5 and early v7.6 builds it brings the whole plugin.py v7.7). By hand, on v7.6:

1. Copy the `themes` folder into `/usr/lib/enigma2/python/Plugins/Extensions/SimplySports/`.
2. Run `python3 /usr/lib/enigma2/python/Plugins/Extensions/SimplySports/themes/register.py`
   (it also works on a PC: `python3 register.py path/to/plugin.py`).
3. Restart the GUI.
4. MENU > Change Interface Theme > **Fantasy**.

`register.py` makes ten small edits to `plugin.py` and keeps the original as `plugin.py.before-themes`. Each
place must be found exactly as often as expected; if not, nothing is changed. `--check` only looks, `--remove`
puts the original back. The edits are listed in `plugin.py.diff` in the zip:

| Place in plugin.py | Edit |
|---|---|
| before `main()` | loads `themes/` (optional) and adds `ss_main_screen()` |
| `main()`, 3 x | opens `ss_main_screen()` instead of `SimpleSportsScreen` |
| `open_theme_selector()` | adds "Fantasy" to the list |
| Settings menu and its action | adds "Fantasy Theme Style" |
| config: init, defaults, load, save | new key `theme_options` |
| `is_system_screen_active()` | goal alerts are allowed on the new screens |
| `CURRENT_VERSION` | 7.7 |

Another add-on theme needs a folder next to `fantasy`, its name in `THEMES` in `themes/__init__.py`, and
the five names described there.

## 4. Pictures

All pictures are made by `tools/make_assets.py` (PC: numpy, opencv, cairocffi, gcc, pngquant, optipng).

| File | Size | Notes |
|---|---|---|
| `ball/<finish>/u_<px>.png`, `d_<px>.png` | 584, 876, 1168 | still views for 720p, 1080p, 1440p; ball radius = 432/876 of the width |
| `ball/<finish>/r1-11, l1-11, v1-11, s1-15.png` | 584 x 584 | films: right, left, up, spin down; enlarged by the widget |
| `plate_<state>_<px>.png` | 320, 480, 640 wide | light on the front panel: soon, live, goal, done, menu |
| `pill_<state>_<px>.png` | 120, 180, 240 wide | shape behind the status: soon, live, break, goal, done, off, menu |
| `stage_<px>.jpg` | 1280, 1920, 2560 wide | stadium, depth rings, side panels, key bullets |
| `icon_globe / ball / fans.png` | 360 x 360 | side panels of the menu cards |

`<finish>` is `neon` or `classic`. Ball pictures are 8-bit PNGs with transparency: a quarter of the memory of
32-bit ones (all films of one finish: 16 MB while the screen is open, nothing afterwards). To replace one, keep its name, size and the ball's position. Team and league crests are the ones
the plugin already downloads; a missing crest leaves its place empty.

**Resolutions.** The layout is written once for 1920x1080. The plugin's `scale_skin_xml()` turns it into
1280x720 (x 0.667) or 2560x1440 (x 1.333), and the engine reads the real widget sizes.

## 5. Tests on a PC

    python3 tools/test_globe.py      geometry against an independent ray tracer, motion, paging, card layout (numpy, gcc)
    tools/sample_payload.py          ESPN-shaped sample answers (invented fixtures) for the plugin's own parser
