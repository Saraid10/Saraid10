"""Builds the desk: a 7x3 keyboard, six sculpted project keys, and Esc.

One unit is one key pitch. The front of the board faces -Y. Everything the
README shows and everything the site loads comes from this file.
"""
import math
import random
from pathlib import Path

import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import surfaces

HERE = Path(__file__).resolve().parent
KEY_H = 0.50          # keycap height
KEY_Z = 0.20          # underside of a resting keycap above the plate
TRAVEL = 0.15         # how far a pressed key sinks
COLS = [i - 3 for i in range(7)]
ROWS = [1, 0, -1]     # y of the project row, SARANSH, BAID
PROJECTS = ["trustgate", "cardkholo", "rooms", "alpha", "llm", "lucky"]

rng = random.Random(7)


# ---------------------------------------------------------------- materials
PAINT = {}


def material(name, color, rough=0.5, metal=0.0, bump=0.0, bump_scale=60.0,
             transmission=0.0, coat=0.0, emission=None, strength=0.0,
             sheen=0.0, sss=0.0, ior=1.45):
    PAINT[name] = color
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*srgb(color), 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["IOR"].default_value = ior
    p.inputs["Transmission Weight"].default_value = transmission
    p.inputs["Coat Weight"].default_value = coat
    p.inputs["Coat Roughness"].default_value = 0.12
    p.inputs["Sheen Weight"].default_value = sheen
    p.inputs["Subsurface Weight"].default_value = sss
    p.inputs["Subsurface Radius"].default_value = (0.12, 0.06, 0.03)
    if emission:
        p.inputs["Emission Color"].default_value = (*srgb(emission), 1)
        p.inputs["Emission Strength"].default_value = strength
    if bump:
        tex = nt.nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = bump_scale
        tex.inputs["Detail"].default_value = 3
        coord = nt.nodes.new("ShaderNodeTexCoord")
        b = nt.nodes.new("ShaderNodeBump")
        b.inputs["Strength"].default_value = bump
        b.inputs["Distance"].default_value = 0.01
        nt.links.new(coord.outputs["Object"], tex.inputs["Vector"])
        nt.links.new(tex.outputs["Fac"], b.inputs["Height"])
        nt.links.new(b.outputs["Normal"], p.inputs["Normal"])
    return mat


def srgb(h):
    h = h.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return out


def make_materials():
    m = {}
    pbt = dict(rough=0.55, bump=0.35, bump_scale=85, sss=0.04)
    m["alpha"] = material("alpha", "#e3f1ea", **pbt)
    m["accent"] = material("accent", "#ff6f61", **pbt)
    m["legend"] = material("legend", "#164a4f", rough=0.85)
    m["legend_light"] = material("legend_light", "#fff4ec", rough=0.85)
    m["base"] = material("base", "#1f6d73", **pbt)
    m["case"] = material("case", "#2f8f8e", rough=0.34, metal=0.55, bump=0.12, bump_scale=140)
    m["plate"] = material("plate", "#123c42", rough=0.5, metal=0.4)
    m["switch"] = material("switch", "#1b2430", rough=0.35)
    m["stem"] = material("stem", "#ffb51f", rough=0.35, sss=0.1)
    m["glow"] = material("glow", "#ffcf6b", emission="#ffb347", strength=5)
    m["esc"] = material("esc", "#ffc01c", rough=0.42, bump=0.25, bump_scale=80, sss=0.12, coat=0.15)
    m["esc_dark"] = material("esc_dark", "#7a3d00", rough=0.5)
    m["eye"] = material("eye", "#14161c", rough=0.06, coat=1.0)
    m["shine"] = material("shine", "#ffffff", rough=0.2, emission="#ffffff", strength=1.2)
    m["blush"] = material("blush", "#ff7a6b", rough=0.6)
    m["shoe"] = material("shoe", "#ff6f61", rough=0.4, coat=0.3)
    m["sole"] = material("sole", "#ffffff", rough=0.5)
    m["brass"] = material("brass", "#d9a441", rough=0.24, metal=1.0, bump=0.08, bump_scale=120)
    m["steel"] = material("steel", "#c9d2d8", rough=0.28, metal=1.0)
    m["glass"] = material("glass", "#ffffff", rough=0.02, transmission=1.0)
    m["del_ink"] = material("del_ink", "#a3121a", rough=.6)
    m["crimson"] = material("crimson", "#b3123a", rough=0.6, bump=0.4, bump_scale=120)
    m["cream"] = material("cream", "#fff7ea", rough=0.7)
    m["wax"] = material("wax", "#e8b23c", rough=0.3, metal=0.8)
    m["slate"] = material("slate", "#2a3350", rough=0.5, bump=0.3)
    m["screen"] = material("screen", "#8ff0d2", emission="#7ff0cf", strength=2.2)
    m["violet"] = material("violet", "#5a55c9", **pbt)
    m["cable"] = material("cable", "#ff6f61", rough=0.55, bump=0.3, bump_scale=160)
    m["wood"] = material("wood", "#c08a56", rough=.42)
    surfaces.wood(m["wood"], srgb)
    for k, r in dict(alpha=.52, accent=.50, base=.52, slate=.54, violet=.50).items():
        surfaces.plastic(m[k], srgb(PAINT[k]), r)
    surfaces.plastic(m["esc"], srgb(PAINT["esc"]), .40, worn=False)
    surfaces.painted_metal(m["case"], srgb(PAINT["case"]), srgb("#c3cfce"))
    return m


