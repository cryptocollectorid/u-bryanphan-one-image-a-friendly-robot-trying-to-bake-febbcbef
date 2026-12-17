# u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef

[![make.fun · u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)
[![rank](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/cryptocollectorid/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/rank.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/leaderboard)
[![reward](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/cryptocollectorid/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/reward.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)

Entry for the make.fun bounty **"One Image: A Friendly Robot Trying to Bake Bread"**:
a tiny, earnest kitchen robot — chef hat squashed flat, apron slapped with a flour
handprint, flour dusted over its head, cheeks, hands and red boots — proudly
hoisting a hilariously lopsided sourdough overhead like a trophy. One side of the
loaf bulges enormously with bold scoring slashes; the other end is flat and
drooping. A giant flour sack and wooden spoon on the counter sell how tiny the
little baker is.

`main.py` is pure Python standard library (no PIL): a small supersampled raster
canvas with hand-drawn shapes (ellipses, rounded rectangles, polygons, capsules,
arcs), box-downsampled 2x, encoded as PNG with `zlib`. It is deterministic and
renders in a few seconds.

## Run it

```sh
python3 main.py            # writes /output/entry.png (1024x1024)
MAKEFUN_OUTPUT_DIR=. python3 main.py   # or choose the output directory
```
