"""When and how Esc hops. Plain Python, so the encoder can use it without Blender."""
import math

TRAVEL = 0.15                    # how far a pressed key sinks
TOP = 0.20 + 0.50 - 0.045        # height of a resting key's dished top
COLS = [i - 3 for i in range(7)]
HOP, LEAP, WAVE = 6, 11, 20
STOPS = [("r1_%d" % i, COLS[i], 0) for i in range(7)] + \
        [("r2_%d" % i, COLS[i], -1) for i in range(4)] + [("hello", 3.0, -1)]


def timeline():
    """[(start, length, from, to, kind)], looping back to the first stop."""
    out, f = [], 0
    for i in range(len(STOPS)):
        if i == len(STOPS) - 1:
            out.append((f, WAVE, i, i, "wave"))
            f += WAVE
        n = LEAP if i in (6, len(STOPS) - 1) else HOP
        out.append((f, n, i, (i + 1) % len(STOPS), "leap" if n == LEAP else "hop"))
        f += n
    return out, f


TL, TOTAL = timeline()


def smooth(t):
    t = max(0, min(1, t))
    return t * t * (3 - 2 * t)


def pose(frame):
    frame %= TOTAL
    st, n, a, b, kind = next(s for s in TL if s[0] <= frame < s[0] + s[1])
    t = (frame - st) / n
    (ka, ax, ay), (kb, bx, by) = STOPS[a], STOPS[b]
    # A key is a weight on a spring: it bottoms out with a shudder and tips towards the landing.
    since = (frame - st) / 12
    shudder = math.exp(-11 * since) * math.cos(34 * since)
    way = 1 if STOPS[a][1] >= STOPS[a - 1][1] else -1
    press = {ka: 1 + .16 * shudder}
    p_tip = {ka: (.030 * shudder, .085 * way * shudder)}
    p = dict(x=ax, y=ay, z=TOP - TRAVEL, yaw=0, squash=1, tuck=0, arms=0, blink=1, wave=0, roll=0, spin=0, tip=p_tip)
    p["z"] = TOP - TRAVEL * press[ka]
    if kind == "wave":
        p["wave"] = smooth(t * 5) * smooth((1 - t) * 5)
        p["wag"] = math.sin(t * math.tau * 3)
        p["roll"] = .07 * p["wave"] * math.sin(t * math.tau * 1.5)
        p["blink"] = .08 if n * .45 <= frame - st < n * .45 + 2 else 1
        p["squash"] = 1 + .03 * math.sin(t * math.tau * 3)
        return p, press
    # crouch, fly, land
    crouch = .20 if kind == "hop" else .16
    if t < crouch:
        k = t / crouch
        p["squash"] = 1 - .20 * math.sin(k * math.pi * .75)
        p["arms"] = -.3 * k
        return p, press
    u = (t - crouch) / (1 - crouch)
    e = u if kind == "leap" else smooth(u) * .35 + u * .65
    top = 1.05 if kind == "leap" else .55
    p["x"], p["y"] = ax + (bx - ax) * e, ay + (by - ay) * e
    p["z"] = TOP - TRAVEL * (1 - min(1, u * 4)) + 4 * top * u * (1 - u)
    p["squash"] = 1 + .13 * math.sin(u * math.pi) - .10 * max(0, u - .85) / .15
    p["tuck"] = math.sin(u * math.pi)
    p["arms"] = 1.9 * math.sin(u * math.pi) ** .7
    d = math.atan2(bx - ax, 2.2)
    p["yaw"] = d * math.sin(min(1, u * 1.4) * math.pi) * .8
    p["roll"] = -.10 * math.copysign(1, bx - ax) * math.sin(u * math.pi)
    if kind == "leap":
        p["spin"] = math.tau * smooth(u) * (-1 if bx < ax else 1)
        p["yaw"] = 0
    r = u * (1 - crouch) * n / 12                      # seconds since the key was let go
    ring = math.exp(-9 * r) * math.cos(25 * r)
    press = {ka: ring}
    p["tip"] = {ka: (-.05 * ring * (1 - math.exp(-20 * r)), .11 * math.copysign(1, bx - ax) * math.exp(-8 * r) * math.sin(25 * r))}
    if u > .9:
        press[kb] = (u - .9) * 6
        p["z"] -= TRAVEL * press[kb]
    return p, press