# ----------------------------------------------------------------- geometry
def obj_from(name, verts, faces, mat, parent=None, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.validate()
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    me.materials.append(mat)
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if parent:
        ob.parent = parent
    return ob


def empty(name, loc=(0, 0, 0), parent=None):
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_size = 0.1
    ob.location = loc
    bpy.context.collection.objects.link(ob)
    if parent:
        ob.parent = parent
    return ob


def rounded_rect(hx, hy, r, corner=7, side=4):
    r = min(r, hx, hy)
    pts = []
    for cx, cy, a0 in ((hx - r, hy - r, 0), (-hx + r, hy - r, 90),
                       (-hx + r, -hy + r, 180), (hx - r, -hy + r, 270)):
        for i in range(corner + 1):
            a = math.radians(a0 + 90 * i / corner)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    out = []
    for i, p in enumerate(pts):
        out.append(p)
        if i % (corner + 1) == corner:
            q = pts[(i + 1) % len(pts)]
            out += [(p[0] + (q[0] - p[0]) * k / side, p[1] + (q[1] - p[1]) * k / side)
                    for k in range(1, side)]
    return out


def loft(name, rings, mat, parent=None, cap_top=True, cap_bottom=True):
    """rings: list of (hx, hy, radius, z, y_shift), bottom to top."""
    verts, faces = [], []
    n = None
    for hx, hy, r, z, sy in rings:
        ring = rounded_rect(hx, hy, r)
        n = len(ring)
        verts += [(x, y + sy, z) for x, y in ring]
    for k in range(len(rings) - 1):
        a, b = k * n, (k + 1) * n
        faces += [(a + i, a + (i + 1) % n, b + (i + 1) % n, b + i) for i in range(n)]
    if cap_bottom:
        faces.append(tuple(reversed(range(n))))
    if cap_top:
        faces.append(tuple(range((len(rings) - 1) * n, len(rings) * n)))
    return obj_from(name, verts, faces, mat, parent)


def cap_top_z(w, x, y, h=KEY_H, dish=0.055, scale=1.0):
    hx, hy = (w / 2 - 0.17) * scale, 0.33 * scale
    d = min(1, max(abs(x) / hx, abs(y - 0.03 * scale) / hy))
    return h - dish * (1 - d * d)


_caps = {}


def keycap(name, mat, w=1.0, h=KEY_H, parent=None, scale=1.0, dish=0.055, soft=0.055):
    sig = (mat.name, w, h, scale, dish, soft)
    if sig in _caps:
        ob = bpy.data.objects.new(name, _caps[sig])
        bpy.context.collection.objects.link(ob)
        ob.parent = parent
        return ob
    b = (w / 2 - 0.035) * scale, 0.465 * scale
    t = (w / 2 - 0.17) * scale, 0.33 * scale
    rings = [(b[0] - .012, b[1] - .012, .07 * scale, 0, 0)]
    steps = 9
    for i in range(steps):
        k = i / (steps - 1)
        z = 0.012 + (h - soft - 0.012) * k
        e = k ** 1.12
        rings.append((b[0] + (t[0] + soft * .8 - b[0]) * e, b[1] + (t[1] + soft * .8 - b[1]) * e,
                      (.075 + .05 * k) * scale, z, .03 * k * scale))
    for i in range(1, 7):
        a = math.pi / 2 * i / 6
        rings.append((t[0] + soft * .8 * math.cos(a), t[1] + soft * .8 * math.cos(a),
                      (.125 + .02) * scale, h - soft + soft * math.sin(a), .03 * scale))
    for i in range(1, 12):
        s = 1 - i / 11.5
        rings.append((t[0] * s, t[1] * s, .14 * s * scale, h - dish * (1 - s * s), .03 * scale))
    ob = loft(name, rings, mat, parent)
    _caps[sig] = ob.data
    return ob


def label(name, body, size, mat, parent, loc, w=1.0, font="Baloo2-ExtraBold.ttf",
          dish=True, h=KEY_H, scale=1.0, depth=0.0, rot=None):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.font = bpy.data.fonts.load(str(HERE / "fonts" / font), check_existing=True)
    cu.size = size
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.extrude = depth
    cu.resolution_u = 6
    tmp = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    if dish:
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        for _ in range(3):
            long = [e for e in bm.edges if e.calc_length() > 0.04]
            if not long:
                break
            bmesh.ops.subdivide_edges(bm, edges=long, cuts=1)
            bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
        for v in bm.verts:
            v.co.x += loc[0]
            v.co.y += loc[1]
            v.co.z = cap_top_z(w, v.co.x, v.co.y, h, scale=scale) + 0.0035
        bm.to_mesh(me)
        bm.free()
    else:
        ob.location = loc
        if rot:
            ob.rotation_euler = rot
    me.materials.clear()
    me.materials.append(mat)
    ob.parent = parent
    return ob


def prim(kind, name, mat, parent=None, loc=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0), **kw):
    bm = bmesh.new()
    if kind == "sphere":
        bmesh.ops.create_uvsphere(bm, u_segments=kw.get("seg", 32), v_segments=kw.get("seg", 32) // 2, radius=1)
    elif kind == "cyl":
        bmesh.ops.create_cone(bm, cap_ends=True, segments=kw.get("seg", 40), radius1=kw.get("r1", 1),
                              radius2=kw.get("r2", 1), depth=1)
    elif kind == "box":
        bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
    bev = kw.get("bevel", 0)
    if bev:
        edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > 0.6]
        bmesh.ops.bevel(bm, geom=edges, offset=bev, segments=kw.get("bseg", 3), affect="EDGES", profile=0.5)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    try:
        me.set_sharp_from_angle(angle=math.radians(38))
    except AttributeError:
        pass
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    ob.rotation_euler = rot
    bpy.context.collection.objects.link(ob)
    if parent:
        ob.parent = parent
    return ob


