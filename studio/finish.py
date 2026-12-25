"""python studio/finish.py <renders> <art>: turn rendered frames into the README's pictures.

Expects <renders>/day, night, scare and keys, as written by the other scripts.
"""
import subprocess
import sys
from pathlib import Path

from PIL import Image

src, art = Path(sys.argv[1]), Path(sys.argv[2])
here = Path(__file__).resolve().parent
art.mkdir(exist_ok=True)
STILL = 76  # mid-wave


def loop(files, out, ms, quality, width=None):
    frames = [Image.open(f).convert("RGB") for f in files]
    if width:
        frames = [f.resize((width, round(width * f.height / f.width)), Image.LANCZOS) for f in frames]
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=ms, loop=0, quality=quality, method=4)
    print(out.name, len(frames), "frames", out.stat().st_size // 1024, "KB")


heroes = {theme: subprocess.Popen([sys.executable, here / "assemble.py", src / theme, art / f"desk-{theme}.webp", "76"])
          for theme in ("day", "night")}

scare = sorted((src / "scare").glob("s*.png"))
loop(scare, art / "del.webp", [83] * (len(scare) - 1) + [1600], 76)
Image.open(scare[20]).convert("RGB").save(art / "del-still.webp", quality=88)
for key in ("trustgate", "cardkholo", "format", "alpha", "llm", "devdex"):
    loop(sorted((src / "keys").glob(f"{key}*.png")), art / f"key-{key}.webp", 83, 78)

for theme, job in heroes.items():
    if job.wait():
        sys.exit(f"desk-{theme} failed")
    out = art / f"desk-{theme}.webp"
    im = Image.open(out)
    im.seek(STILL * im.n_frames // 102)
    im.convert("RGB").save(art / f"desk-{theme}-still.webp", quality=88)
    print(out.name, im.n_frames, "frames", out.stat().st_size // 1024, "KB")
