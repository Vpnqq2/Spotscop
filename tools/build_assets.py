"""Penguin Slide asset kit. Stylized cartoon snow assets, exported one GLB each.

  blender -b --python-exit-code 1 -P tools/build_assets.py -- [--no-render] [--engine CYCLES] [--only pine,coin]
"""
import argparse
import json
import math
import os
import random
import sys

import bpy  # must be first: it makes bmesh and mathutils importable
import bmesh
from mathutils import Vector, noise

ap = argparse.ArgumentParser()
ap.add_argument("--no-render", action="store_true")
ap.add_argument("--render-only", action="store_true")
ap.add_argument("--engine", default="EEVEE")
ap.add_argument("--only", default="")
ARGS = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "kit")
PREVIEW = os.path.join(ROOT, "preview")
os.makedirs(OUT, exist_ok=True)
os.makedirs(PREVIEW, exist_ok=True)
TAU = math.tau


# ---------------------------------------------------------------- materials
def lin(hexcode):
    c = [int(hexcode[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]


# name: (colour stops, noise radius u, noise radius v, roughness, metallic, alpha, emission)
SPECS = {
    "snow": ([(0.3, "dbe8fb"), (0.55, "f4f8ff"), (0.75, "ffffff")], 1.2, 1.2, 0.6, 0, 1, 0),
    "ice": ([(0.3, "2f9fe6"), (0.47, "63cdfb"), (0.5, "e4fbff"), (0.53, "55c2f7"), (0.75, "8fe0ff")], .8, .8, .12, 0, 1, 0),
    "crystal": ([(0.3, "2aa4ee"), (0.48, "7ddcff"), (0.5, "f0feff"), (0.52, "6fd2ff"), (0.75, "a8ebff")], .9, .9, .08, 0, .86, 0),
    "water": ([(0.3, "1789dd"), (0.55, "4cc4f8"), (0.68, "e8fbff")], 2.5, .25, .1, 0, 1, 0),
    "rock": ([(0.3, "5c6788"), (0.5, "7a86a8"), (0.72, "9aa6c4")], 1.1, 1.1, .75, 0, 1, 0),
    "wood": ([(0.3, "7a3f1d"), (0.5, "a85d28"), (0.7, "c47a38")], 2.8, .15, .5, 0, 1, 0),
    "bark": ([(0.3, "4e2a17"), (0.55, "7a4526"), (0.75, "925832")], 2.5, .3, .8, 0, 1, 0),
    "pine": ([(0.3, "0f5a34"), (0.55, "1f8a46"), (0.75, "3cab55")], 2.0, 2.0, .65, 0, 1, 0),
    "gold": ([(0.3, "f2a90c"), (0.55, "ffc928"), (0.75, "ffe36a")], .5, .5, .22, 1, 1, 0),
    "iron": ([(0.3, "3b4256"), (0.7, "59617a")], 1, 1, .35, .8, 1, 0),
    "red": ([(0.3, "d8261f"), (0.7, "f03b2c")], .6, .6, .4, 0, 1, 0),
    "orange": ([(0.3, "f0620c"), (0.7, "ff8420")], .6, .6, .4, 0, 1, 0),
    "white": ([(0.3, "eef1f8"), (0.7, "ffffff")], .6, .6, .4, 0, 1, 0),
    "black": ([(0.3, "171a26"), (0.7, "262a3a")], .6, .6, .4, 0, 1, 0),
    "rope": ([(0.3, "c9b08a"), (0.7, "ead7b4")], 3, 3, .8, 0, 1, 0),
    "glow": ([(0.3, "ffc23a"), (0.7, "fff0a0")], .8, .8, .3, 0, 1, 2.5),
}
MATS = {}


def bake_texture(name, stops, ru, rv, size=256):
    """Noise + ColorRamp sampled on a torus (seamless), baked so it survives glTF export."""
    img = bpy.data.images.new("T_" + name, size, size, alpha=False)
    m = bpy.data.materials.new("bake_" + name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    new, link = nt.nodes.new, nt.links.new

    def math_node(op, src, value=None):
        n = new("ShaderNodeMath")
        n.operation = op
        link(src, n.inputs[0])
        if value is not None:
            n.inputs[1].default_value = value
        return n.outputs[0]

    uv = new("ShaderNodeTexCoord").outputs["UV"]
    sep = new("ShaderNodeSeparateXYZ")
    link(uv, sep.inputs[0])
    au, av = (math_node("MULTIPLY", sep.outputs[i], TAU) for i in (0, 1))
    comb = new("ShaderNodeCombineXYZ")
    link(math_node("MULTIPLY", math_node("COSINE", au), ru), comb.inputs[0])
    link(math_node("MULTIPLY", math_node("SINE", au), ru), comb.inputs[1])
    link(math_node("MULTIPLY", math_node("COSINE", av), rv), comb.inputs[2])
    nz = new("ShaderNodeTexNoise")
    nz.noise_dimensions = "4D"
    link(comb.outputs[0], nz.inputs["Vector"])
    link(math_node("MULTIPLY", math_node("SINE", av), rv), nz.inputs["W"])
    nz.inputs["Scale"].default_value = 1.6
    nz.inputs["Detail"].default_value = 3.0
    ramp = new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    while len(els) < len(stops):
        els.new(0.5)
    for el, (pos, col) in zip(els, stops):
        el.position, el.color = pos, lin(col)
    link(nz.outputs[0], ramp.inputs[0])
    emit = new("ShaderNodeEmission")
    link(ramp.outputs[0], emit.inputs[0])
    link(emit.outputs[0], new("ShaderNodeOutputMaterial").inputs[0])
    target = new("ShaderNodeTexImage")
    target.image = img
    nt.nodes.active = target
    bpy.ops.mesh.primitive_plane_add()
    plane = bpy.context.object
    plane.data.materials.append(m)
    bpy.ops.object.bake(type="EMIT", margin=2)
    bpy.data.objects.remove(plane)
    bpy.data.materials.remove(m)
    img.pack()
    return img


def mat(name):
    if name in MATS:
        return MATS[name]
    stops, ru, rv, rough, metal, alpha, glow = SPECS[name]
    img = bake_texture(name, stops, ru, rv)
    m = bpy.data.materials.new("M_" + name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if alpha < 1:
        bsdf.inputs["Alpha"].default_value = alpha
        if hasattr(m, "surface_render_method"):
            m.surface_render_method = "BLENDED"
        else:
            m.blend_method = "BLEND"
    if glow:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = glow
    MATS[name] = m
    return m


# ---------------------------------------------------------------- shape helpers
def obj_from_bm(bm, material, bevel=0.0, smooth=True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("m")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = smooth
    me.materials.append(mat(material))
    o = bpy.data.objects.new("part", me)
    bpy.context.collection.objects.link(o)
    if bevel:
        b = o.modifiers.new("bevel", "BEVEL")
        b.width, b.segments, b.limit_method = bevel, 2, "ANGLE"
        w = o.modifiers.new("wn", "WEIGHTED_NORMAL")
        w.keep_sharp = True
    return o


def box(pos, size, material, bevel=0.06, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    o = obj_from_bm(bm, material, min(bevel, min(size) * 0.3))
    o.location, o.rotation_euler = pos, rot
    return o


def cyl(pos, r1, r2, h, material, seg=16, bevel=0.04, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r1, radius2=r2, depth=h)
    o = obj_from_bm(bm, material, bevel)
    o.location, o.rotation_euler = pos, rot
    return o


def blob(pos, scale, material, rough=0.0, sub=3, seed=0, flat=True):
    """Rounded lump; rough displaces it with noise, flat squashes the underside."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1)
    offset = Vector((seed * 7.3, seed * 3.1, seed * 5.7))
    for v in bm.verts:
        v.co *= 1 + rough * noise.noise(v.co * 1.5 + offset) * 1.6
        if flat and v.co.z < -0.35:
            v.co.z = -0.35 + (v.co.z + 0.35) * 0.15
        v.co = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2]))
    o = obj_from_bm(bm, material)
    o.location = pos
    return o


def lathe(profile, material, seg=24, pos=(0, 0, 0), wave=0.0, lobes=9, bevel=0.0):
    """Revolves (radius, z) points; wave scallops the outline (pine tiers, snow)."""
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        ring = []
        for j in range(seg):
            a = TAU * j / seg
            k = 1 + wave * math.cos(a * lobes)
            ring.append(bm.verts.new((r * k * math.cos(a), r * k * math.sin(a), z - wave * 0.25 * math.cos(a * lobes) * r)))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for j in range(seg):
            bm.faces.new((a[j], a[(j + 1) % seg], b[(j + 1) % seg], b[j]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    o = obj_from_bm(bm, material, bevel)
    o.location = pos
    return o


def tube(points, radius, material, seg=8, taper=1.0):
    bm = bmesh.new()
    pts = [Vector(p) for p in points]
    rings = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        side = d.orthogonal().normalized()
        if rings:
            prev = rings[-1][0].co - pts[i - 1]
            side = (prev - d * prev.dot(d)).normalized()
        up = d.cross(side)
        r = radius * (1 + (taper - 1) * i / max(1, len(pts) - 1))
        rings.append([bm.verts.new(p + (side * math.cos(TAU * j / seg) + up * math.sin(TAU * j / seg)) * r) for j in range(seg)])
    for a, b in zip(rings, rings[1:]):
        for j in range(seg):
            bm.faces.new((a[j], a[(j + 1) % seg], b[(j + 1) % seg], b[j]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    return obj_from_bm(bm, material)


def prism(outline, depth, material, pos=(0, 0, 0), bevel=0.05):
    """Extrudes an (x, z) outline along Y."""
    bm = bmesh.new()
    front = [bm.verts.new((x, -depth / 2, z)) for x, z in outline]
    back = [bm.verts.new((x, depth / 2, z)) for x, z in outline]
    n = len(outline)
    bm.faces.new(front)
    bm.faces.new(list(reversed(back)))
    for i in range(n):
        bm.faces.new((front[i], back[i], back[(i + 1) % n], front[(i + 1) % n]))
    o = obj_from_bm(bm, material, bevel)
    o.location = pos
    return o


def snow_cap(src, min_up=0.45, thick=0.14):
    """A soft snow layer that follows the upward faces of another part."""
    bm = bmesh.new()
    bm.from_mesh(src.data)
    bm.normal_update()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < min_up], context="FACES")
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * 0.03
    o = obj_from_bm(bm, "snow")
    o.location, o.rotation_euler = src.location, src.rotation_euler
    s = o.modifiers.new("solid", "SOLIDIFY")
    s.thickness, s.offset = thick, 1.0
    sub = o.modifiers.new("sub", "SUBSURF")
    sub.levels = sub.render_levels = 1
    return o


def mound(x, y, r, z=0.0):
    return blob((x, y, z + r * 0.12), (r, r, r * 0.38), "snow", 0.12, 2, int(r * 10))


def rock(x, y, sx, sy, sz, seed=1, snow=True, z=0.0):
    o = blob((x, y, z + sz * 0.3), (sx, sy, sz), "rock", 0.22, 3, seed)
    if snow:
        snow_cap(o, 0.55, min(0.3, sz * 0.16))
    return o


def post(x, y, h, r=0.14, z=0.0):
    cyl((x, y, z + h / 2), r, r * 0.9, h, "wood", 10, 0.04)
    blob((x, y, z + h), (r * 1.35, r * 1.35, r * 0.9), "snow", 0.1, 2)


# ---------------------------------------------------------------- assets
def pine(h=4.0, seed=1):
    cyl((0, 0, h * 0.1), h * 0.07, h * 0.05, h * 0.2, "bark", 10)
    tiers = 4
    for i in range(tiers):
        z = h * (0.16 + 0.19 * i)
        r = h * (0.34 - 0.062 * i)
        top = z + h * 0.29
        lathe([(r * 0.55, z + h * .03), (r, z), (r * 0.62, z + h * 0.11), (0.04, top)], "pine", 36, wave=0.09)
        lathe([(r * 0.80, z + h * 0.075), (r * 0.66, z + h * 0.115), (0.05, top + h * .012)], "snow", 36, wave=0.13)
    mound(0, 0, h * 0.22)


def bush():
    for i, (x, y, r) in enumerate(((0, 0, .7), (.6, .1, .5), (-.55, -.1, .52))):
        o = blob((x, y, r * 0.55), (r, r, r * 0.8), "pine", 0.28, 3, i + 4)
        snow_cap(o, 0.7, 0.08)
    mound(0, 0, 1.2)


def bare_tree():
    tube([(0, 0, 0), (.05, 0, 1), (-.05, 0, 2), (.05, 0, 3.1)], 0.26, "bark", taper=0.25)
    for a, b, c in (((0, 0, 1.3), (-.6, 0, 1.8), (-1.1, .1, 2.6)), ((0, 0, 1.7), (.6, -.1, 2.2), (1.0, 0, 3.0)),
                    ((0, 0, 2.3), (-.4, .2, 2.8), (-.45, .2, 3.4)), ((.8, -.05, 2.6), (1.2, 0, 2.7), (1.4, 0, 3.0))):
        tube([a, b, c], 0.11, "bark", taper=0.3)
        blob(c, (.11, .11, .08), "snow", 0, 2)
    mound(0, 0, 0.9)


def rock_small():
    rock(0, 0, .8, .7, .6, 3)
    rock(.9, -.1, .45, .4, .32, 8)
    mound(0, 0, 1.3)


def rock_big():
    rock(0, 0, 1.6, 1.3, 1.5, 11)
    rock(1.3, -.5, .8, .7, .8, 5)
    mound(0, 0, 2.0)


def cliff():
    for i, (x, sx, sz) in enumerate(((-2.6, 2.0, 3.2), (0, 2.3, 4.4), (2.7, 1.9, 2.8))):
        rock(x, (i % 2) * 0.5, sx, 1.7, sz, i + 20)
        rock(x + .6, -1.3, sx * .45, .8, sz * .35, i + 30)
    mound(0, -.6, 4.0)


def mountain():
    for i, (x, y, z, r, h) in enumerate(((0, 0, 0, 7, 6), (-4, -1, 0, 4, 3.5), (4.5, 0, 0, 4.5, 3.8),
                                          (-.5, .6, 4, 4.8, 5), (.8, 1.0, 7.5, 3, 4.5))):
        rock(x, y, r, r * 0.85, h, i + 40, True, z)
    lathe([(1.9, 10.2), (1.2, 11.6), (.5, 13.0), (.03, 14.0)], "snow", 20, pos=(.8, 1.0, 0), wave=0.14, lobes=6)


def ice_crystal():
    random.seed(7)
    for x, y, r, h, tilt in ((0, 0, .5, 2.8, 0), (.55, -.1, .34, 1.8, .2), (-.55, 0, .36, 2.0, -.2),
                             (.15, -.5, .26, 1.1, .1), (-.3, .45, .3, 1.5, -.1)):
        cyl((x, y, h * 0.35), r, r * 0.85, h * 0.7, "crystal", 6, .06, (0, tilt, random.random()))
        cyl((x + math.sin(tilt) * h * .48, y, h * 0.35 + math.cos(tilt) * h * .5), r * .85, .02, h * .32, "crystal", 6, .03, (0, tilt, 0))
    mound(0, 0, 1.0)


def ice_block():
    box((0, 0, .8), (1.6, 1.6, 1.6), "crystal", 0.22)


def icicle():
    lathe([(.02, 0), (.18, .7), (.34, 1.4), (.5, 2.2), (.55, 2.35)], "crystal", 7, bevel=.05)


def ice_platform():
    box((0, 0, .3), (5, 3, .6), "ice", .16)
    for i in range(9):
        lathe([(.02, -.35 - (i % 3) * .12), (.14, 0)], "crystal", 6, pos=(-2.2 + i * .55, -1.4, .05))


def ice_ramp():
    top = [(y * 0.6, 1.8 * (y / 8) ** 2 + 0.22) for y in range(9)]
    prism([(0, 0)] + top + [(4.8, 0)], 3.2, "ice", bevel=.08)


def waterfall():
    for i, (x, z) in enumerate(((-2.3, 2.6), (2.3, 3.0))):
        rock(x, .5, 1.3, 1.3, z, i + 50)
    rock(0, 1.4, 2.0, 1.0, 3.2, 55)
    for i in range(7):
        x = -1.2 + i * .4
        tube([(x, .5, 4.1), (x, -.1, 3.9), (x, -.35, 3.0), (x * 1.08, -.5, 1.4), (x * 1.15, -.7, .2)], .27, "water", 10)
        blob((x * 1.2, -.9, .15), (.45, .4, .3), "snow", .2, 2, i)
    lathe([(2.0, 0), (1.9, .14)], "ice", 32, pos=(0, -1.0, 0), wave=.06, bevel=.04)


def cave():
    for i in range(9):
        a = math.pi * i / 8
        rock(math.cos(a) * 2.6, 0, 1.0, 1.2, .95, i + 60, i in (2, 3, 4, 5, 6), math.sin(a) * 2.5)
    lathe([(2.3, 0), (2.0, 1.6), (1.1, 2.5), (.05, 2.8)], "black", 24, pos=(0, 1.3, 0))
    mound(-2.8, -.4, 1.2)
    mound(2.8, -.4, 1.2)


def igloo():
    for row in range(5):
        a = row * math.radians(17)
        r, z, n = 2.2 * math.cos(a), 2.2 * math.sin(a), max(6, int(15 * math.cos(a)))
        for i in range(n):
            t = TAU * (i + row * .5) / n
            if row < 3 and abs(math.sin(t) + 1) < .12:
                continue
            box((r * math.cos(t), r * math.sin(t), z + .34), (.42, TAU * r / n * .96, .66), "ice", .1, (0, 0, t))
    blob((0, 0, 2.1), (.9, .9, .45), "snow", .05, 2)
    for i in range(7):
        a = math.pi * i / 6
        box((math.cos(a) * .9, -2.3, math.sin(a) * .9 + .15), (.45, .8, .45), "ice", .1, (0, -a, 0))
    lathe([(.85, 0), (.7, .65), (.05, .95)], "black", 20, pos=(0, -1.8, 0))
    mound(1.9, -1.2, .8)


def bridge():
    for i in range(14):
        y = -3.25 + i * .5
        box((0, y, .5 - .012 * y * y), (2.6, .44, .16), "wood", .04)
    for x in (-1.3, 1.3):
        ys = (-3.3, -1.1, 1.1, 3.3)
        for y in ys:
            post(x, y, 1.5 - .012 * y * y, .13)
        for a, b in zip(ys, ys[1:]):
            za, zb = 1.3 - .012 * a * a, 1.3 - .012 * b * b
            tube([(x, a, za), (x, (a + b) / 2, (za + zb) / 2 - .22), (x, b, zb)], .045, "rope")


def fence():
    for x in (-1.8, 0, 1.8):
        post(x, 0, 1.3, .15)
    for z in (.55, .95):
        box((0, 0, z), (3.7, .12, .16), "wood", .04)
    box((0, 0, 1.05), (3.4, .2, .07), "snow", .03)


def barrier():
    for i in range(6):
        x = -1.2 + i * .4
        prism([(x, .25), (x + .4, .25), (x + .4, 1.0), (x, 1.0)], .45, "red" if i % 2 == 0 else "white", bevel=.04)
    for x in (-1.0, 1.0):
        box((x, 0, .12), (.25, .9, .24), "iron", .05)
    box((0, 0, 1.05), (2.45, .5, .14), "snow", .06)


def cone():
    box((0, 0, .08), (1.0, 1.0, .16), "orange", .07)
    bands = [(.4, .14), (.31, .48), (.23, .78), (.15, 1.08), (.07, 1.4)]
    for i, (a, b) in enumerate(zip(bands, bands[1:])):
        lathe([a, b], "white" if i % 2 else "orange", 24, bevel=.02)


def crate():
    box((0, 0, .65), (1.2, 1.2, 1.2), "bark", .05)
    for a in (-.58, .58):
        for b in (-.58, .58):
            box((a, b, .65), (.18, .18, 1.32), "wood", .04)
            box((a, 0, .65 + b), (.18, 1.3, .18), "wood", .04)
            box((0, a, .65 + b), (1.3, .18, .18), "wood", .04)
    for y in (-.62, .62):
        box((0, y, .65), (1.45, .07, .15), "wood", .03, (0, math.pi / 4, 0))
    box((0, 0, 1.36), (1.3, 1.3, .16), "snow", .07)


def barrel():
    lathe([(.46, 0), (.56, .3), (.6, .65), (.56, 1.0), (.46, 1.3)], "wood", 24, bevel=.04)
    for z, r in ((.2, .55), (1.1, .55)):
        lathe([(r, z - .07), (r + .025, z), (r, z + .07)], "iron", 24)
    blob((0, 0, 1.32), (.48, .48, .16), "snow", .1, 3)


def sign_chevron():
    for x in (-.8, .8):
        post(x, .1, 1.5, .12)
    for i, z in enumerate((1.15, 1.6)):
        box((0, 0, z), (2.4, .18, .43), "wood", .05, (0, (i - .5) * .03, 0))
    for x in (-.65, 0, .65):
        prism([(x - .3, .98), (x + .02, .98), (x + .32, 1.38), (x + .02, 1.78), (x - .3, 1.78), (x, 1.38)], .08, "gold", (0, -.13, 0), .025)
    box((0, 0, 1.86), (2.5, .3, .1), "snow", .05)


def signpost():
    post(0, 0, 3.0, .16)
    for i, (z, d) in enumerate(((2.45, 1), (1.85, -1), (1.3, 1))):
        prism([(-.55 * d, -.22), (.6 * d, -.22), (.95 * d, 0), (.6 * d, .22), (-.55 * d, .22)], .12, "wood", (.15 * d, -.18, z))
    rock(0, 0, .55, .5, .4, 70)


def lantern():
    post(0, 0, 3.0, .15)
    box((-.6, 0, 2.75), (1.4, .18, .18), "wood", .04)
    tube([(0, 0, 2.1), (-.55, 0, 2.7)], .07, "wood")
    tube([(-1.05, 0, 2.7), (-1.05, 0, 2.3)], .025, "iron")
    cyl((-1.05, 0, 2.22), .32, .06, .22, "iron")
    lathe([(.2, 1.65), (.27, 1.88), (.2, 2.11)], "glow", 16)
    for a in range(4):
        t = TAU * a / 4 + .78
        tube([(-1.05 + .28 * math.cos(t), .28 * math.sin(t), 1.63), (-1.05 + .28 * math.cos(t), .28 * math.sin(t), 2.14)], .025, "iron")
    cyl((-1.05, 0, 1.6), .26, .3, .1, "iron")
    rock(0, 0, .55, .5, .4, 71)


def flag(kind):
    post(0, 0, 3.4, .1)
    blob((0, 0, 3.5), (.16, .16, .16), "gold", 0, 2, flat=False)
    if kind == "red":
        prism([(.08, 2.5), (1.5, 2.9), (.08, 3.3)], .07, "red", bevel=.02)
    elif kind == "checkered":
        for i in range(5):
            for j in range(4):
                box((.23 + i * .26, math.sin(i * 1.2) * .08, 2.35 + j * .24), (.27, .06, .245), "black" if (i + j) % 2 else "white", .008)
    else:
        box((0, -.14, 3.1), (1.3, .1, .1), "wood", .03)
        prism([(-.55, 1.5), (-.28, 1.7), (0, 1.5), (.28, 1.7), (.55, 1.5), (.55, 3.05), (-.55, 3.05)], .06, "red", (0, -.18, 0), .02)
        prism([(-.32, 2.15), (.32, 2.15), (.36, 2.62), (.15, 2.42), (0, 2.7), (-.15, 2.42), (-.36, 2.62)], .04, "white", (0, -.23, 0), .012)
    rock(0, 0, .45, .4, .36, 72)


def coin():
    turn = (math.pi / 2, 0, 0)
    cyl((0, 0, .5), .5, .5, .12, "gold", 32, .035, turn)
    tube([(.38 * math.cos(TAU * i / 32), -.07, .5 + .38 * math.sin(TAU * i / 32)) for i in range(33)], .035, "gold")
    prism([(-.2, .34), (.2, .34), (.24, .65), (.1, .52), (0, .7), (-.1, .52), (-.24, .65)], .06, "gold", (0, -.08, 0), .015)


def trophy():
    box((0, 0, .2), (1.0, 1.0, .4), "bark", .06)
    box((0, -.5, .2), (.6, .05, .18), "gold", .02)
    lathe([(.36, .4), (.14, .55), (.11, .8), (.22, .9), (.45, 1.1), (.58, 1.5), (.62, 1.8), (.66, 1.85)], "gold", 32)
    for s in (-1, 1):
        tube([(s * .55, 0, 1.7), (s * .92, 0, 1.68), (s * .9, 0, 1.3), (s * .42, 0, 1.12)], .07, "gold")
    blob((0, 0, 1.87), (.6, .6, .2), "snow", .12, 3)


def snowman():
    for z, r in ((.65, .8), (1.6, .58), (2.35, .44)):
        blob((0, 0, z), (r, r, r * .93), "snow", .02, 3, flat=False)
    for x in (-.15, .15):
        blob((x, -.41, 2.46), (.06, .05, .07), "black", 0, 2, flat=False)
    cyl((0, -.65, 2.33), .09, .01, .45, "orange", 12, .01, (math.pi / 2, 0, 0))
    for z in (1.4, 1.65, 1.88):
        blob((0, -.56 - (.02 if z < 1.8 else -.03), z), (.07, .05, .07), "black", 0, 2, flat=False)
    tube([(.42 * math.cos(TAU * i / 24), .42 * math.sin(TAU * i / 24), 2.03) for i in range(25)], .11, "red")
    box((.25, -.45, 1.7), (.22, .1, .6), "red", .04, (0, -.2, 0))
    cyl((0, 0, 2.74), .48, .48, .08, "black", 24, .03)
    cyl((0, 0, 3.02), .31, .33, .5, "black", 24, .05)
    cyl((0, 0, 2.86), .34, .34, .12, "red", 24, .02)
    for s in (-1, 1):
        tube([(s * .5, 0, 1.7), (s * 1.0, 0, 1.95), (s * 1.35, 0, 2.2)], .06, "bark", taper=.6)
        tube([(s * 1.0, 0, 1.95), (s * 1.15, 0, 2.3)], .035, "bark")
    mound(0, 0, 1.1)


def watchtower():
    for x in (-1, 1):
        for y in (-1, 1):
            tube([(x * 1.2, y * 1.2, 0), (x * .8, y * .8, 3.6)], .16, "wood")
    for s in (-1, 1):
        tube([(-1.1, s * 1.1, .6), (.9, s * .9, 2.8)], .08, "wood")
        tube([(s * 1.1, -1.1, .6), (s * .9, .9, 2.8)], .08, "wood")
    box((0, 0, 3.7), (2.4, 2.4, .22), "wood", .06)
    for x in (-1, 1):
        for y in (-1, 1):
            post(x, y, 1.6, .12, 3.7)
        box((x * 1.05, 0, 4.4), (.12, 2.2, .14), "wood", .04)
        box((0, x * 1.05, 4.4), (2.2, .12, .14), "wood", .04)
    lathe([(1.9, 5.45), (.05, 6.7)], "bark", 4, bevel=.08)
    snow_cap(lathe([(1.82, 5.55), (.04, 6.74)], "snow", 4, bevel=.08), .3, .16)


def gate(finish):
    half = 9.0
    for s in (-1, 1):
        x = s * (half + .4)
        cyl((x, 0, 3.2), .55, .48, 5.6, "wood", 14, .08)
        for z in (3.0, 5.0):
            lathe([(.56, z), (.59, z + .15), (.56, z + .3)], "iron", 20, pos=(x, 0, 0))
        rock(x, 0, 1.4, 1.1, 1.3, 80 + s)
        mound(x, -.4, 1.7)
        blob((x, 0, 6.05), (.7, .7, .35), "snow", .1, 3)
        tube([(x - s * .3, 0, 3.0), (x - s * 2.2, 0, 4.7)], .28, "wood", 10)
    zat = lambda x: 4.6 + .9 * (1 - (x / half) ** 2)
    cells = 36
    for i in range(cells):
        a, b = -half + 2 * half * i / cells, -half + 2 * half * (i + 1) / cells
        rows = 3
        for j in range(rows):
            h = 1.5 / rows
            if finish:
                colour = "black" if (i + j) % 2 else "white"
            else:
                colour = "white" if j == 1 and i % 4 < 2 else "red"
            prism([(a, zat(a) + j * h), (b, zat(b) + j * h), (b, zat(b) + (j + 1) * h), (a, zat(a) + (j + 1) * h)], .4, colour, bevel=0)
    for z in (0, 1.5):
        tube([(x, 0, zat(x) + z) for x in (-half + i for i in range(19))], .17, "wood", 10)
    for i in range(13):
        x = -half + .6 + i * 1.4
        blob((x, 0, zat(x) + 1.66), (.7 + (i % 3) * .2, .36, .2 + (i % 2) * .1), "snow", .15, 2, i)


ASSETS = {
    "mountain": mountain, "cliff": cliff, "rock_small": rock_small, "rock_big": rock_big,
    "waterfall": waterfall, "cave": cave, "igloo": igloo,
    "pine_large": lambda: pine(5.0), "pine_medium": lambda: pine(3.6), "pine_small": lambda: pine(2.2),
    "bush": bush, "bare_tree": bare_tree,
    "ice_platform": ice_platform, "ice_ramp": ice_ramp, "ice_block": ice_block, "ice_crystal": ice_crystal,
    "icicle": icicle, "bridge": bridge, "fence": fence, "barrier": barrier, "cone": cone, "crate": crate,
    "barrel": barrel, "sign_chevron": sign_chevron, "signpost": signpost, "lantern": lantern,
    "flag_red": lambda: flag("red"), "flag_checkered": lambda: flag("checkered"), "flag_crown": lambda: flag("crown"),
    "coin": coin, "trophy": trophy, "snowman": snowman, "watchtower": watchtower,
    "start_gate": lambda: gate(False), "finish_gate": lambda: gate(True),
}

# Simple box colliders as (centre, size). Unlisted assets get none (decoration / pickups).
_POSTS = [((-9.4, 0, 2), (1.6, 1.6, 4)), ((9.4, 0, 2), (1.6, 1.6, 4))]
COLLIDERS = {
    "start_gate": _POSTS, "finish_gate": _POSTS,
    "rock_small": [((.2, 0, .4), (2.0, 1.3, .8))], "rock_big": [((.3, -.1, 1), (3.4, 2.4, 2))],
    "cliff": [((0, 0, 1.6), (8.5, 3.0, 3.2))], "pine_large": [((0, 0, 1), (1.0, 1.0, 2))],
    "pine_medium": [((0, 0, .8), (.8, .8, 1.6))], "bare_tree": [((0, 0, 1), (.5, .5, 2))],
    "crate": [((0, 0, .7), (1.35, 1.35, 1.4))], "barrel": [((0, 0, .7), (1.15, 1.15, 1.4))],
    "barrier": [((0, 0, .55), (2.45, .6, 1.1))], "cone": [((0, 0, .6), (.8, .8, 1.2))],
    "fence": [((0, 0, .65), (3.8, .3, 1.3))], "snowman": [((0, 0, 1.3), (1.4, 1.4, 2.6))],
    "ice_platform": [((0, 0, .3), (5, 3, .6))], "ice_block": [((0, 0, .8), (1.6, 1.6, 1.6))],
    "bridge": [((0, 0, .4), (2.6, 7, .2))],
}


# ---------------------------------------------------------------- build and export
def box_uv(me, tile=2.5):
    uv = me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        n = p.normal
        axis = max(range(3), key=lambda i: abs(n[i]))
        for li in p.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            u, v = (co.y, co.z) if axis == 0 else (co.x, co.z) if axis == 1 else (co.x, co.y)
            uv.data[li].uv = (u / tile, v / tile)


def build(name):
    before = set(bpy.context.scene.objects)
    ASSETS[name]()
    parts = [o for o in bpy.context.scene.objects if o not in before]
    bpy.ops.object.select_all(action="DESELECT")
    for o in parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.convert(target="MESH")  # applies every modifier
    bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    o.name = o.data.name = name
    box_uv(o.data)
    return o


def export(o):
    cols = []
    for i, (pos, size) in enumerate(COLLIDERS.get(o.name, [])):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1)
        bmesh.ops.scale(bm, vec=size, verts=bm.verts)
        bmesh.ops.translate(bm, vec=pos, verts=bm.verts)
        me = bpy.data.meshes.new("col")
        bm.to_mesh(me)
        bm.free()
        c = bpy.data.objects.new(f"{o.name}_{i}-convcolonly", me)  # Godot import hint
        bpy.context.collection.objects.link(c)
        c.parent = o
        cols.append(c)
    bpy.ops.object.select_all(action="DESELECT")
    for x in [o] + cols:
        x.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, o.name + ".glb"), export_format="GLB",
                              use_selection=True, export_apply=True)
    for c in cols:
        bpy.data.objects.remove(c)
    o.data.calc_loop_triangles()
    return len(o.data.loop_triangles)


def render(objects):
    sc = bpy.context.scene
    cols, step = 6, 1.0
    for i, o in enumerate(objects):  # contact sheet: every asset scaled to one cell
        lo = [min(v.co[k] for v in o.data.vertices) for k in range(3)]
        hi = [max(v.co[k] for v in o.data.vertices) for k in range(3)]
        s = 0.8 * step / max(hi[0] - lo[0], hi[2] - lo[2], 0.01)
        o.scale = (s, s, s)
        o.location = ((i % cols) * step - (lo[0] + hi[0]) / 2 * s, 0, -(i // cols) * step - lo[2] * s)
    rows = math.ceil(len(objects) / cols)
    centre = Vector(((cols - 1) * step / 2, 0, -(rows - 1) * step / 2 + 0.4))
    cam = bpy.data.cameras.new("cam")
    cam.type, cam.ortho_scale = "ORTHO", max(cols, rows) * step * 1.08
    co = bpy.data.objects.new("cam", cam)
    direction = Vector((0.12, -1, 0.3)).normalized()
    co.location = centre + direction * 30
    co.rotation_euler = direction.to_track_quat("Z", "Y").to_euler()
    sc.collection.objects.link(co)
    sc.camera = co
    for kind, energy, loc, colour in (("SUN", 2.6, (-4, -6, 8), (1, .95, .86)), ("AREA", 120, (6, -5, 2), (.7, .82, 1)),
                                      ("AREA", 80, (-3, 4, 3), (.85, .92, 1))):
        light = bpy.data.lights.new(kind, kind)
        light.energy, light.color = energy, colour
        if kind == "AREA":
            light.size = 5
        else:
            light.angle = math.radians(12)
        lo_ = bpy.data.objects.new(kind, light)
        lo_.location = centre + Vector(loc)
        lo_.rotation_euler = Vector(loc).to_track_quat("Z", "Y").to_euler()
        sc.collection.objects.link(lo_)
    world = bpy.data.worlds.new("sky")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = lin("cfe4ff")
    bg.inputs[1].default_value = 0.65
    sc.view_settings.view_transform = "AgX"
    for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            sc.view_settings.look = look
            break
        except TypeError:
            pass
    if ARGS.engine == "CYCLES":
        sc.render.engine = "CYCLES"
        sc.cycles.samples = 48
    else:
        try:
            sc.render.engine = "BLENDER_EEVEE_NEXT"
        except TypeError:
            sc.render.engine = "BLENDER_EEVEE"
        for attr, value in (("taa_render_samples", 64), ("use_raytracing", True), ("use_gtao", True), ("use_shadows", True)):
            if hasattr(sc.eevee, attr):
                setattr(sc.eevee, attr, value)
    sc.render.resolution_x, sc.render.resolution_y = 2400, 2400
    sc.render.filepath = os.path.join(PREVIEW, "assets.png")
    bpy.ops.render.render(write_still=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.engine = "CYCLES"  # needed for baking
    bpy.context.scene.cycles.samples = 1
    names = [n for n in ARGS.only.split(",") if n] or list(ASSETS)
    built, report = [], {}
    for name in names:
        o = build(name)
        if not ARGS.render_only:
            report[name] = export(o)
            print(f"EXPORTED {name}: {report[name]} triangles")
        o.hide_render = False
        o.location = (0, 0, -1000)  # park it while the next one is built
        built.append(o)
    if report:
        with open(os.path.join(OUT, "manifest.json"), "w") as f:
            json.dump(report, f, indent=2)
    if not ARGS.no_render:
        render(built)


main()