def tube(name, pts, r, mat, parent=None, seg=12, closed=False, round_ends=True):
    """Sweep a circle along pts with parallel transport."""
    pts = [Vector(p) for p in pts]
    n = len(pts)
    verts, faces = [], []
    tan = (pts[1] - pts[0]).normalized()
    side = tan.orthogonal().normalized()
    radii = [r] * n
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        q = tan.rotation_difference(t)
        side = (q @ side).normalized()
        tan = t
        up = t.cross(side)
        for k in range(seg):
            a = math.tau * k / seg
            verts.append(tuple(p + (side * math.cos(a) + up * math.sin(a)) * radii[i]))
    for i in range(n - 1):
        a, b = i * seg, (i + 1) * seg
        faces += [(a + k, a + (k + 1) % seg, b + (k + 1) % seg, b + k) for k in range(seg)]
    faces += [tuple(reversed(range(seg))), tuple(range((n - 1) * seg, n * seg))]
    ob = obj_from(name, verts, faces, mat, parent)
    if round_ends:
        for i, p in ((0, pts[0]), (1, pts[-1])):
            prim("sphere", f"{name}_end{i}", mat, parent, p, (r, r, r), seg=16)
    return ob


# -------------------------------------------------------------------- board
def key_empty(name, x, y, root):
    """No two switches hold a cap at quite the same height or angle."""
    j = lambda a: rng.uniform(-a, a)
    k = empty(f"key_{name}", (x + j(.010), y + j(.010), KEY_Z + j(.018)), root)
    k.rotation_euler = (j(.030), j(.034) * (.3 if name == "hello" else 1), j(.020) * (.3 if name == "hello" else 1))
    k["rest"] = (*k.location, *k.rotation_euler)
    return k


def build_board(m):
    root = empty("board")
    loft("case", [(3.74, 1.74, .30, -.24, 0), (3.80, 1.80, .32, -.19, 0), (3.80, 1.80, .32, .22, 0),
                  (3.77, 1.77, .31, .27, 0), (3.70, 1.70, .27, .285, 0), (3.61, 1.61, .20, .27, 0),
                  (3.58, 1.58, .17, .23, 0), (3.58, 1.58, .17, .0, 0)], m["case"], root)
    prim("box", "plate", m["plate"], root, (0, 0, 0.0), (7.12, 3.12, .06))
    for r, y in enumerate(ROWS):
        for c, x in enumerate(COLS):
            if r == 2 and c > 4:
                continue
            xx = 2 if r == 2 and c == 4 else x
            build_switch(m, root, xx, y, detailed=(r == 0 and c == 0), tag=f"{r}{c}")

    for i, ch in enumerate("SARANSH"):
        k = key_empty(f"r1_{i}", COLS[i], ROWS[1], root)
        keycap(f"cap_r1_{i}", m["alpha"], parent=k)
        label(f"leg_r1_{i}", ch, .52, m["legend"], k, (0, .03))
    for i, ch in enumerate("BAID"):
        k = key_empty(f"r2_{i}", COLS[i], ROWS[2], root)
        keycap(f"cap_r2_{i}", m["alpha"], parent=k)
        label(f"leg_r2_{i}", ch, .52, m["legend"], k, (0, .03))
    k = key_empty("hello", 2, ROWS[2], root)
    keycap("cap_hello", m["accent"], w=3, parent=k)
    label("leg_hello", "say hello", .36, m["legend_light"], k, (-.52, .02), w=3, font="Baloo2-SemiBold.ttf")

    builders = [key_trustgate, key_cardkholo, key_rooms, key_alpha, key_llm, key_lucky]
    for i, (name, fn) in enumerate(zip(PROJECTS, builders)):
        k = key_empty(name, COLS[i + 1], ROWS[0], root)
        fn(m, k)
    return root


