"""blender -b -P studio/scare.py -- <width> <samples> <outdir> <first> <last> <step>

The drawer nobody should open. Dark, eyes, one lunge, dark. No strobing.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from mathutils import Euler, Vector
import scene as S

TOTAL = 44
HOME = Vector((-3, 1, 0))


def look(ob, target):
    ob.rotation_euler = (Vector(target) - ob.location).to_track_quat("-Z", "Y").to_euler()


def setup(w, spp):
    m, esc = S.build()
    esc.location = (.85, .55, S.KEY_Z + S.KEY_H - .02)
    esc.rotation_euler = (0, 0, -.45)
    d = S.build_del(m)
    S.light("night", m)
    o = bpy.data.objects
    o["home"].location.z = -5
    o["lamp"].data.energy = 24
    o["moon"].data.energy = 60
    o["front"].data.energy = 0
    bpy.context.scene.world.node_tree.nodes["Background"].inputs[1].default_value = .05
    under = S.area("under", (-3, -1.4, .15), (-3, 1, 1.2), .7, 0, "#ff9a6b")
    cam = S.camera(loc=(-2.2, -4.7, 4.3), target=(-2.3, .55, .75), lens=44, fstop=2.8)
    S.cycles(w, w // 2, spp)
    bpy.context.view_layer.update()
    return m, esc, d, cam, under


def apply(f, d, cam, under, esc):
    o = bpy.data.objects
    m = bpy.data.materials
    ease = lambda a, b: max(0, min(1, (f - a) / (b - a)))
    peek = ease(13, 20)
    peek = peek * peek * (3 - 2 * peek)
    lunge = ease(27, 30) ** .6
    sink = ease(39, 43)
    rest = Vector((-3, 1, -1.2 + 1.62 * peek))
    fwd = (cam.matrix_world.to_quaternion() @ Vector((0, 0, -1))).normalized()
    tilt = -.42 * lunge
    rot = Euler((tilt, .05 * math.sin(f * .9) * peek * (1 - lunge) + .12 * lunge, .10 * (1 - lunge)))
    # Put the point between eyes and teeth dead centre, close enough to fill the frame.
    near = cam.location + fwd * 2.30 - rot.to_matrix() @ Vector((0, -.62, .50))
    pos = rest.lerp(near, lunge)
    shake = lunge * (1 - ease(30, 38)) * .045
    pos += Vector((math.sin(f * 9.1), 0, math.cos(f * 7.3))) * shake
    d.location = pos
    d.scale = (.66 + .34 * lunge,) * 3
    d.rotation_euler = rot
    o["del_jaw"].scale = (.85 + .25 * lunge, 1, .30 + 1.05 * lunge)
    lit = ease(8, 12) * (1 - sink)
    blink = 0.08 if f in (16, 17, 23) else 1
    for t in "lr":
        o[f"del_eye_{t}"].scale = (1, 1, max(.02, lit * blink))
    m["ember"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 4.5 * lit
    m["ember_core"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 8 * lit
    under.data.energy = (5 * peek + 62 * lunge) * (1 - sink)
    under.location = pos + Vector((.5 * lunge, -1.0 - .2 * lunge, -.30))
    look(under, pos + Vector((0, -.4, .6)))
    bpy.data.materials["ember"].diffuse_color = (1, 0, 0, 1)
    o["moon"].data.energy = (60 + 150 * lunge) * (1 - sink)
    o["lamp"].data.energy = (24 + 0 * lunge) * (1 - sink)
    esc.location.y = .55
    esc.location.x = .85 + .02 * math.sin(f * 6) * peek


if __name__ == "__main__":
    w, spp, out, a, b, step = sys.argv[sys.argv.index("--") + 1:][:6]
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    m, esc, d, cam, under = setup(int(w), int(spp))
    for f in range(int(a), min(int(b), TOTAL - 1) + 1, int(step)):
        apply(f, d, cam, under, esc)
        bpy.context.scene.render.filepath = str(out / f"s{f:03d}.png")
        bpy.ops.render.render(write_still=True)
