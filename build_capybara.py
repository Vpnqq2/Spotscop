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

FUR = mat('fur', 0xE8861F)
MUZ = mat('muzzle', 0xA06C50)
PAW = mat('paw', 0x80502F)
DARK = mat('dark', 0x3A2014, 0.6)
EYE = mat('eye', 0x1A0C06, 0.08)
WHITE = mat('white', 0xFFFFFF, 0.35)
PINK = mat('pink', 0xE8757A)
HOOD = mat('hoodie', 0xEDEAF2, 0.92)
RED = mat('red', 0xE0101C, 0.55)
PANTS = mat('pants', 0x2E2D31, 0.9)
BLACK = mat('black', 0x111113, 0.4)
METAL = mat('metal', 0xB8B8C0, 0.3, 1.0)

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

def letter_c(name, c, radius, thick, m, plane='XZ'):
    pts = []
    for k in range(13):
        a = math.radians(45 + 270 * k / 12)
        u, v = radius * math.cos(a), radius * math.sin(a)
        pts.append((c[0] + u, c[1], c[2] + v) if plane == 'XZ'
                   else (c[0], c[1] + u * plane, c[2] + v))
    tube(name, pts, thick, m, 8)

# ---------- head ----------
loft('head', [(2.40, .14, .14), (2.46, .39, .34), (2.57, .545, .43), (2.68, .57, .45),
              (2.82, .525, .445), (2.98, .455, .41), (3.12, .37, .34), (3.21, .23, .21),
              (3.25, .06, .06)], FUR)
blob('muzzle', (0, -.38, 2.72), (.235, .24, .27), MUZ, 0.85)
for s in (-1, 1):
    blob('nostril', (s * .095, -.595, 2.83), (.045, .02, .028), DARK)
    blob('eye', (s * .34, -.32, 2.92), (.11, .08, .13), EYE)
    blob('glint', (s * .34 + .03, -.398, 2.965), (.03, .014, .032), WHITE)
    tube('brow', [(s * .27, -.34, 3.07), (s * .34, -.34, 3.095), (s * .40, -.30, 3.07)], .012, PAW)
    blob('ear', (s * .48, -.02, 3.13), (.15, .09, .16), PAW)
    blob('ear_in', (s * .48, -.09, 3.135), (.10, .035, .11), PINK)
tube('mouth', [(0, -.622, 2.73), (0, -.612, 2.64), (0, -.585, 2.57)], .009, DARK)
for s in (-1, 1):
    tube('smile', [(0, -.588, 2.575), (s * .07, -.575, 2.555), (s * .12, -.55, 2.575)], .009, DARK)
for x, h in ((-.09, .12), (-.03, .18), (.04, .16), (.10, .11)):
    tube('tuft', [(x, -.05, 3.18), (x + .02, -.07, 3.18 + h * .7), (x + .07, -.06, 3.18 + h)],
         [.05, .03, .004], FUR, 10)
# bigger head, sitting low on the shoulders
for ob in PARTS:
    for v in ob.data.vertices:
        v.co.x *= 1.15
        v.co.y *= 1.15
        v.co.z = 2.40 + (v.co.z - 2.40) * 1.15 - 0.16
loft('neck', [(2.05, .30, .24), (2.22, .37, .30), (2.40, .39, .31)], FUR)

# ---------- hoodie ----------
loft('hoodie', [(1.18, .41, .30), (1.26, .45, .33), (1.60, .43, .33),
                (1.95, .45, .31), (2.12, .37, .27), (2.22, .25, .23)], HOOD, 0.8)
loft('hem', [(1.11, .39, .29), (1.15, .42, .31), (1.22, .41, .30)], HOOD, 0.8)
collar = [(.36 * math.cos(a), .29 * math.sin(a), 2.22 + .12 * math.sin(a))
          for a in (math.radians(-90 + 30 * k) for k in range(13))]