def build_switch(m, root, x, y, detailed, tag):
    if not detailed:
        prim("box", f"sw_{tag}", m["switch"], root, (x, y, .09), (.70, .70, .14))
        return
    s = empty("home", (x, y, 0), root)
    loft("sw_body", [(.37, .37, .05, .02, 0), (.37, .37, .05, .10, 0), (.29, .29, .06, .30, 0),
                     (.27, .27, .05, .32, 0)], m["switch"], s)
    prim("box", "stem_a", m["stem"], s, (0, 0, .40), (.23, .075, .22), bevel=.012)
    prim("box", "stem_b", m["stem"], s, (0, 0, .40), (.075, .23, .22), bevel=.012)
    prim("cyl", "stem_c", m["stem"], s, (0, 0, .33), (.155, .155, .07), bevel=.015)
    prim("box", "led", m["glow"], s, (0, .33, .12), (.20, .05, .05), bevel=.01)


# ------------------------------------------------------- six sculpted keys
def pedestal(m, k, name, mat, h=.34):
    """A low keycap with a flat tray top for a sculpture to sit on."""
    keycap(f"cap_{name}", m[mat], h=h, parent=k, dish=.02, soft=.05)
    return h - .018


def key_trustgate(m, k):
    """A rupee coin under glass: the agent can see it and can't touch it."""
    z = pedestal(m, k, "trustgate", "base")
    prim("cyl", "tg_ring", m["brass"], k, (0, .03, z + .025), (.31, .31, .06), bevel=.015, seg=56)
    coin = empty("tg_coin", (0, .03, z + .235), k)
    coin.rotation_euler = (math.radians(-14), 0, math.radians(14))
    prim("cyl", "tg_coin_m", m["brass"], coin, (0, 0, 0), (.165, .165, .045),
         (math.pi / 2, 0, 0), bevel=.01, seg=48)
    prim("cyl", "tg_coin_in", m["wax"], coin, (0, -.0235, 0), (.132, .132, .003), (math.pi / 2, 0, 0), seg=48)
    label("tg_rs", "₹", .25, m["esc_dark"], coin, (0, -.027, .008), dish=False, depth=.004,
          rot=(math.pi / 2, 0, 0), font="Baloo2-Rupee.ttf")
    verts, faces = [], []
    seg, rings = 48, 14
    prof = [(.275, 0), (.275, .16)] + [(.275 * math.cos(a), .16 + .275 * math.sin(a))
                                       for a in [math.pi / 2 * i / rings for i in range(1, rings)]]
    for r, h in prof:
        verts += [(r * math.cos(math.tau * i / seg), r * math.sin(math.tau * i / seg), h) for i in range(seg)]
    top = len(verts)
    verts.append((0, 0, .435))
    for j in range(len(prof) - 1):
        faces += [(j * seg + i, j * seg + (i + 1) % seg, (j + 1) * seg + (i + 1) % seg, (j + 1) * seg + i)
                  for i in range(seg)]
    last = (len(prof) - 1) * seg
    faces += [(last + i, last + (i + 1) % seg, top) for i in range(seg)]
    dome = obj_from("tg_dome", verts, faces, m["glass"], k)
    dome.location = (0, .03, z + .05)
    mod = dome.modifiers.new("t", "SOLIDIFY")
    mod.thickness = .012


