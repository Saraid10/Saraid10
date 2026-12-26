"""blender -b -P studio/keys.py -- <key> <width> <samples> <outdir> <first> <last> <step>

A short close-up loop for each project key, shown inside the README drawers.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from mathutils import Vector
import scene as S

TOTAL = 36


def ease(f, a, b):
    t = max(0, min(1, (f - a) / (b - a)))
    return t * t * (3 - 2 * t)


def there_and_back(f, a, b, c, d):
    return ease(f, a, b) * (1 - ease(f, c, d))


def bounce(f, a, n=7):
    """0 to 1 with a small overshoot."""
    t = max(0, (f - a) / n)
    return 1 - math.exp(-4 * t) * math.cos(t * 7) if t > 0 else 0


def trustgate(f, o):
    o["tg_coin"].rotation_euler.z = math.radians(14) + math.tau * f / TOTAL
    o["tg_coin"].location.z = S_Z["tg_coin"] + .022 * math.sin(math.tau * f / TOTAL * 2)


def cardkholo(f, o):
    k = there_and_back(f, 5, 11, 28, 34)
    o["ck_hinge"].rotation_euler.x = math.radians(158) * k
    up = there_and_back(f, 10, 15, 25, 29)
    o["ck_slip"].location.z = S_Z["ck_slip"] + .20 * up
    o["ck_slip"].rotation_euler.x = math.radians(38) * up


def rooms(f, o):
    # They ring together, then one is picked up, then the other.
    ring = (1 - ease(f, 9, 11)) + ease(f, 32, 35)
    for tag, a, side in (("a", 11, 1), ("b", 17, -1)):
        up = there_and_back(f, a, a + 5, 25, 30)
        h = o[f"sr_{tag}"]
        h.location.z = S_Z[f"sr_{tag}"] + .17 * up + .012 * ring * abs(math.sin(f * 2.2 + side))
        h.rotation_euler = (0, math.radians(24) * side * up + .10 * ring * math.sin(math.tau * f / 3 + side), 0)


def alpha(f, o):
    k = 1 - .74 * min(1.1, bounce(f, 10, 8)) * (1 - ease(f, 30, 35))
    o["al_wire"].scale.z = k
    o["al_wire"].location.z = .422 * (1 - k)


def llm(f, o):
    push = abs(math.sin(math.tau * f / TOTAL * 1.5)) ** 3
    o["ll_weight"].location.z = S_Z["ll_weight"] + .13 * (1 - push)
    o["ll_lid"].scale.z = 1 - .13 * push
    o["ll_weight"].location.z -= .045 * push
    for e in ("ll_e1", "ll_e2"):
        o[e].scale.z = 1 - .75 * push


def lucky(f, o):
    t = max(0, min(1, (f - 5) / 17))
    hop = 4 * t * (1 - t)
    after = max(0, f - 22)
    d = o["lg_die"]
    d.location.z = S_Z["lg_die"] + .27 * hop + .05 * abs(math.sin(after * .9)) * math.exp(-after * .45)
    d.rotation_euler = (-math.tau * t, 0, math.radians(-24))
    squash = .06 * ease(f, 1, 4) * (1 - ease(f, 4, 6))
    d.scale = (1 + squash, 1 + squash, 1 - squash)


MOVES = dict(trustgate=trustgate, cardkholo=cardkholo, rooms=rooms, alpha=alpha, llm=llm, lucky=lucky)
S_Z = {}

if __name__ == "__main__":
    key, w, spp, out, a, b, step = sys.argv[sys.argv.index("--") + 1:][:7]
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    m, esc = S.build()
    esc.location.z = -50
    o = bpy.data.objects
    S_Z.update({ob.name: ob.location.z for ob in o})
    S.light("day", m)
    x = S.COLS[S.PROJECTS.index(key) + 1]
    S.camera(loc=(x + .75, -2.35, 3.0), target=(x, 1.06, .68), lens=74, fstop=1.6)
    S.cycles(int(w), int(w) * 9 // 20, int(spp))
    bpy.context.scene.cycles.max_bounces = 5
    for f in range(int(a), min(int(b), TOTAL - 1) + 1, int(step)):
        MOVES[key](f, o)
        bpy.context.scene.render.filepath = str(out / f"{key}{f:03d}.png")
        bpy.ops.render.render(write_still=True)
