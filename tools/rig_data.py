"""Skeleton, skin weights and animations of the mouse.

Pure numpy (no bpy), so the maths can be checked without Blender.
Everything is in glTF axes: +Y up, +Z is the face, +X is the mouse's left.
The source model is 1 unit tall and centred on the origin.
"""
import math
import numpy as np

FPS = 30

# name: (parent, head, tail)
BONES = {
    "root":    (None,    (0, -0.50, 0),     (0, -0.40, 0)),
    "hips":    ("root",  (0, -0.25, 0),     (0, -0.16, 0)),
    "spine":   ("hips",  (0, -0.16, 0),     (0, -0.02, 0)),
    "head":    ("spine", (0, -0.01, 0),     (0, 0.30, 0)),
    "tail":    ("hips",  (0, -0.27, -0.10), (0.20, -0.25, -0.16)),
    "arm.L":   ("spine", (0.14, -0.08, 0),  (0.29, -0.09, 0)),
    "hand.L":  ("arm.L", (0.29, -0.09, 0),  (0.45, -0.09, 0)),
    "arm.R":   ("spine", (-0.14, -0.08, 0), (-0.29, -0.09, 0)),
    "hand.R":  ("arm.R", (-0.29, -0.09, 0), (-0.45, -0.09, 0)),
    "thigh.L": ("hips",  (0.09, -0.25, 0),  (0.11, -0.36, 0)),
    "shin.L":  ("thigh.L", (0.11, -0.36, 0), (0.13, -0.49, 0.02)),
    "thigh.R": ("hips",  (-0.09, -0.25, 0), (-0.11, -0.36, 0)),
    "shin.R":  ("thigh.R", (-0.11, -0.36, 0), (-0.13, -0.49, 0.02)),
}


def smooth(edge0, edge1, x):
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def weights(P):
    """P: (n, 3) vertex positions -> {bone: (n,) weight}; each row sums to 1."""
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    W = {name: np.zeros(len(P)) for name in BONES}

    head = smooth(-0.035, 0.015, y)
    arm = smooth(0.13, 0.19, np.abs(x)) * smooth(-0.21, -0.17, y) * (1 - head)
    hand = smooth(0.27, 0.32, np.abs(x))
    tail = ((y > -0.40) & (y < -0.19) & ((z < -0.11) | (x > 0.185))).astype(float)
    leg = smooth(-0.23, -0.30, y) * (1 - tail)
    shin = smooth(-0.33, -0.39, y)
    left = smooth(-0.015, 0.015, x)

    W["head"] = head
    for side, s, m in (("L", left, x > 0), ("R", 1 - left, x <= 0)):
        W["arm." + side] = arm * (1 - hand) * m
        W["hand." + side] = arm * hand * m
        W["thigh." + side] = leg * (1 - shin) * s
        W["shin." + side] = leg * shin * s
    W["tail"] = tail
    body = np.clip(1 - head - arm - leg - tail, 0, 1)
    up = smooth(-0.22, -0.11, y)
    W["spine"] = body * up
    W["hips"] = body * (1 - up)
    total = sum(W.values())
    return {name: w / total for name, w in W.items()}


