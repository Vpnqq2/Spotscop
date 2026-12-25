import bpy, bmesh, math, os
from mathutils import Vector

OUT = 'app/src/main/assets/Models'
os.makedirs(OUT, exist_ok=True)
os.makedirs('previews', exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
PARTS = []

# ---------- materials (flat colors survive GLB export) ----------
def lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

def mat(name, h, rough=0.8, metal=0.0):
    m = bpy.data.materials.new(name)
    try: m.use_nodes = True
    except Exception: pass
    col = tuple(lin(((h >> s) & 255) / 255) for s in (16, 8, 0)) + (1,)
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = col
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    m.diffuse_color = col
    return m

# ---------- geometry ----------
def make(name, verts, faces, m):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    PARTS.append(ob)
    return ob

def skin(name, loops, m):
    n = len(loops[0])
    verts = [v for loop in loops for v in loop]
    faces = []
    for i in range(len(loops) - 1):
        for j in range(n):
            a, b = i * n + j, i * n + (j + 1) % n
            faces.append((a, b, b + n, a + n))
    faces.append(tuple(range(n)))
    faces.append(tuple(range(len(verts) - n, len(verts))))
    return make(name, verts, faces, m)

def pw(v, e):
    return math.copysign(abs(v) ** e, v)

def blob(name, c, s, m, e=1.0, seg=28, rows=18):
    """ellipsoid; e < 1 gives a rounded box"""
    loops = []
    for i in range(rows + 1):
        t = -math.pi / 2 + math.pi * (0.015 + 0.97 * i / rows)
        loops.append([(c[0] + s[0] * pw(math.cos(t), e) * pw(math.cos(a), e),
                       c[1] + s[1] * pw(math.cos(t), e) * pw(math.sin(a), e),
                       c[2] + s[2] * pw(math.sin(t), e))
                      for a in (2 * math.pi * j / seg for j in range(seg))])
    return skin(name, loops, m)

def loft(name, rings, m, e=1.0, seg=40):
    """rings: (z, half_width, half_depth), smoothed with a spline"""
    path = spline([(rx, ry, z) for z, rx, ry in rings], [0] * len(rings), 6)
    rings = [(q.z, q.x, q.y) for q, _ in path]
    return skin(name, [[(rx * pw(math.cos(a), e), ry * pw(math.sin(a), e), z)
                        for a in (2 * math.pi * j / seg for j in range(seg))]
                       for z, rx, ry in rings], m)

def spline(p, r, steps=8):
    out = []
    for i in range(len(p) - 1):
        p0, p1 = Vector(p[max(i - 1, 0)]), Vector(p[i])
        p2, p3 = Vector(p[i + 1]), Vector(p[min(i + 2, len(p) - 1)])
        for k in range(steps):
            t = k / steps
            q = 0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                       + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3)
            out.append((q, r[i] + (r[i + 1] - r[i]) * t))
    out.append((Vector(p[-1]), r[-1]))
    return out

def tube(name, pts, radii, m, seg=16):
    if not isinstance(radii, list):
        radii = [radii] * len(pts)
    path = spline(pts, radii)
    loops, side = [], None
    for i, (q, r) in enumerate(path):
        d = (path[min(i + 1, len(path) - 1)][0] - path[max(i - 1, 0)][0]).normalized()
        if side is None:
            side = d.orthogonal().normalized()
        side = (side - d * side.dot(d)).normalized()
        up = d.cross(side)
        loops.append([tuple(q + side * (r * math.cos(a)) + up * (r * math.sin(a)))
                      for a in (2 * math.pi * j / seg for j in range(seg))])
    return skin(name, loops, m)