tube('collar', collar, .11, HOOD)
blob('hood_back', (0, .28, 2.14), (.38, .18, .22), HOOD)
loft_pts = [(-.29, 1.24), (.29, 1.24), (.29, 1.34), (.18, 1.50), (-.18, 1.50), (-.29, 1.34)]
skin('pocket', [[(x, y, z) for x, z in loft_pts] for y in (-.30, -.362)], HOOD)
tube('pocket_seam', [(x, -.368, z) for x, z in loft_pts[1:] + loft_pts[:1]], .008, HOOD, 6)
letter_c('logo', (0, -.36, 1.80), .11, .035, RED)
for s in (-1, 1):
    tube('string', [(s * .15, -.34, 2.08), (s * .17, -.39, 1.93), (s * .18, -.37, 1.72)], .018, WHITE, 8)
    tube('tip', [(s * .18, -.37, 1.72), (s * .18, -.37, 1.63)], .025, METAL, 8)
    tube('arm', [(s * .34, 0, 2.02), (s * .52, 0, 1.82), (s * .61, -.01, 1.55), (s * .63, -.02, 1.40)],
         [.14, .14, .135, .14], HOOD)
    tube('cuff', [(s * .628, -.02, 1.42), (s * .64, -.02, 1.31)], .112, HOOD)
    tube('wrist', [(s * .635, -.02, 1.34), (s * .65, -.03, 1.23)], .078, FUR)
    blob('hand', (s * .65, -.04, 1.19), (.10, .095, .13), FUR)
    for k in (-1, 0, 1):
        blob('finger', (s * .65 + k * .055, -.07, 1.08), (.03, .045, .065), PAW)
    blob('thumb', (s * .565, -.09, 1.17), (.035, .04, .07), PAW)

# ---------- backpack ----------
blob('backpack', (0, .46, 1.70), (.50, .22, .52), RED, 0.6)
blob('pack_pocket', (0, .66, 1.53), (.33, .08, .25), RED, 0.6)
for s in (-1, 1):
    tube('strap', [(s * .27, .34, 2.08), (s * .30, .02, 2.25), (s * .31, -.30, 2.05),
                   (s * .34, -.34, 1.68), (s * .40, -.29, 1.42), (s * .42, .28, 1.30)], .065, RED)
    blob('buckle', (s * .35, -.41, 1.60), (.075, .025, .05), BLACK, 0.4)

# ---------- pants ----------
loft('waist', [(0.90, .30, .23), (1.00, .39, .27), (1.16, .38, .27)], PANTS, 0.8)
for s in (-1, 1):
    tube('leg', [(s * .18, 0, 1.06), (s * .27, 0, .80), (s * .31, 0, .60), (s * .32, 0, .48)],
         [.19, .20, .19, .12], PANTS, 24)
    tube('leg_cuff', [(s * .32, 0, .50), (s * .325, 0, .40)], .12, PANTS)
    for dy in (-.05, .05):
        tube('stripe', [(s * .355, dy, 1.08), (s * .47, dy, .80), (s * .50, dy, .62),
                        (s * .44, dy, .48)], .018, WHITE, 8)
    tube('ankle', [(s * .325, 0, .42), (s * .33, 0, .28)], .085, FUR)

# ---------- sneakers ----------
    x = s * .34
    blob('sole', (x, -.09, .065), (.205, .35, .065), WHITE, 0.6)
    blob('sole_line', (x, -.09, .03), (.21, .355, .03), RED, 0.6)
    blob('shoe', (x, -.07, .20), (.19, .31, .15), RED, 0.75)
    blob('toe', (x, -.29, .17), (.155, .13, .10), WHITE, 0.8)
    blob('collar_shoe', (x, .06, .31), (.14, .15, .07), RED, 0.7)
    for y, z in ((-.24, .315), (-.18, .345), (-.12, .36), (-.06, .37)):
        tube('lace', [(x - .10, y, z - .025), (x, y - .01, z + .01), (x + .10, y, z - .025)],
             .017, WHITE, 8)
    letter_c('shoe_c', (x + s * .195, -.02, .20), .055, .019, WHITE, plane=s)

# ---------- skeleton ----------
from mathutils import Quaternion
arm_data = bpy.data.armatures.new('rig')
rig = bpy.data.objects.new('Rig', arm_data)
bpy.context.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='EDIT')
def bone(name, head, tail, parent=None):
    b = arm_data.edit_bones.new(name)
    b.head, b.tail = head, tail
    if parent:
        b.parent = arm_data.edit_bones[parent]
bone('hips', (0, 0, 1.05), (0, 0, 1.25))
bone('chest', (0, 0, 1.25), (0, 0, 2.15), 'hips')
bone('head', (0, 0, 2.20), (0, 0, 3.00), 'chest')
for s, k in ((-1, 'L'), (1, 'R')):
    bone('arm' + k, (s * .36, 0, 2.00), (s * .59, 0, 1.63), 'chest')
    bone('fore' + k, (s * .59, 0, 1.63), (s * .65, -.02, 1.15), 'arm' + k)
    bone('thigh' + k, (s * .20, 0, 1.05), (s * .30, 0, .72), 'hips')
    bone('shin' + k, (s * .30, 0, .72), (s * .33, 0, .32), 'thigh' + k)
    bone('foot' + k, (s * .33, 0, .32), (s * .34, -.28, .12), 'shin' + k)