def pose(clip, u):
    """u in 0..1 -> ({bone: (rx, ry, rz) radians}, root offset (x, y, z)).

    Signs: rx < 0 swings a leg forward; left arm goes up with rz > 0,
    the right arm with rz < 0.
    """
    a = u * math.tau
    s, c = math.sin(a), math.cos(a)
    R = {}
    move = [0.0, 0.0, 0.0]

    def arms(up_l, up_r, fwd_l=0.0, fwd_r=0.0, bend=0.15):
        R["arm.L"] = (0, -fwd_l, up_l)
        R["arm.R"] = (0, fwd_r, -up_r)
        R["hand.L"] = (0, 0, bend)
        R["hand.R"] = (0, 0, -bend)

    def leg(side, thigh, knee, out=0.0):
        R["thigh." + side] = (thigh, 0, out if side == "L" else -out)
        R["shin." + side] = (knee, 0, 0)

    if clip == "idle":
        breathe = math.sin(a)
        arms(-0.75 + 0.06 * breathe, -0.75 + 0.06 * breathe)
        R["spine"] = (0.025 * breathe, 0, 0)
        R["head"] = (-0.02 * breathe, 0.12 * math.sin(a), 0.03 * c)
        R["tail"] = (0, 0.25 * s, 0)
        move[1] = 0.004 * breathe

    elif clip == "walk":  # stepping on top of the rolling wheel
        for side, phase in (("L", a), ("R", a + math.pi)):
            swing = math.sin(phase)
            lift = max(math.cos(phase), 0.0)  # in the air while going forward
            leg(side, -0.55 * swing - 0.25 * lift, 1.1 * lift, 0.05)
        arms(-0.12 + 0.17 * s, -0.12 - 0.17 * s, 0.25 * c, -0.25 * c)
        R["hips"] = (0, 0.12 * s, 0.05 * s)
        R["spine"] = (0.10, -0.14 * s, -0.05 * s)
        R["head"] = (-0.06 + 0.03 * math.cos(2 * a), 0.04 * s, -0.04 * s)
        R["tail"] = (0.1 * math.cos(2 * a), 0.4 * s, 0)
        move[0] = 0.012 * s
        move[1] = 0.022 * abs(c) - 0.01

    elif clip == "balance":  # about to fall: windmilling arms
        arms(0.35 + 0.6 * s, 0.35 - 0.6 * s, 0.5 * c, -0.5 * c, 0.3)
        leg("L", -0.3 + 0.15 * s, 0.6, 0.12)
        leg("R", -0.3 - 0.15 * s, 0.6, 0.12)
        R["spine"] = (0.12, 0, 0.14 * s)
        R["head"] = (-0.08, 0, -0.10 * s)
        R["tail"] = (0.3 * c, 0.6 * s, 0)
        move[1] = -0.025

    elif clip == "jump":  # crouch, tuck, land (plays once)
        tuck = math.sin(math.pi * u)
        arms(-0.2 + 1.1 * tuck, -0.2 + 1.1 * tuck)
        leg("L", -1.1 * tuck, 1.4 * tuck, 0.1 * tuck)
        leg("R", -0.7 * tuck, 1.2 * tuck, 0.1 * tuck)
        R["spine"] = (0.22 * tuck, 0, 0)
        R["head"] = (-0.20 * tuck, 0, 0)
        R["tail"] = (-0.5 * tuck, 0, 0)

    elif clip == "fall":  # tumbling through the air; the game turns the body
        arms(0.4 + 0.8 * s, 0.4 + 0.8 * c, 0.6 * c, 0.6 * s, 0.4)
        leg("L", -0.6 - 0.6 * s, 0.7 + 0.5 * c, 0.2)
        leg("R", -0.6 + 0.6 * s, 0.7 - 0.5 * c, 0.2)
        R["spine"] = (-0.18, 0, 0.08 * s)
        R["head"] = (-0.22, 0.2 * s, 0.1 * c)
        R["tail"] = (0.6 * s, 0.6 * c, 0)

    elif clip == "dazed":  # lying down, seeing stars
        twitch = max(math.sin(2 * a), 0.0) ** 4
        arms(0.15, 0.15, -0.15, -0.15, 0.25)
        leg("L", -0.25, 0.25, 0.28)
        leg("R", -0.35 - 0.3 * twitch, 0.45 + 0.4 * twitch, 0.28)
        R["head"] = (0.05 * s, 0.22 * s, 0.08 * c)
        R["tail"] = (0, 0.1 * s, 0)

    return R, tuple(move)


# name: (seconds, loops)
CLIPS = {
    "idle": (2.0, True),
    "walk": (0.7, True),
    "balance": (0.6, True),
    "jump": (0.8, False),
    "fall": (0.5, True),
    "dazed": (2.0, True),
}


def rotation(rx, ry, rz):
    cx, sx, cy, sy, cz, sz = (math.cos(rx), math.sin(rx), math.cos(ry),
                              math.sin(ry), math.cos(rz), math.sin(rz))
    X = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Y = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Z = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Z @ Y @ X