def key_cardkholo(m, k):
    """A sealed wedding card."""
    z = pedestal(m, k, "cardkholo", "accent")
    card = empty("ck_card", (0, .03, z + .05), k)
    card.rotation_euler = (math.radians(12), 0, math.radians(-9))
    prim("box", "ck_body", m["crimson"], card, (0, 0, .0), (.62, .46, .06), bevel=.012)
    prim("box", "ck_edge", m["wax"], card, (0, 0, .031), (.56, .40, .004))
    prim("box", "ck_face", m["crimson"], card, (0, 0, .034), (.535, .375, .004))
    slip = empty("ck_slip", (0, .02, .026), card)
    prim("box", "ck_paper", m["cream"], slip, (0, 0, 0), (.36, .22, .003))
    label("ck_apk", ".apk", .17, m["del_ink"], slip, (0, .005, .003), dish=False)
    # The flap is modelled around its hinge so opening it is one rotation.
    hinge = empty("ck_hinge", (0, .1875, .042), card)
    top = [(-.2675, 0, .004), (.2675, 0, .004), (0, -.2325, .016)]
    obj_from("ck_flap", top + [(x, y, z - .008) for x, y, z in top],
             [(2, 1, 0), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)], m["crimson"], hinge, smooth=False)
    tube("ck_l1", [top[0], top[2]], .006, m["wax"], hinge, seg=6, round_ends=False)
    tube("ck_l2", [top[1], top[2]], .006, m["wax"], hinge, seg=6, round_ends=False)
    pts = [(.078 * (1 + .07 * math.sin(7 * a)) * math.cos(a), .078 * (1 + .07 * math.sin(5 * a + 1)) * math.sin(a))
           for a in [math.tau * i / 40 for i in range(40)]]
    oy = -.2275
    v = [(x, y + oy, .010) for x, y in pts] + [(x * .97, y * .97 + oy, .036) for x, y in pts] + \
        [(x * .74, y * .74 + oy, .040) for x, y in pts] + [(x * .70, y * .70 + oy, .032) for x, y in pts]
    f = [(r * 40 + i, r * 40 + (i + 1) % 40, (r + 1) * 40 + (i + 1) % 40, (r + 1) * 40 + i)
         for r in range(3) for i in range(40)] + [tuple(range(120, 160))]
    obj_from("ck_seal", v, f, m["wax"], hinge)


def key_rooms(m, k):
    """Two telephones with a wall between them and one tangled cord."""
    z = pedestal(m, k, "rooms", "slate")
    prim("box", "sr_wall", m["cream"], k, (0, .08, z + .17), (.035, .46, .34), bevel=.012)
    for tag, x, mat, turn in (("a", -.215, "stem", .14), ("b", .215, "shoe", -.14)):
        ph = empty(f"sr_phone_{tag}", (x, .06, z), k)
        ph.rotation_euler = (0, 0, turn)
        loft(f"sr_body_{tag}", [(.145, .150, .045, 0, 0), (.145, .150, .045, .05, 0), (.095, .085, .035, .17, .02),
                                (.085, .075, .030, .18, .02)], m[mat], ph)
        dial = empty(f"sr_dial_{tag}", (0, -.121, .104), ph)
        dial.rotation_euler = (math.radians(62), 0, 0)
        prim("cyl", f"sr_plate_{tag}", m["switch"], dial, (0, 0, 0), (.066, .066, .016), seg=32, bevel=.004)
        for i in range(8):
            t = math.tau * (i + .5) / 10 + .6
            prim("sphere", f"sr_hole_{tag}{i}", m["cream"], dial, (.045 * math.cos(t), .045 * math.sin(t), .008), (.0095, .0095, .004), seg=10)
        hand = empty(f"sr_{tag}", (0, .02, .205), ph)
        tube(f"sr_grip_{tag}", [(-.115 + .23 * i / 12, 0, .035 * math.sin(math.pi * i / 12)) for i in range(13)], .030, m[mat], hand, seg=14)
        for e in (-.115, .115):
            prim("cyl", f"sr_cup_{tag}{e}", m[mat], hand, (e, 0, -.012), (.046, .046, .062), bevel=.014, seg=28)
    # A coiled cord out of one phone, round a loop in front of the wall, into the other.
    path = []
    for i in range(241):
        t = i / 240
        a = math.tau * max(0, min(1, (t - .30) / .40))
        path.append(Vector((-.30 + .60 * t - .115 * math.sin(a), -.115 - .135 * math.sin(math.pi * t) ** .6 + .02 * math.sin(a),
                            z + .034 + .062 * (1 - math.cos(a)))))
    pts = []
    for i, p in enumerate(path):
        t = (path[min(i + 1, 240)] - path[max(i - 1, 0)]).normalized()
        side = t.cross(Vector((0, 1, .2))).normalized()
        w = math.tau * 26 * i / 240
        pts.append(p + (side * math.cos(w) + t.cross(side) * math.sin(w)) * .021)
    tube("sr_cord", pts, .0085, m["cable"], k, seg=6)


