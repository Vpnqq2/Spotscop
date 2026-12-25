import bpy, os, math
from mathutils import Vector
OUT = 'app/src/main/assets/Models'
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)

def mat(name, hexv):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    c = [(hexv >> s & 255) / 255 for s in (16, 8, 0)] + [1]
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = c
    b.inputs['Roughness'].default_value = 0.8
    return m
FUR, PINK = mat('fur', 0xF1EEF6), mat('pink', 0xFF9DB6)
BROWN, BLACK = mat('brown', 0x7A3410), mat('black', 0x160C0C)
WHITE, RED = mat('white', 0xFFFFFF), mat('mouth', 0xA81E3A)
BLUSH = mat('blush', 0xFFC4D4)
CHEESE, HOLE = mat('cheese', 0xFFCC10), mat('hole', 0xEE8A00)

def finish(o, m):
    o.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    return o

def ball(loc, size, m, name='p', seg=24):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, location=loc)
    o = bpy.context.object
    o.name, o.scale = name, size
    return finish(o, m)

def blend(parts, name, voxel=0.03):
    """Fuse overlapping balls into one soft seamless surface."""
    bpy.ops.object.select_all(action='DESELECT')
    for p in parts: p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bpy.ops.object.join()
    o = bpy.context.object
    o.name = name
    r = o.modifiers.new('r', 'REMESH'); r.mode, r.voxel_size, r.use_smooth_shade = 'VOXEL', voxel, True
    s = o.modifiers.new('s', 'SMOOTH'); s.iterations, s.factor = 6, 0.6
    d = o.modifiers.new('d', 'DECIMATE'); d.ratio = 0.35
    return o

def limb(name, joint, parts):
    e = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(e)
    e.location = joint
    for p in parts:
        p.parent = e
        p.location -= Vector(joint)

def export(objs, name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=f'{OUT}/{name}.glb', export_format='GLB',
                              use_selection=True, export_apply=True)

# mouse: faces -Y, feet on z = 0
blend([ball((0, 0, .50), (.30, .26, .36), FUR), ball((0, 0, .36), (.32, .29, .26), FUR)], 'body')
blend([ball((0, 0, 1.10), (.47, .41, .41), FUR), ball((0, -.27, .98), (.24, .18, .17), FUR)], 'head')
for s, side in ((-1, 'L'), (1, 'R')):
    ball((s*.46, .02, 1.52), (.31, .09, .31), FUR)
    ball((s*.46, -.055, 1.52), (.23, .04, .23), PINK)
    ball((s*.19, -.365, 1.14), (.115, .06, .14), BROWN)
    ball((s*.19, -.41, 1.135), (.08, .035, .10), BLACK)
    ball((s*.225, -.445, 1.185), (.030, .012, .035), WHITE, seg=12)
    ball((s*.19, -.37, 1.33), (.075, .02, .016), BLACK, seg=12).rotation_euler.y = s*.2
    ball((s*.30, -.335, .97), (.09, .03, .055), BLUSH).rotation_euler.z = s*.6
    for k in (-1, 1):
        ball((s*.45, -.33, .99 + k*.03), (.14, .006, .006), BLACK, seg=8).rotation_euler.y = -s*k*.2
    ball((s*.035, -.452, .935), (.028, .012, .038), WHITE, seg=12)
    foot = ball((s*.19, -.07, .09), (.14, .21, .09), PINK)
    leg = ball((s*.17, 0, .22), (.13, .13, .17), FUR)
    limb('Foot' + side, (s*.18, 0, .25), [foot, leg])
    arm = ball((s*.36, 0, .58), (.18, .10, .10), FUR)
    arm.rotation_euler.y = s*.6
    hand = ball((s*.52, -.01, .47), (.10, .09, .10), PINK)
    limb('Arm' + side, (s*.24, 0, .66), [arm, hand])
ball((0, -.455, 1.03), (.062, .045, .045), PINK)
ball((0, -.43, .91), (.085, .025, .06), RED)
ball((0, .34, .34), (.09, .09, .09), PINK)
for i in range(6):
    a = i * math.pi / 3
    ball((.10*math.cos(a), .33, .34 + .10*math.sin(a)), (.08, .08, .08), PINK, seg=16)
mouse = list(bpy.context.scene.objects)
export(mouse, 'mouse')

# cheese: axle along X
def cyl(r, depth, loc, m):
    bpy.ops.mesh.primitive_cylinder_add(vertices=56, radius=r, depth=depth, location=loc,
                                        rotation=(0, math.pi/2, 0))
    o = bpy.context.object
    o.data.materials.append(m)
    return o

wheel = cyl(.9, .8, (0, 0, 0), CHEESE)
wheel.name = 'cheese'
cuts = [cyl(.33, 2, (0, 0, 0), HOLE)]
for i in range(6):
    a = i * math.pi / 3 + .3
    r = .12 if i % 2 else .085
    for x in (-.42, .42):
        cuts.append(ball((x, .62*math.cos(a), .62*math.sin(a)), (r, r, r), HOLE, seg=16))
    cuts.append(ball((.17 if i % 2 else -.17, .93*math.cos(a), .93*math.sin(a)), (r, r, r), HOLE, seg=16))
