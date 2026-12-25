"""Renders the README loop: Esc types the name by jumping on it.

blender -b -P studio/anim.py -- <day|night> <width> <samples> <outdir> <first> <last> <step> [half]

Only the part of the picture that moves is rendered each frame; it is laid
over a still plate with a feathered edge, which keeps the grain steady.
Adding "half" renders the in-between frames, taking the loop from 12 to 24 a second.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
import scene as S
from motion import STOPS, TOTAL, pose

def apply(esc, frame):
    o = bpy.data.objects
    p, press = pose(frame)
    esc.location = (p["x"], p["y"], p["z"])
    esc.rotation_euler = (0, p["roll"], p["yaw"] + p["spin"])
    sq = p["squash"]
    o["esc_body"].scale = (1 / math.sqrt(sq), 1 / math.sqrt(sq), sq)
    for s, tag in ((-1, "l"), (1, "r")):
        o[f"esc_eye_{tag}"].scale = (1, 1, p["blink"])
        lift = p["arms"]
        if tag == "r" and p["wave"]:
            lift = p["wave"] * (1.72 + .42 * p["wag"])
        o[f"esc_arm_{tag}"].rotation_euler = (0, -s * lift, 0)
        o[f"esc_arm_{tag}"].scale = (1, 1, 1 + (.45 * p["wave"] if tag == "r" else 0))
        o[f"esc_leg_{tag}"].location.z = .40 + .10 * p["tuck"] - (1 - min(1, sq)) * .1
        o[f"esc_leg_{tag}"].rotation_euler = (p["tuck"] * (.5 if tag == "l" else -.35), 0, 0)
        o[f"esc_leg_{tag}"].scale = (1, 1, 1)
    for name, _, _ in STOPS:
        k = o[f"key_{name}"]
        rest, tip = k["rest"], p["tip"].get(name, (0, 0))
        wide = .3 if name == "hello" else 1
        k.location.z = rest[2] - S.TRAVEL * press.get(name, 0)
        k.rotation_euler = (rest[3] + tip[0], rest[4] + tip[1] * wide, rest[5])
    return p, press


def region(cam, p, press):
    """Screen box (0..1) of everything that moved, with room for shadow."""
    sc = bpy.context.scene
    pts = []
    up = max(0, p["z"] - .6)  # the higher Esc is, the further the shadow falls
    for dx in (-.95, 2.0 + 1.25 * up):
        for dy in (-1.2 - .55 * up, .8):
            for z in (.0, p["z"] + 1.45):
                pts.append((p["x"] + dx, p["y"] + dy, z))
    for name, x, y in STOPS:
        if abs(press.get(name, 0)) > .004:
            w = 1.7 if name == "hello" else .7
            cx = 2 if name == "hello" else x
            pts += [(cx + sx * w, y + sy * .75, z) for sx in (-1, 1) for sy in (-1, 1) for z in (0, .8)]
    uv = [world_to_camera_view(sc, cam, Vector(q)) for q in pts]
    xs, ys = [u.x for u in uv], [u.y for u in uv]
    return max(0, min(xs)), max(0, min(ys)), min(1, max(xs)), min(1, max(ys))


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    theme, w, spp, out, first, last, step = args[:7]
    half = args[7:] == ["half"]
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    m, esc = S.build()
    S.light(theme, m)
    cam = S.camera()
    S.cycles(int(w), int(w) // 2, int(spp))
    sc = bpy.context.scene
    bpy.context.view_layer.update()
    r = sc.render
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    if int(first) < 0:  # the plate: board with every key up and nobody home
        esc.location.z = -50
        r.filepath = str(out / "plate.png")
        bpy.ops.render.render(write_still=True)
        raise SystemExit
    r.use_border, r.use_crop_to_border = True, True
    for f in range(int(first), min(int(last), TOTAL - 1) + 1, int(step)):
        p, press = apply(esc, f + .5 * half)
        bpy.context.view_layer.update()
        r.border_min_x, r.border_min_y, r.border_max_x, r.border_max_y = region(cam, p, press)
        x0 = int(r.border_min_x * r.resolution_x)
        y1 = int(r.resolution_y - r.border_max_y * r.resolution_y)
        r.filepath = str(out / f"f{f:03d}{'h' * half}_{x0}_{y1}.png")
        bpy.ops.render.render(write_still=True)
    print("TOTAL", TOTAL)