def key_alpha(m, k):
    """A hopeful wire that climbs, then ends exactly as high as it began."""
    z = pedestal(m, k, "alpha", "violet")
    prim("box", "al_base", m["brass"], k, (0, .03, z + .015), (.66, .20, .035), bevel=.01)
    pts = []
    for i in range(90):
        t = i / 89
        hump = math.exp(-((t - .46) / .17) ** 2) * .34
        wob = .028 * math.sin(t * 41) * (1 - .3 * t) + .016 * math.sin(t * 77)
        pts.append((-.29 + .58 * t, .03, z + .10 + hump + wob * (1 if .02 < t < .98 else 0)))
    tube("al_wire", pts, .017, m["steel"], k, seg=10)
    prim("sphere", "al_ball", m["accent"], k, (.29, .03, z + .105), (.058, .058, .058), seg=28)
    for x in (-.29, .29):
        prim("cyl", f"al_post{x}", m["steel"], k, (x, .03, z + .065), (.012, .012, .08), seg=12)


def key_llm(m, k):
    """A laptop holding up a weight that's nearly too much for it."""
    z = pedestal(m, k, "llm", "alpha")
    lap = empty("ll_lap", (0, .02, z), k)
    prim("box", "ll_deck", m["steel"], lap, (0, -.05, .018), (.54, .34, .03), bevel=.012)
    prim("box", "ll_keys", m["switch"], lap, (0, -.03, .0345), (.46, .16, .004))
    prim("box", "ll_pad", m["plate"], lap, (0, -.165, .0345), (.16, .07, .004))
    lid = empty("ll_lid", (0, .125, .03), lap)
    lid.rotation_euler = (math.radians(-17), 0, 0)
    prim("box", "ll_back", m["steel"], lid, (0, 0, .18), (.54, .022, .36), bevel=.01)
    prim("box", "ll_scr", m["screen"], lid, (0, -.012, .185), (.48, .004, .29))
    prim("sphere", "ll_e1", m["eye"], lid, (-.07, -.015, .20), (.022, .006, .030), seg=16)
    prim("sphere", "ll_e2", m["eye"], lid, (.07, -.015, .20), (.022, .006, .030), seg=16)
    tube("ll_mouth", [(-.03 + .06 * i / 8, -.0165, .135 - .012 * math.sin(math.pi * i / 8)) for i in range(9)],
         .005, m["eye"], lid, seg=6)
    w = empty("ll_weight", (0, .115, .385), lap)
    prim("cyl", "ll_w1", m["slate"], w, (0, 0, .055), (.135, .135, .10), r2=.78, bevel=.018, seg=40)
    tube("ll_w2", [(.055 * math.cos(a), 0, .10 + .062 * math.sin(a)) for a in
                   [math.pi * i / 14 for i in range(15)]], .015, m["slate"], w, seg=10)


def key_lucky(m, k):
    """A die that only ever lands on six."""
    z = pedestal(m, k, "lucky", "base")
    prim("box", "lg_tray", m["brass"], k, (0, .03, z + .012), (.62, .56, .035), bevel=.012)
    r = .205
    die = empty("lg_die", (0, .04, z + .03 + r), k)
    die.rotation_euler = (0, 0, math.radians(-24))
    prim("box", "lg_cube", m["cream"], die, (0, 0, 0), (2 * r, 2 * r, 2 * r), bevel=.05, bseg=5)
    q = .100
    spots = {1: [(0, 0)], 2: [(-q, q), (q, -q)], 3: [(-q, q), (0, 0), (q, -q)],
             4: [(-q, -q), (-q, q), (q, -q), (q, q)], 5: [(-q, -q), (-q, q), (0, 0), (q, -q), (q, q)],
             6: [(-q, -q), (0, -q), (q, -q), (-q, q), (0, q), (q, q)]}
    flat, deep = .036, .007
    for n, at, size in ((6, lambda u, v: (u, v, r), (flat, flat, deep)), (1, lambda u, v: (u, v, -r), (flat, flat, deep)),
                        (2, lambda u, v: (u, -r, v), (flat, deep, flat)), (5, lambda u, v: (u, r, v), (flat, deep, flat)),
                        (3, lambda u, v: (r, u, v), (deep, flat, flat)), (4, lambda u, v: (-r, u, v), (deep, flat, flat))):
        for i, (u, v) in enumerate(spots[n]):
            prim("sphere", f"lg_{n}{i}", m["accent" if n == 6 else "legend"], die, at(u, v), size, seg=20)


# ---------------------------------------------------------------------- Esc
ESC_S = 1.18
ESC_H = .78