bpy.ops.object.mode_set(mode='OBJECT')

# ---------- skin weights ----------
HEAD = {'head', 'muzzle', 'nostril', 'eye', 'glint', 'brow', 'ear', 'ear_in', 'mouth', 'smile', 'tuft'}
FORE = {'cuff', 'wrist', 'hand', 'finger', 'thumb'}
SHIN = {'leg_cuff', 'ankle'}
FOOT = {'sole', 'sole_line', 'shoe', 'toe', 'collar_shoe', 'lace', 'shoe_c'}

def weigh(ob, i, b, w):
    g = ob.vertex_groups.get(b) or ob.vertex_groups.new(name=b)
    g.add([i], w, 'REPLACE')

for ob in PARTS:
    n = ob.name.split('.')[0]
    k = 'L' if sum(v.co.x for v in ob.data.vertices) < 0 else 'R'
    for v in ob.data.vertices:
        if n in ('arm', 'leg', 'stripe'):
            up, low, joint = ('arm', 'fore', 1.63) if n == 'arm' else ('thigh', 'shin', .72)
            t = min(max((v.co.z - joint) / .20 + .5, 0), 1)
            weigh(ob, v.index, up + k, t)
            weigh(ob, v.index, low + k, 1 - t)
        else:
            b = ('head' if n in HEAD else 'fore' + k if n in FORE else 'shin' + k if n in SHIN
                 else 'foot' + k if n in FOOT else 'hips' if n == 'waist' else 'chest')
            weigh(ob, v.index, b, 1.0)

# ---------- join and export ----------
bpy.ops.object.select_all(action='DESELECT')
for o in PARTS:
    o.select_set(True)
bpy.context.view_layer.objects.active = PARTS[0]
bpy.ops.object.join()
hero = bpy.context.object
hero.name = 'Capybara'
hero.data.calc_loop_triangles()
print('Triangles:', len(hero.data.loop_triangles))
hero.parent = rig
hero.modifiers.new('rig', 'ARMATURE').object = rig

# ---------- animations ----------
# pose = {bone: (x, y, z) degrees in world axes, 'move': (x, y, z)}
# x: negative swings a limb forward, positive backward
def apply_pose(pose, frame):
    for pb in rig.pose.bones:
        rest = pb.bone.matrix_local.to_quaternion()
        rx, ry, rz = (math.radians(a) for a in pose.get(pb.name, (0, 0, 0)))
        q = (Quaternion((0, 0, 1), rz) @ Quaternion((0, 1, 0), ry) @ Quaternion((1, 0, 0), rx))
        pb.rotation_quaternion = rest.inverted() @ q @ rest
        pb.keyframe_insert('rotation_quaternion', frame=frame)
        if pb.name == 'hips':
            pb.location = rest.inverted() @ Vector(pose.get('move', (0, 0, 0)))
            pb.keyframe_insert('location', frame=frame)

def gait(swing, knee, elbow, lean, bob):
    def side(a, b, sw):  # a = front leg, b = back leg
        return {'thigh' + a: (-sw, 0, 0), 'shin' + a: (knee * .25, 0, 0),
                'thigh' + b: (sw * .8, 0, 0), 'shin' + b: (knee * .7, 0, 0),
                'arm' + a: (sw * .8, 0, 0), 'fore' + a: (-elbow, 0, 0),
                'arm' + b: (-sw * .8, 0, 0), 'fore' + b: (-elbow, 0, 0),
                'chest': (lean, 0, 0), 'head': (-lean * .6, 0, 0), 'move': (0, 0, -bob)}
    def passing(stand, lift):
        return {'shin' + lift: (knee, 0, 0), 'thigh' + lift: (-swing * .3, 0, 0),
                'fore' + stand: (-elbow, 0, 0), 'fore' + lift: (-elbow, 0, 0),
                'chest': (lean, 0, 0), 'head': (-lean * .6, 0, 0), 'move': (0, 0, bob)}
    return [side('L', 'R', swing), passing('L', 'R'), side('R', 'L', swing), passing('R', 'L')]

def timed(poses, step):
    return [(1 + i * step, p) for i, p in enumerate(poses + poses[:1])]

