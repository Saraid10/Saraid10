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


def fmt(f, o):
    end = {1: "failed", 3: "failed", 7: "failed"}
    del end
    for i, st in enumerate(["held", "held", "open", "failed", "held", "open", "held", "failed", "open"]):
        a, back = 6 + i * 1.3, ease(f, 31, 35)
        if st == "open":
            k = min(1.15, bounce(f, a)) * (1 - back)
            o[f"fc_{i}"].rotation_euler = (math.radians(8) * k, math.radians(26) * k, 0)
        elif st == "failed":
            k = 1 - ease(f, a, a + 2) * (1 - back)
            o[f"fc_{i}"].location.z = S_Z[f"fc_{i}"] + .165 * k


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


def devdex(f, o):
    t = math.tau * f / TOTAL
    o["dd_card"].rotation_euler = (math.radians(-13 + 5 * math.cos(t)), 0, math.radians(-12 + 30 * math.sin(t)))


MOVES = dict(trustgate=trustgate, cardkholo=cardkholo, format=fmt, alpha=alpha, llm=llm, devdex=devdex)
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