def build_esc(m):
    """Esc, a keycap that would rather be anywhere else. Origin at the soles."""
    root = empty("esc")
    body = empty("esc_body", (0, 0, .33), root)
    keycap("esc_cap", m["esc"], h=ESC_H, parent=body, scale=ESC_S, dish=.07, soft=.10)
    label("esc_legend", "esc", .34, m["esc_dark"], body, (0, .05), h=ESC_H, scale=ESC_S)

    def front(z):  # y of the front face at height z
        k = max(0, min(1, z / (ESC_H - .1))) ** 1.12
        return -(0.465 + (0.33 + .08 - 0.465) * k) * ESC_S + .03 * k * ESC_S
    lean = math.atan2(front(.5) - front(.1), .4)
    for s, tag in ((-1, "l"), (1, "r")):
        eye = empty(f"esc_eye_{tag}", (s * .165, front(.36) + .012, .36), body)
        eye.rotation_euler = (-lean, 0, s * .08)
        prim("sphere", f"esc_ball_{tag}", m["eye"], eye, (0, 0, 0), (.078, .042, .098), seg=36)
        prim("sphere", f"esc_hi_{tag}", m["shine"], eye, (-.024, -.036, .038), (.024, .012, .028), seg=20)
        prim("sphere", f"esc_lo_{tag}", m["shine"], eye, (.026, -.036, -.036), (.011, .008, .012), seg=16)
        ch = prim("sphere", f"esc_cheek_{tag}", m["blush"], body, (s * .325, front(.245) + .010, .245),
                  (.062, .014, .038), (-lean, 0, s * .15), seg=24)
        ch.name = f"esc_cheek_{tag}"
        arm = empty(f"esc_arm_{tag}", (s * .475, -.02, .33), body)
        tube(f"esc_armm_{tag}", [(0, 0, 0), (s * .07, -.012, -.05), (s * .115, -.03, -.13), (s * .12, -.05, -.20)],
             .056, m["esc"], arm, seg=16)
        leg = empty(f"esc_leg_{tag}", (s * .21, -.20, .40), root)
        tube(f"esc_legm_{tag}", [(0, 0, 0), (0, -.01, -.15), (0, -.02, -.31)], .072, m["esc"], leg, seg=16)
        prim("sphere", f"esc_shoe_{tag}", m["shoe"], leg, (0, -.10, -.30), (.125, .185, .095), seg=28)
        prim("cyl", f"esc_sole_{tag}", m["sole"], leg, (0, -.10, -.372), (.124, .186, .05), bevel=.016, seg=40)
    smile = [(-.052 + .104 * i / 14, front(.245) - .004, .262 - .030 * math.sin(math.pi * i / 14)) for i in range(15)]
    tube("esc_smile", smile, .0125, m["esc_dark"], body, seg=10)
    return root


# ---------------------------------------------------------------------- DEL
def build_del(m):
    """What Esc was escaping from. Lives under the empty switch."""
    m["del"] = material("del", "#15131c", rough=.30, bump=.5, bump_scale=30, coat=.6)
    m["maw"] = material("maw", "#3a0410", rough=.35, coat=.8)
    m["tooth"] = material("tooth", "#f6ecd2", rough=.28, sss=.2, coat=.4)
    m["ember"] = material("ember", "#ff3b1f", emission="#ff3b1f", strength=9)

    m["ember_core"] = material("ember_core", "#ffe08a", emission="#ffd36b", strength=14)
    root = empty("del")
    sc, h = 1.55, 1.15
    keycap("del_cap", m["del"], h=h, parent=root, scale=sc, dish=.09, soft=.12)
    label("del_legend", "del", .46, m["del_ink"], root, (0, .05), h=h, scale=sc)

    def front(x, z):
        k = max(0, min(1, z / (h - .12))) ** 1.12
        return -(0.465 + (0.33 + .096 / sc - 0.465) * k) * sc + .03 * k * sc
    lean = math.atan2(front(0, .8) - front(0, .2), .6)
    for s, tag in ((-1, "l"), (1, "r")):
        eye = empty(f"del_eye_{tag}", (s * .27, front(0, .80) + .005, .80), root)
        eye.rotation_euler = (-lean, -s * .42, 0)
        prim("sphere", f"del_e_{tag}", m["ember"], eye, (0, 0, 0), (.155, .035, .075), seg=32)
        prim("sphere", f"del_c_{tag}", m["ember_core"], eye, (-s * .02, -.022, -.005), (.060, .022, .050), seg=24)
        prim("sphere", f"del_p_{tag}", m["del"], eye, (-s * .02, -.040, -.005), (.012, .010, .046), seg=16)
        prim("box", f"del_b_{tag}", m["del"], eye, (0, -.02, .075), (.36, .10, .07), bevel=.02)
    # A maw that hangs open: a dark hollow ringed with uneven teeth.
    jaw = empty("del_jaw", (0, front(0, .34) - .004, .36), root)
    jaw.rotation_euler = (-lean, 0, 0)
    prim("sphere", "del_maw", m["maw"], jaw, (0, .02, 0), (.44, .05, .23), seg=40)
    r = random.Random(3)
    for row, sign in (("u", 1), ("d", -1)):
        n = 9 if row == "u" else 8
        for i in range(n):
            x = -.36 + .72 * i / (n - 1)
            edge = .23 * math.sqrt(max(0, 1 - (x / .44) ** 2))
            length = (.17 + .07 * r.random()) * (1.35 if i in (1, n - 2) else 1) * (.75 + edge)
            prim("cyl", f"del_t_{row}{i}", m["tooth"], jaw, (x, -.035, sign * (edge - length * .42)),
                 (.052, .040, length), (0 if sign < 0 else math.pi, (r.random() - .5) * .22, 0), r2=.04, seg=14)
    for s, tag in ((-1, "l"), (1, "r")):  # claws over the rim
        for i in range(3):
            tube(f"del_claw_{tag}{i}", [(s * (.62 + .10 * i), -.50, .30), (s * (.64 + .11 * i), -.74, .28),
                                        (s * (.63 + .11 * i), -.88, .12)], .048 - .006 * i, m["del"], root, seg=12)
            prim("cyl", f"del_nail_{tag}{i}", m["tooth"], root, (s * (.63 + .11 * i), -.90, .04), (.034, .034, .15),
                 (math.pi, 0, 0), r2=.05, seg=12)
    return root


