"""Procedural surfaces with the flaws real things have.

Wood gets growth rings, pores, a knot, plank joints, scratches and a coffee ring.
Plastic gets moulding grain, uneven colour and tops polished by fingers.
Metal gets a blasted finish with the paint knocked off its rim.
"""


class Graph:
    """Just enough sugar to write shader maths in lines instead of screens."""

    def __init__(self, mat):
        self.nt = mat.node_tree
        self.p = self.nt.nodes["Principled BSDF"]
        co = self.nt.nodes.new("ShaderNodeTexCoord")
        self.pos = co.outputs["Object"]
        self.x, self.y, self.z = self.split(self.pos)

    def _in(self, sock, v):
        if hasattr(v, "is_output"):
            self.nt.links.new(v, sock)
        else:
            sock.default_value = v

    def split(self, v):
        n = self.nt.nodes.new("ShaderNodeSeparateXYZ")
        self._in(n.inputs[0], v)
        return n.outputs

    def vec(self, x, y, z=0.0):
        n = self.nt.nodes.new("ShaderNodeCombineXYZ")
        for s, v in zip(n.inputs, (x, y, z)):
            self._in(s, v)
        return n.outputs[0]

    def math(self, op, a, b=0.0, c=0.0):
        n = self.nt.nodes.new("ShaderNodeMath")
        n.operation = op
        for s, v in zip(n.inputs, (a, b, c)):
            self._in(s, v)
        return n.outputs[0]

    def add(self, a, b): return self.math("ADD", a, b)
    def mul(self, a, b): return self.math("MULTIPLY", a, b)

    def step(self, v, lo, hi, a=0.0, b=1.0):
        """Smoothly remap v from lo..hi to a..b."""
        n = self.nt.nodes.new("ShaderNodeMapRange")
        n.interpolation_type = "SMOOTHSTEP"
        for s, q in zip(n.inputs, (v, lo, hi, a, b)):
            self._in(s, q)
        return n.outputs[0]

    def noise(self, vec, scale=1.0, detail=2.0, rough=0.5):
        n = self.nt.nodes.new("ShaderNodeTexNoise")
        self._in(n.inputs["Vector"], vec)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        return n.outputs["Fac"]

    def mix(self, k, a, b, blend="MIX"):
        n = self.nt.nodes.new("ShaderNodeMix")
        n.data_type = "RGBA"
        n.blend_type = blend
        self._in(n.inputs[0], k)
        self._in(n.inputs[6], a)
        self._in(n.inputs[7], b)
        return n.outputs[2]

    def bump(self, height, strength, distance, below=None):
        n = self.nt.nodes.new("ShaderNodeBump")
        n.inputs["Strength"].default_value = strength
        n.inputs["Distance"].default_value = distance
        self._in(n.inputs["Height"], height)
        if below is not None:
            self._in(n.inputs["Normal"], below)
        return n.outputs["Normal"]

    def dist(self, cx, cy, sx=1.0, sy=1.0):
        dx = self.mul(self.math("SUBTRACT", self.x, cx), sx)
        dy = self.mul(self.math("SUBTRACT", self.y, cy), sy)
        return self.math("SQRT", self.add(self.mul(dx, dx), self.mul(dy, dy)))

    def out(self, color=None, rough=None, normal=None, metal=None):
        for name, v in (("Base Color", color), ("Roughness", rough), ("Normal", normal), ("Metallic", metal)):
            if v is not None:
                self._in(self.p.inputs[name], v)


def rgba(rgb):
    return (*rgb, 1)