# ---------- colors ----------
ROAD = mat('road', 0x565663, .95)
SIDE = mat('sidewalk', 0xC9C3BC, .95)
GRASS = mat('grass', 0x6CBF3F, .95)
WHITE = mat('white', 0xFFFFFF, .5)
RED = mat('red', 0xE0101C, .55)
ORANGE = mat('orange', 0xF08A1E, .6)
YELLOW = mat('yellow', 0xFFC928, .3, .6)
BLUE = mat('blue', 0x3D8BE0, .6)
CREAM = mat('cream', 0xF4DFB6, .85)
MINT = mat('mint', 0x8FD6B8, .85)
PINK = mat('pink', 0xF2938C, .85)
GLASS = mat('glass', 0x7FC8F0, .1)
DARK = mat('dark', 0x2E2D31, .7)
WOOD = mat('wood', 0x8B5A33, .9)
LEAF = mat('leaf', 0x3FA34D, .9)
LEAF2 = mat('leaf2', 0x7CC84A, .9)

def box(c, size, m, e=.18):
    blob('b', c, (size[0] / 2, size[1] / 2, size[2] / 2), m, e, 24, 14)

def ball(c, s, m):
    blob('s', c, s, m, 1.0, 20, 12)

PROPS = []
def prop(name):
    """join everything built since the last call into one named object"""
    bpy.ops.object.select_all(action='DESELECT')
    for o in PARTS:
        o.select_set(True)
    bpy.context.view_layer.objects.active = PARTS[0]
    bpy.ops.object.join()
    o = bpy.context.object
    o.name = name
    PROPS.append(o)
    PARTS.clear()

# ---------- track: 3 lanes (x = -2, 0, 2), 20 units long ----------
box((0, 0, -.15), (6.4, 20, .3), ROAD, .03)
for x in (-1, 1):
    for i in range(5):
        box((x, -8 + i * 4, .005), (.12, 1.8, .02), WHITE)
for s in (-1, 1):
    box((s * 3.4, 0, -.06), (.4, 20, .34), WHITE, .05)
    box((s * 4.8, 0, -.1), (2.4, 20, .3), SIDE, .03)
    box((s * 8.5, 0, -.15), (5, 20, .3), GRASS, .03)
prop('Track')

# ---------- obstacles (one lane wide) ----------
for s in (-1, 1):                       # jump over
    box((s * .75, 0, .35), (.14, .3, .7), DARK)
box((0, 0, .65), (1.75, .22, .36), WHITE)
for x in (-.55, 0, .55):
    box((x, .115, .65), (.26, .04, .34), RED)
prop('Barrier_Jump')

for s in (-1, 1):                       # slide under
    box((s * .85, 0, 1.45), (.16, .3, 2.9), DARK)
box((0, 0, 2.35), (1.85, .24, .7), ORANGE)
for x in (-.5, .05, .6):
    box((x, .125, 2.35), (.24, .04, .6), WHITE)
prop('Barrier_Slide')

box((0, 0, 1.6), (1.8, 8, 2.5), BLUE)   # train: change lane
box((0, 0, 2.95), (1.6, 7.6, .3), WHITE, .4)
box((0, 4.0, 2.0), (1.4, .1, .9), GLASS)
box((0, 4.02, 1.05), (1.8, .1, .25), WHITE)
for s in (-1, 1):
    ball((s * .55, 4.02, .65), (.14, .08, .14), YELLOW)
    for y in (-2.8, -1.4, 0, 1.4, 2.8):
        box((s * .9, y, 2.0), (.08, 1.0, .8), GLASS)
    for y in (-2.8, 2.8):
        tube('wheel', [(s * .65, y, .4), (s * .9, y, .4)], .4, DARK, 20)
prop('Train')

box((0, 0, .55), (1.2, 1.1, 1.1), WOOD, .12)
box((0, 0, .55), (1.26, 1.16, .18), ORANGE, .12)
prop('Crate')

tube('rim', [(.4 * math.cos(a), 0, .9 + .4 * math.sin(a)) for a in (math.pi / 8 * i for i in range(17))], .07, YELLOW, 10)
ball((0, 0, .9), (.37, .07, .37), YELLOW)
prop('Coin')

# ---------- nature and street ----------
tube('trunk', [(0, 0, 0), (0, 0, 1.0), (0, 0, 1.8)], [.3, .22, .18], WOOD)
for c, r in (((0, 0, 2.6), 1.1), ((-.7, .1, 2.2), .7), ((.75, 0, 2.3), .7), ((.1, 0, 3.4), .75)):
    ball(c, (r, r, r), LEAF)
