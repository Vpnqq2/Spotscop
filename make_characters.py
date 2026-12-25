import bpy, math, os
from mathutils import Vector

os.makedirs("output", exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

def lin(h):
    c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return [((v + 0.055) / 1.055) ** 2.4 if v > 0.04 else v / 12.92 for v in c] + [1]

def mat(name, hexc, rough=0.5, bump=0.0, scale=40):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = lin(hexc)
    b.inputs["Roughness"].default_value = rough
    if bump:
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = scale
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = 0.05
        nt.links.new(noise.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m

def done(o, m, smooth=True):
    o.data.materials.clear()
    o.data.materials.append(m)
    if smooth and o.type == "MESH":
        for p in o.data.polygons:
            p.use_smooth = True
    return o

def apply(o, mod):
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.modifier_apply(modifier=mod.name)

def sphere(loc, r, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=32, ring_count=16)
    o = bpy.context.object
    o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return o

def limb(a, b, r1, r2):
    a, b = Vector(a), Vector(b)
    return [sphere(a.lerp(b, i / 9), r1 + (r2 - r1) * i / 9) for i in range(10)]

def curve(points, radii, depth, m):
    c = bpy.data.curves.new("c", "CURVE")
    c.dimensions, c.bevel_depth, c.use_fill_caps = "3D", depth, True
    s = c.splines.new("BEZIER")
    s.bezier_points.add(len(points) - 1)
    for p, co, r in zip(s.bezier_points, points, radii):
        p.co, p.radius = co, r
        p.handle_left_type = p.handle_right_type = "AUTO"
    o = bpy.data.objects.new("curve", c)
    scene.collection.objects.link(o)
    return done(o, m)

# ---------- الفأر: جسم واحد متصل ----------
parts = [sphere((0, 0.02, 1.58), 0.42, (1, 0.9, 1.12)),
         sphere((0, 0, 1.92), 0.3),
         sphere((0, -0.06, 2.36), 0.45, (1.05, 0.95, 0.95)),
         sphere((0, -0.42, 2.24), 0.23, (1, 1.15, 0.8))]
ears, paws = [], []
for s in (-1, 1):
    parts.append(sphere((s * 0.22, -0.3, 2.22), 0.19))
    ear = Vector((s * 0.46, 0.02, 2.82))
    ears.append(ear)
    parts.append(sphere(ear, 0.34, (1, 0.27, 1)))
    hand, foot = (s * 0.88, -0.1, 1.72), (s * 0.34, -0.38, 1.05)
    paws += [Vector(hand), Vector(foot)]
    parts += limb((s * 0.3, 0, 1.78), hand, 0.14, 0.09)
    parts += limb((s * 0.24, 0, 1.38), foot, 0.2, 0.1)
    parts.append(sphere(hand, 0.12))
    parts.append(sphere(foot, 0.13, (1, 1.5, 0.75)))

bpy.ops.object.select_all(action="DESELECT")
for p in parts:
    p.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
body = bpy.context.object
body.name = "Mouse"
r = body.modifiers.new("r", "REMESH")
r.mode, r.voxel_size = "VOXEL", 0.022
apply(body, r)
sm = body.modifiers.new("s", "SMOOTH")
sm.factor, sm.iterations = 0.6, 8
apply(body, sm)
dc = body.modifiers.new("d", "DECIMATE")
dc.ratio = 0.25
apply(body, dc)

# تلوين: فرو كريمي، بطن أبيض، أذنان وأطراف وردية
col = body.data.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
mw = body.matrix_world
for i, v in enumerate(body.data.vertices):
    p = mw @ v.co
    c = lin("d9cfc6")
    if (p - Vector((0, -0.38, 1.6))).length < 0.36 or (p - Vector((0, -0.55, 2.18))).length < 0.3:
        c = lin("fbf5ee")
    for e in ears:
        if p.y < e.y and Vector((p.x - e.x, p.z - e.z)).length < 0.24:
            c = lin("f29cab")
    if any((p - q).length < 0.17 for q in paws):
        c = lin("f4a9b2")
    col.data[i].color = c
fur = mat("fur", "ffffff", 0.85, 0.5, 70)
vc = fur.node_tree.nodes.new("ShaderNodeVertexColor")
vc.layer_name = "Col"
fur.node_tree.links.new(vc.outputs["Color"], fur.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
done(body, fur)

black, white = mat("eye", "150c0a", 0.05), mat("shine", "ffffff", 0.3)
pink, red = mat("pink", "ee7f93", 0.35), mat("scarf", "d6262b", 0.8, 0.8, 90)
for s in (-1, 1):
    done(sphere((s * 0.18, -0.45, 2.45), 0.095, (0.9, 0.7, 1.15)), black)
    done(sphere((s * 0.155, -0.525, 2.49), 0.025), white)
    curve([(s * 0.18, -0.45, 2.57), (s * 0.27, -0.42, 2.6)], [1, 0.5], 0.018, black)
    for k in (-1, 0, 1):
        curve([(s * 0.12, -0.64, 2.22), (s * 0.4, -0.68, 2.22 + k * 0.06), (s * 0.66, -0.58, 2.2 + k * 0.12)], [1, 0.8, 0.2], 0.005, white)
done(sphere((0, -0.69, 2.28), 0.07, (1.2, 0.9, 0.9)), pink)
curve([(-0.1, -0.64, 2.13), (0, -0.66, 2.1), (0.1, -0.64, 2.13)], [0.6, 1, 0.6], 0.012, black)
bpy.ops.mesh.primitive_torus_add(major_radius=0.31, minor_radius=0.1, location=(0, -0.02, 1.98), major_segments=64, minor_segments=20)
done(bpy.context.object, red)
curve([(0.2, 0.22, 1.98), (0.45, 0.48, 1.86), (0.62, 0.72, 1.93)], [1, 1.1, 0.8], 0.085, red)
curve([(0, 0.3, 1.35), (0.05, 0.85, 1.05), (0.4, 1.2, 1.15), (0.55, 1.15, 1.65)], [1, 0.75, 0.5, 0.15], 0.075, pink)

# ---------- قرص الجبنة ----------
cheese, wax = mat("cheese", "ffc22e", 0.4, 0.25, 8), mat("wax", "b3271f", 0.25)
bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=1, depth=0.8, rotation=(0, math.pi / 2, 0))
wheel = bpy.context.object
wheel.name = "Cheese"
done(wheel, cheese, False)
holes = [(0.4, 0.5, 0.35, .19), (0.4, -0.55, 0.1, .14), (0.4, 0.05, -0.6, .22), (-0.4, -0.3, 0.55, .2),
         (-0.4, 0.55, -0.2, .16), (-0.4, -0.35, -0.5, .13), (0.2, 0.97, -0.2, .17), (-0.15, -0.8, -0.62, .15)]
for x, y, z, rad in holes:
    h = done(sphere((x, y, z), rad), cheese)
    bo = wheel.modifiers.new("b", "BOOLEAN")
    bo.operation, bo.object, bo.solver = "DIFFERENCE", h, "EXACT"
    apply(wheel, bo)
    bpy.data.objects.remove(h)
bv = wheel.modifiers.new("v", "BEVEL")
bv.width, bv.segments, bv.limit_method = 0.05, 4, "ANGLE"
apply(wheel, bv)
for p in wheel.data.polygons:
    p.use_smooth = True
bpy.context.view_layer.objects.active = wheel
wheel.select_set(True)
bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40)) if hasattr(bpy.ops.object, "shade_smooth_by_angle") else None
for s in (-1, 1):
    bpy.ops.mesh.primitive_torus_add(major_radius=0.96, minor_radius=0.055, location=(s * 0.36, 0, 0), rotation=(0, math.pi / 2, 0), major_segments=96)
    done(bpy.context.object, wax)
    bpy.ops.object.text_add(location=(s * 0.41, 0, 0), rotation=(math.pi / 2, 0, s * math.pi / 2))
    t = bpy.context.object
    t.data.body, t.data.size, t.data.extrude = "ROLLY", 0.33, 0.02
    t.data.align_x = t.data.align_y = "CENTER"
    bpy.ops.object.convert(target="MESH")
    done(bpy.context.object, wax, False)

