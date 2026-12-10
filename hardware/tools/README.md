# Eagle board check tools

Python 3 + `pip install shapely matplotlib`.

- `consist.py X.sch X.brd`: schematic vs board (parts, packages, every net's pads).
- `check_brd.py X.brd items.pkl`: unrouted nets (with approximate polygon fills), clearances (design-rule
  wire-wire value), copper near board edge / non-plated holes, drills, via sizes, power trace widths.
- `render.py X.brd items.pkl out [dpi]`: `out_top.png` / `out_bottom.png` copper images.

The polygon fill is an approximation of Eagle's; always run Eagle's own DRC before ordering.