prop('Tree_Round')

tube('trunk', [(0, 0, 0), (0, 0, 1.0)], .22, WOOD)
for z, r in ((1.0, 1.15), (1.9, .9), (2.75, .65)):
    tube('cone', [(0, 0, z), (0, 0, z + .15), (0, 0, z + 1.35)], [r * .9, r, .03], LEAF2, 20)
prop('Tree_Pine')

for x, r in ((-.55, .5), (0, .7), (.6, .45)):
    ball((x, 0, r * .6), (r, r, r), LEAF2)
prop('Bush')

tube('pole', [(0, 0, 0), (0, 0, 3.6), (.3, 0, 4.0), (.9, 0, 4.0)], .09, DARK, 10)
ball((1.0, 0, 3.9), (.28, .22, .18), YELLOW)
prop('Lamp')

# ---------- buildings (front faces +x) ----------
for name, wall, roof, floors in (('Building_A', CREAM, RED, 3), ('Building_B', MINT, ORANGE, 4),
                                 ('Building_C', PINK, BLUE, 5)):
    h = floors * 1.8 + .6
    box((0, 0, h / 2), (3.4, 4.4, h), wall, .08)
    box((0, 0, h + .2), (3.8, 4.8, .45), roof, .25)
    for f in range(floors):
        z = 1.5 + f * 1.8
        for y in (-1.3, 0, 1.3):
            if f == 0 and y == 0:
                box((1.72, 0, .75), (.1, .9, 1.5), WOOD)
                continue
            box((1.70, y, z), (.1, .95, 1.1), WHITE)
            box((1.75, y, z), (.06, .75, .9), GLASS)
    box((1.95, 0, 1.85), (.7, 4.2, .2), roof, .4)
    prop(name)

# ---------- export: every prop keeps its origin at its base ----------
for i, o in enumerate(PROPS):
    o.location = ((i % 5) * 24, (i // 5) * 24, 0)
bpy.ops.object.select_all(action='DESELECT')
for o in PROPS:
    o.select_set(True)
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, 'world.glb'),
                          export_format='GLB', use_selection=True)

# ---------- preview: a sample street ----------
lib = {o.name: o for o in PROPS}
for o in PROPS:
    o.hide_render = True
def place(name, x, y, rz=0):
    c = lib[name].copy()
    bpy.context.collection.objects.link(c)
    c.location, c.rotation_euler, c.hide_render = (x, y, 0), (0, 0, rz), False

for k in range(4):
    y = k * 20
    place('Track', 0, y)
    for j, b in enumerate(('Building_A', 'Building_B', 'Building_C')):
        place(b, -10, y - 6 + j * 6)
        place(b, 10, y - 6 + (2 - j) * 6, math.pi)
    for s in (-1, 1):
        place('Tree_Round' if s < 0 else 'Tree_Pine', s * 6.6, y - 4)
        place('Lamp', s * 4.2, y + 4, 0 if s < 0 else math.pi)
        place('Bush', s * 6.6, y + 6)
place('Barrier_Jump', 0, 58)
place('Barrier_Slide', 2, 48)
place('Train', -2, 42)
place('Crate', 0, 34)
for i in range(6):
    place('Coin', 2, 64 - i * 1.6)

sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = 24
sc.render.resolution_x, sc.render.resolution_y = 900, 1400
sc.view_settings.view_transform = 'Standard'
world = bpy.data.worlds.new('sky')
try: world.use_nodes = True
except Exception: pass
bg = world.node_tree.nodes['Background']
bg.inputs['Color'].default_value = (.35, .62, .95, 1)
bg.inputs['Strength'].default_value = .8
sc.world = world
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
sun.data.energy = 2.5
sun.rotation_euler = (math.radians(45), 0, math.radians(25))
sc.collection.objects.link(sun)
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
cam.data.lens = 30
cam.location = (0, 78, 9)
cam.rotation_euler = (Vector((0, 52, 1)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
sc.collection.objects.link(cam)
sc.camera = cam
sc.render.filepath = os.path.abspath('previews/world.png')
bpy.ops.render.render(write_still=True)
print('DONE')