bpy.context.view_layer.objects.active = wheel
for c in cuts:
    mod = wheel.modifiers.new('cut', 'BOOLEAN')
    mod.operation, mod.object, mod.solver, mod.material_mode = 'DIFFERENCE', c, 'EXACT', 'TRANSFER'
    bpy.ops.object.modifier_apply(modifier=mod.name)
for c in cuts: bpy.data.objects.remove(c)
bv = wheel.modifiers.new('b', 'BEVEL')
bv.width, bv.segments, bv.limit_method = .06, 3, 'ANGLE'
bpy.ops.object.shade_smooth()
export([wheel], 'cheese')

# preview picture
wheel.location.z = -.9
sc = bpy.context.scene
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
cam.location = (2.6, -5.5, 1.2)
cam.rotation_euler = (-cam.location + Vector((0, 0, .1))).to_track_quat('-Z', 'Y').to_euler()
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
sun.data.energy, sun.rotation_euler = 2, (.8, .2, .5)
for o in (cam, sun): sc.collection.objects.link(o)
sc.world = bpy.data.worlds.new('w')
sc.world.color = (.45, .55, .7)
sc.camera, sc.render.engine, sc.cycles.samples = cam, 'CYCLES', 32
sc.view_settings.view_transform = 'Raw'
sc.render.resolution_x, sc.render.resolution_y = 800, 1000
sc.render.filepath = os.path.abspath('preview.png')
bpy.ops.render.render(write_still=True)

# ---------- world ----------
for o in list(sc.collection.objects):
    if o not in (cam, sun): bpy.data.objects.remove(o)

def box(loc, size, hexv, round_=.08):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(mat('c%06x' % hexv, hexv))
    b = o.modifiers.new('b', 'BEVEL'); b.width, b.segments = round_, 3
    bpy.ops.object.shade_smooth()
    return o

def puff(loc, r, hexv):
    return ball(loc, (r, r, r), mat('c%06x' % hexv, hexv))

def house(wall, roof):
    p = [box((0, 0, 1.2), (2, 2.2, 2.4), wall, .15)]
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=1.75, depth=1.1, location=(0, 0, 2.95),
                                    rotation=(0, 0, math.pi/4))
    bpy.context.object.data.materials.append(mat('c%06x' % roof, roof))  # flat faces
    p.append(bpy.context.object)
    p.append(box((0, -1.11, .5), (.55, .08, 1.0), 0x8B4A2B))
    for x in (-.55, .55):
        p.append(box((x, -1.11, 1.65), (.55, .1, .6), 0xFFFFFF))
        p.append(box((x, -1.15, 1.65), (.42, .08, .46), 0x7FD6FF, .03))
    return p

def tree():
    p = [box((0, 0, .6), (.3, .3, 1.2), 0x9C5A2E, .12)]
    return p + [puff(l, r, 0x3FBF52) for l, r in (((0, 0, 1.7), .75), ((.45, 0, 1.4), .5),
                ((-.45, .1, 1.45), .5), ((.05, -.1, 2.25), .5))]

def fence():
    p = [box((x, 0, .4), (.18, .12, .8), 0xFFF4E0) for x in (-.75, -.25, .25, .75)]
    return p + [box((0, .07, .5), (2, .06, .14), 0xE8D3B0, .02)]

def road():  # 6 units long, tiles end to end
    p = [box((0, 0, -.2), (5.2, 6, .4), 0xD99A5F, .03)]
    for y in (-2, 0, 2):
        p.append(box((0, y, .005), (5, .1, .02), 0xA86C3C, .005))
    return p + [box((x, 0, .06), (.25, 6, .14), 0xFFF4E0) for x in (-2.72, 2.72)]

def trap():
    return [box((0, 0, .12), (1.1, .9, .24), 0x8B5A2B), box((0, .2, .34), (1, .1, .1), 0xD9DEE4, .04),
            puff((0, -.12, .38), .17, 0xFF3B3B)]

models = {'house_red': house(0xFF7B7B, 0xC93C5A), 'house_blue': house(0x66A8FF, 0x3B5BC4),
          'house_yellow': house(0xFFD95A, 0xE8743B), 'tree': tree(), 'fence': fence(),
          'road': road(), 'trap': trap()}
for name, parts in models.items():
    export(parts, name)

# lay them out side by side for one preview picture
for i, parts in enumerate(models.values()):
    for o in parts:
        o.location += Vector(((i % 3 - 1) * 6.5, -(i // 3) * 7, 0))
cam.location = (9, -34, 20)
cam.rotation_euler = (Vector((0, -7, 0)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
sc.render.resolution_x, sc.render.resolution_y = 1200, 1000
sc.render.filepath = os.path.abspath('world.png')
bpy.ops.render.render(write_still=True)