# --------------------------------------------------------------- the rest
def build_cable(m):
    pts = [(2.35, 1.7, -.10), (2.35, 1.95, -.10), (2.36, 2.15, -.12)]
    turns, seg = 15, 14
    for i in range(turns * seg):
        t = i / (turns * seg)
        a = math.tau * turns * t
        pts.append((2.36 + 2.6 * t + .0 * t, 2.45 + .19 * math.sin(a) + .25 * t, -.045 + .19 * math.cos(a)))
    pts += [(5.1, 2.72, -.17), (5.7, 2.6, -.185), (7.5, 2.4, -.185), (10, 3.2, -.185)]
    tube("cable", pts, .052, m["cable"], None, seg=10)
    prim("box", "plug", m["steel"], None, (2.35, 1.86, -.10), (.34, .20, .16), bevel=.03)


def build_desk(m):
    prim("box", "desk", m["wood"], None, (0, 0, -.24 - .5), (60, 40, 1))


def build(with_esc=True):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _caps.clear()
    rng.seed(11)
    m = make_materials()
    build_desk(m)
    build_board(m)
    build_cable(m)
    esc = build_esc(m) if with_esc else None
    return m, esc


# ------------------------------------------------------------------ lighting
def area(name, loc, target, size, power, color, size_y=None):
    li = bpy.data.lights.new(name, "AREA")
    li.shape = "RECTANGLE"
    li.size, li.size_y = size, size_y or size
    li.energy = power
    li.color = srgb(color)
    ob = bpy.data.objects.new(name, li)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(ob)
    return ob


def light(theme, m):
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    if theme == "day":
        bg.inputs[0].default_value = (*srgb("#cfe2ff"), 1)
        bg.inputs[1].default_value = .55
        area("window", (-7, 5, 7), (0, 0, 0), 2.8, 1150, "#fff1dc", 4.0)
        area("fill", (6, -7, 6), (0, 0, 0), 7, 170, "#dbe8ff")
    else:
        bg.inputs[0].default_value = (*srgb("#33457d"), 1)
        bg.inputs[1].default_value = .55
        area("lamp", (-4.4, 1.2, 5.2), (-.6, .1, 0), 1.0, 370, "#ffdcb4")
        area("moon", (7, 5, 6), (0, 0, 0), 5, 260, "#8fa8ff")
        area("front", (0, -9, 5), (0, 0, .4), 6, 90, "#ffe0c8")


def camera(loc=(0.0, -13.2, 11.6), target=(0.0, .42, .10), lens=66, fstop=4.0):
    cam = bpy.data.cameras.new("cam")
    ob = bpy.data.objects.new("cam", cam)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cam.lens = lens
    cam.dof.use_dof = True
    cam.dof.focus_distance = (Vector(target) - Vector(loc)).length
    cam.dof.aperture_fstop = fstop
    bpy.context.collection.objects.link(ob)
    bpy.context.scene.camera = ob
    return ob


def cycles(w, h, samples):
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = samples
    s.cycles.use_adaptive_sampling = True
    s.cycles.adaptive_threshold = .03
    s.cycles.use_denoising = True
    s.cycles.denoiser = "OPENIMAGEDENOISE"
    s.cycles.max_bounces = 7
    s.cycles.caustics_reflective = False
    s.cycles.caustics_refractive = False
    s.render.use_persistent_data = True
    s.render.resolution_x, s.render.resolution_y = w, h
    s.render.resolution_percentage = 100
    s.view_settings.view_transform = "AgX"
    for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            s.view_settings.look = look
            break
        except TypeError:
            pass
