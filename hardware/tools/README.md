# Eagle board check tools

Python 3 + `pip install shapely matplotlib`.

- `consist.py X.sch X.brd`: schematic vs board (parts, packages, every net's pads).
- `check_brd.py X.brd items.pkl`: unrouted nets (with approximate polygon fills), clearances (design-rule
  wire-wire value), copper near board edge / non-plated holes, drills, via sizes, power trace widths.
- `render.py X.brd items.pkl out [dpi]`: `out_top.png` / `out_bottom.png` copper images.

The polygon fill is an approximation of Eagle's; always run Eagle's own DRC before ordering.

## 3D render (Blender as a Python module)

```
python -m venv bvenv && bvenv/bin/pip install bpy pillow shapely matplotlib numpy
python check_brd.py X.brd items.pkl                       # also builds copper/fill geometry
bvenv/bin/python texture.py X.brd items.pkl tex           # soldermask/pads/silk textures
bvenv/bin/python screen.py screen.png                     # OLED page image
bvenv/bin/python scene.py X.brd tex screen.png $PWD/out.png hero 1920 128   # views: hero, top, low, bottom
```
Parts are simple stand-in models placed from the board file (switches, keycaps, knobs, display, Pico...).
