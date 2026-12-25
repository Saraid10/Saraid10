"""python studio/assemble.py <framedir> <out.webp> [quality] [frame-ms]: lay frames over the plate and encode."""
import re
import sys
from pathlib import Path

from PIL import Image, ImageChops

src, out = Path(sys.argv[1]), sys.argv[2]
quality = int(sys.argv[3]) if len(sys.argv) > 3 else 78
ms = int(sys.argv[4]) if len(sys.argv) > 4 else 83
plate = Image.open(src / "plate.png").convert("RGB")
frames = []


def ramp(size, near, far, vertical):
    """0 to 1 over `near` pixels at the start, 1 to 0 over `far` at the end."""
    n = size[1] if vertical else size[0]
    line = Image.new("L", (1, n) if vertical else (n, 1))
    for i in range(n):
        t = max(0, min(1, i / near, (n - 1 - i) / far))
        line.putpixel((0, i) if vertical else (i, 0), round(255 * t * t * (3 - 2 * t)))
    return line.resize(size)


tiles = sorted(src.glob("f*_*.png"))
for f in tiles:
    x, y = re.match(r"f\d+h?_(\d+)_(\d+)", f.stem).groups()
    tile = Image.open(f).convert("RGB")
    pad = max(6, plate.width // 90)
    mask = ImageChops.multiply(ramp(tile.size, pad, pad, False), ramp(tile.size, pad, pad, True))
    im = plate.copy()
    im.paste(tile, (int(x), int(y)), mask)
    frames.append(im)
ms = 83 * 102 // len(tiles) if len(tiles) > 102 else ms
if out.endswith(".webp"):
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=ms, loop=0,
                   quality=quality, method=4)
else:  # contact sheet
    cols = 4
    w, h = plate.width // 2, plate.height // 2
    sheet = Image.new("RGB", (cols * w, -(-len(frames) // cols) * h))
    for i, im in enumerate(frames):
        sheet.paste(im.resize((w, h)), (i % cols * w, i // cols * h))
    sheet.save(out)
print(len(frames), "frames")