bpy.ops.export_scene.gltf(filepath="output/mouse_cheese.glb", export_format="GLB", export_apply=True)

# ---------- صور المعاينة ----------
bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, -1.02))
done(bpy.context.object, mat("floor", "b97a45", 0.6, 0.3, 3))
world = bpy.data.worlds.new("w")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = lin("a9d4f5")
bg.inputs["Strength"].default_value = 0.6

def look(o, target=(0, 0, 0.9)):
    o.rotation_euler = (Vector(target) - o.location).to_track_quat("-Z", "Y").to_euler()

for loc, power, size in [((-4, -4, 5), 450, 3), ((5, -2, 2), 120, 4), ((1, 4, 4), 350, 2)]:
    l = bpy.data.lights.new("l", "AREA")
    l.energy, l.size = power, size
    o = bpy.data.objects.new("l", l)
    o.location = loc
    look(o)
    scene.collection.objects.link(o)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.lens = 70
scene.collection.objects.link(cam)
scene.camera = cam
scene.render.engine = "CYCLES"
scene.cycles.samples = 64
scene.render.resolution_x, scene.render.resolution_y = 900, 1200
for name, loc in [("front", (3.8, -8.5, 2.8)), ("back", (-2.5, 9, 3.5))]:
    cam.location = loc
    look(cam)
    scene.render.filepath = os.path.abspath(f"output/{name}.png")
    bpy.ops.render.render(write_still=True)