def wood(mat, srgb):
    g = Graph(mat)
    row = g.add(g.mul(g.y, 1 / 4.4), .36)
    plank = g.math("FLOOR", row)
    edge = g.math("PINGPONG", row, .5)                       # 0 at every joint
    seam = g.step(edge, .0015, .0060, 1, 0)
    slide = g.mul(plank, 17.3)
    # Growth rings are the contour lines of a smooth, stretched height field; a knot is a bump in it.
    field = g.noise(g.vec(g.add(g.mul(g.x, .085), slide), g.mul(g.y, .42), g.mul(plank, 5.1)), 1.0, 1.5, .35)
    knot = g.dist(-1.15, 4.15, .62, 1.25)
    field = g.add(field, g.mul(g.math("EXPONENT", g.mul(knot, -2.6)), .55))
    wander = g.noise(g.vec(g.add(g.mul(g.x, .9), slide), g.mul(g.y, 5), 0), 1.0, 3)
    rings = g.math("FRACT", g.add(g.mul(field, 21), g.mul(wander, .55)))
    late = g.mul(g.step(rings, .30, .93), g.step(rings, .955, 1.0, 1, 0))
    fibre = g.noise(g.vec(g.add(g.mul(g.x, 1.6), slide), g.mul(g.y, 46), 2.0), 1.0, 4, .62)
    pores = g.step(g.noise(g.vec(g.add(g.mul(g.x, 3.2), slide), g.mul(g.y, 74), 7.0), 1.0, 1), .655, .72)
    tone = g.noise(g.vec(g.mul(g.x, .12), g.mul(plank, 9.7), 0), 1.0, 1)
    c = g.mix(g.step(tone, .25, .75), rgba(srgb("#cf9a63")), rgba(srgb("#bd8350")))
    c = g.mix(g.mul(late, .62), c, rgba(srgb("#8f5930")))
    c = g.mix(g.step(fibre, .35, .75, 0, .42), c, rgba(srgb("#9c6638")))
    c = g.mix(g.mul(pores, .55), c, rgba(srgb("#5f3718")))
    c = g.mix(g.step(knot, .10, .34, .82, 0), c, rgba(srgb("#4a2811")))
    c = g.mix(g.mul(seam, .92), c, rgba(srgb("#2a1509")))
    # A mug was here.
    d = g.dist(-5.05, 2.75)
    wet = g.noise(g.pos, 1.9, 3)
    ring = g.mul(g.step(g.math("ABSOLUTE", g.add(d, g.mul(wet, .07)), 0), .985, 1.03), g.step(d, 1.02, 1.10, 1, 0))
    drip = g.step(g.dist(-4.05, 3.62), .055, .075, 1, 0)
    stain = g.mul(g.add(g.mul(ring, g.step(wet, .36, .60, .15, 1)), drip), .50)
    c = g.mix(stain, c, rgba(srgb("#4e2710")))
    slant = g.vec(g.add(g.mul(g.x, .55), g.mul(g.y, .2)), g.mul(g.add(g.y, g.mul(g.x, .34)), 31), 4.4)
    scratch = g.step(g.noise(slant, 1.0, 0), .765, .80)
    c = g.mix(g.mul(scratch, .34), c, rgba(srgb("#e6bd8d")))
    polish = g.noise(g.vec(g.mul(g.x, .5), g.mul(g.y, .8)), 1.0, 3)
    rough = g.add(g.step(polish, .3, .7, .34, .50), g.mul(g.add(pores, scratch), .2))
    h = g.add(g.mul(late, .30), g.mul(fibre, .35))
    h = g.add(h, g.mul(g.add(pores, g.mul(scratch, .8)), -.55))
    h = g.add(h, g.mul(seam, -2.6))
    n = g.bump(g.noise(g.pos, .55, 1), .35, .10)             # the top was never quite flat
    g.out(c, rough, g.bump(h, .55, .012, n))


def plastic(mat, rgb, base_rough, worn=True):
    g = Graph(mat)
    info = g.nt.nodes.new("ShaderNodeObjectInfo").outputs["Random"]
    blotch = g.noise(g.vec(g.add(g.x, g.mul(info, 31)), g.y, g.z), 3.2, 2)
    darker = tuple(v * .84 for v in rgb)
    c = g.mix(g.add(g.step(blotch, .3, .75, 0, .55), g.mul(info, .35)), rgba(rgb), rgba(darker))
    specks = g.step(g.noise(g.vec(g.add(g.x, g.mul(info, 9)), g.y, g.z), 38, 0), .80, .83)
    c = g.mix(g.mul(specks, .35), c, rgba(tuple(v * .45 for v in rgb)))
    smudge = g.noise(g.vec(g.add(g.x, g.mul(info, 13)), g.y, g.z), 7, 4, .6)
    rough = g.add(base_rough, g.step(smudge, .3, .7, -.07, .09))
    if worn:  # fingers polish the middle of the dish first
        r = g.math("SQRT", g.add(g.mul(g.x, g.x), g.mul(g.y, g.y)))
        rough = g.math("SUBTRACT", rough, g.mul(g.mul(g.step(r, .06, .40, 1, 0), g.step(g.z, .36, .44)), .20))
    lumps = g.bump(g.noise(g.vec(g.add(g.x, g.mul(info, 5)), g.y, g.z), 4.2, 1), .45, .06)
    g.out(c, rough, g.bump(g.noise(g.pos, 78, 2, .6), .55, .013, lumps))


def painted_metal(mat, rgb, bare):
    g = Graph(mat)
    blotch = g.noise(g.pos, 1.3, 3)
    c = g.mix(g.step(blotch, .3, .7), rgba(rgb), rgba(tuple(v * .72 for v in rgb)))
    chips = g.add(g.noise(g.pos, 5.5, 4, .62), g.mul(g.noise(g.pos, 34, 1), .16))
    rim = g.mul(g.step(g.z, .235, .275), 1.0)
    foot = g.step(g.z, -.17, -.20)
    worn = g.mul(g.step(chips, .700, .716), g.add(g.mul(rim, 1.0), g.mul(foot, .7)))
    hair = g.step(g.noise(g.vec(g.mul(g.x, 2.2), g.mul(g.add(g.y, g.mul(g.x, .5)), 40), g.mul(g.z, 40)), 1.0, 0), .79, .815)
    c = g.mix(g.math("MAXIMUM", worn, g.mul(hair, .30)), c, rgba(bare))
    rough = g.add(g.step(g.noise(g.pos, 6, 4), .3, .7, .28, .46), g.mul(worn, -.08))
    n = g.bump(g.noise(g.pos, 2.1, 1), .22, .06)
    g.out(c, rough, g.bump(g.add(g.noise(g.pos, 120, 2), g.mul(worn, -1.3)), .30, .010, n), g.step(worn, 0, 1, .45, 1.0))