crouch = {'move': (0, 0, -.22), 'chest': (18, 0, 0), 'head': (-10, 0, 0)}
for k in 'LR':
    crouch.update({'thigh' + k: (-40, 0, 0), 'shin' + k: (75, 0, 0), 'foot' + k: (-35, 0, 0),
                   'arm' + k: (35, 0, 0)})
air = {'move': (0, 0, .75), 'chest': (6, 0, 0)}
for s, k in ((-1, 'L'), (1, 'R')):
    air.update({'thigh' + k: (-30, 0, 0), 'shin' + k: (55, 0, 0),
                'arm' + k: (-70, -s * 30, 0), 'fore' + k: (-25, 0, 0)})

slide = {'move': (0, 0, -.70), 'chest': (-60, 0, 0), 'head': (40, 0, 0)}
for k in 'LR':
    slide.update({'thigh' + k: (-85, 0, 0), 'shin' + k: (10, 0, 0), 'arm' + k: (40, 0, 0)})

def wave(z):
    return {'armR': (0, -100, 0), 'foreR': (0, -z, 0), 'head': (0, 8, 0)}

ANIMS = {
    'Idle': [(1, {}), (30, {'move': (0, 0, -.025), 'chest': (3, 0, 0), 'head': (-3, 0, 0),
                           'armL': (0, 4, 0), 'armR': (0, -4, 0)}), (60, {})],
    'Walk': timed(gait(25, 35, 15, 4, .025), 8),
    'Run': timed(gait(48, 90, 75, 16, .08), 5),
    'Jump': [(1, {}), (7, crouch), (15, air), (20, air), (27, crouch), (33, {})],
    'Slide': [(1, {}), (6, slide), (22, slide), (30, {})],
    'Wave': [(1, {}), (10, wave(20)), (17, wave(60)), (24, wave(20)), (31, wave(60)), (42, {})],
}

sc = bpy.context.scene
sc.render.fps = 30
rig.animation_data_create()
tracks = []
for name, keys in ANIMS.items():
    act = bpy.data.actions.new(name)
    rig.animation_data.action = act
    for frame, pose in keys:
        apply_pose(pose, frame)
    rig.animation_data.action = None
    track = rig.animation_data.nla_tracks.new()
    track.name = name
    track.strips.new(name, 1, act)
    track.mute = True
    tracks.append(track)

def show(name=None):
    for t in tracks:
        t.mute = t.name != name
    if name is None:
        for pb in rig.pose.bones:
            pb.location = (0, 0, 0)
            pb.rotation_quaternion = (1, 0, 0, 0)

for t in tracks:
    t.mute = False
for pb in rig.pose.bones:
    pb.location = (0, 0, 0)
    pb.rotation_quaternion = (1, 0, 0, 0)
rig.select_set(True)
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, 'capybara.glb'),
                          export_format='GLB', use_selection=True,
                          export_animations=True, export_animation_mode='NLA_TRACKS')
show()

# ---------- previews ----------
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = 32
sc.render.resolution_x, sc.render.resolution_y = 800, 1100
sc.view_settings.view_transform = 'Standard'
world = bpy.data.worlds.new('w')
try: world.use_nodes = True
except Exception: pass
bg = world.node_tree.nodes['Background']
bg.inputs['Color'].default_value = (0.8, 0.82, 0.85, 1)
bg.inputs['Strength'].default_value = 0.8
sc.world = world
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
sun.data.energy = 2.0
sun.data.angle = 0.5
sun.rotation_euler = (math.radians(50), 0, math.radians(-30))
sc.collection.objects.link(sun)
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
cam.data.type = 'ORTHO'
cam.data.ortho_scale = 3.7
sc.collection.objects.link(cam)
sc.camera = cam
for name, loc in (('front', (0, -8, 1.72)), ('side', (8, 0, 1.72)),
                  ('back', (0, 8, 1.72)), ('three_quarter', (5, -6, 2.4))):
    cam.location = loc
    cam.rotation_euler = (Vector((0, 0, 1.72)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = os.path.abspath(f'previews/{name}.png')
    bpy.ops.render.render(write_still=True)
cam.data.ortho_scale = 4.4
cam.location = (6, -6, 2.2)
cam.rotation_euler = (Vector((0, 0, 1.9)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
for name, frame in (('Walk', 1), ('Run', 1), ('Jump', 17), ('Wave', 17)):
    show(name)
    sc.frame_set(frame)
    sc.render.filepath = os.path.abspath(f'previews/anim_{name}.png')
    bpy.ops.render.render(write_still=True)
print('DONE')
