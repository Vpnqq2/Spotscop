import bpy
import math
import os
from mathutils import Vector

# ==========================================
# PREMIUM STYLIZED CAPYBARA MODEL
# Blender 5.x compatible
# CPU rendering for GitHub Actions
# ==========================================

OUT = 'app/src/main/assets/Models'
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)


# ==========================================
# MATERIALS
# ==========================================

def fur_material(name, dark_hex, light_hex, roughness=0.88):
    m = bpy.data.materials.new(name)

    m.diffuse_color = tuple(
        ((dark_hex >> s) & 255) / 255
        for s in (16, 8, 0)
    ) + (1,)

    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Roughness'].default_value = roughness

    noise = m.node_tree.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 34
    noise.inputs['Detail'].default_value = 3.2
    noise.inputs['Roughness'].default_value = 0.72

    ramp = m.node_tree.nodes.new('ShaderNodeValToRGB')

    def rgba(h):
        return tuple(
            ((h >> s) & 255) / 255
            for s in (16, 8, 0)
        ) + (1,)

    ramp.color_ramp.elements[0].position = 0.22
    ramp.color_ramp.elements[0].color = rgba(dark_hex)

    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = rgba(light_hex)

    bump = m.node_tree.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.16
    bump.inputs['Distance'].default_value = 0.035

    links = m.node_tree.links

    links.new(noise.outputs['Fac'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], p.inputs['Base Color'])
    links.new(noise.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], p.inputs['Normal'])

    return m


def simple_mat(name, color, rough=0.45, metallic=0.0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)

    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*color, 1)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metallic

    return m


FUR = fur_material(
    'Capybara | warm chestnut fur',
    0x75452B,
    0xC58B58
)

MUZZLE = fur_material(
    'Capybara | soft muzzle',
    0xA66D43,
    0xD4A06A
)

EAR_IN = simple_mat(
    'Ear | warm inner skin',
    (0.48, 0.19, 0.14),
    0.72
)

NOSE = simple_mat(
    'Nose | dark cocoa',
    (0.105, 0.055, 0.035),
    0.3
)

EYE = simple_mat(
    'Eyes | deep glossy brown',
    (0.025, 0.012, 0.008),
    0.16
)

HILITE = simple_mat(
    'Eye glints',
    (1.0, 0.88, 0.70),
    0.12
)

PAW = simple_mat(
    'Paws | warm dark brown',
    (0.30, 0.16, 0.095),
    0.72
)

MOUTH = simple_mat(
    'Mouth details',
    (0.20, 0.075, 0.045),
    0.75
)


# ==========================================
# ORGANIC MESH CONSTRUCTION
# ==========================================

def loft(name, rings, material, sides=32, axis='Y', smooth=True):
    verts = []
    faces = []

    for pos, rx, rz, cx, cz in rings:
        for j in range(sides):
            a = 2 * math.pi * j / sides

            if axis == 'Y':
                verts.append((
                    cx + rx * math.cos(a),
                    pos,
                    cz + rz * math.sin(a)
                ))
            else:
                verts.append((
                    cx + rx * math.cos(a),
                    cz + rz * math.sin(a),
                    pos
                ))

    for i in range(len(rings) - 1):
        for j in range(sides):
            a = i * sides + j
            b = i * sides + (j + 1) % sides

            faces.append((
                a,
                b,
                b + sides,
                a + sides
            ))

    faces.append(tuple(range(sides - 1, -1, -1)))

    start = (len(rings) - 1) * sides
    faces.append(tuple(start + j for j in range(sides)))

    me = bpy.data.meshes.new(name + 'Mesh')
    me.from_pydata(verts, [], faces)
    me.materials.append(material)
    me.update()

    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)

    for poly in me.polygons:
        poly.use_smooth = True

    sub = ob.modifiers.new('Silhouette polish', 'SUBSURF')
    sub.levels = 2
    sub.render_levels = 2

    return ob


def ellipsoid(name, loc, scale, material, segments=32, rings=20):
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=segments,
        ring_count=rings,
        location=loc
    )

    o = bpy.context.object
    o.name = name
    o.scale = scale

    bpy.ops.object.transform_apply(
        location=False,
        rotation=False,
        scale=True
    )

    o.data.materials.append(material)

    for p in o.data.polygons:
        p.use_smooth = True

    sub = o.modifiers.new('Soft surface', 'SUBSURF')
    sub.levels = 1
    sub.render_levels = 1

    return o


def curve_obj(name, points, bevel, material):
    c = bpy.data.curves.new(name + 'Curve', 'CURVE')
    c.dimensions = '3D'
    c.resolution_u = 16
    c.bevel_depth = bevel
    c.bevel_resolution = 4

    spl = c.splines.new('BEZIER')
    spl.bezier_points.add(len(points) - 1)

    for bp, co in zip(spl.bezier_points, points):
        bp.co = co
        bp.handle_left_type = 'AUTO'
        bp.handle_right_type = 'AUTO'

    o = bpy.data.objects.new(name, c)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(material)

    return o


# ==========================================
# BODY
# ==========================================

body = loft(
    'Body | pear-shaped torso',
    [
        (-0.48, 0.06, 0.10, 0, 1.02),
        (-0.38, 0.34, 0.37, 0, 1.02),
        (-0.18, 0.48, 0.49, 0, 1.03),
        (0.12, 0.52, 0.52, 0, 1.02),
        (0.40, 0.43, 0.43, 0, 1.00),
        (0.62, 0.24, 0.28, 0, 0.98),
        (0.70, 0.04, 0.08, 0, 0.98)
    ],
    FUR,
    48
)


# ==========================================
# NECK
# ==========================================

neck = loft(
    'Neck | sloping chest',
    [
        (-0.91, 0.10, 0.12, 0, 1.22),
        (-0.78, 0.28, 0.31, 0, 1.30),
        (-0.57, 0.35, 0.37, 0, 1.34),
        (-0.34, 0.32, 0.32, 0, 1.28)
    ],
    FUR,
    40
)


# ==========================================
# HEAD
# ==========================================

head = loft(
    'Head | sculpted capybara profile',
    [
        (-1.30, 0.16, 0.17, 0, 1.48),
        (-1.22, 0.27, 0.25, 0, 1.53),
        (-1.06, 0.36, 0.34, 0, 1.58),
        (-0.86, 0.39, 0.39, 0, 1.61),
        (-0.65, 0.34, 0.35, 0, 1.61),
        (-0.48, 0.22, 0.25, 0, 1.58)
    ],
    FUR,
    48
)


# ==========================================
# MUZZLE AND JAW
# ==========================================

muzzle = loft(
    'Muzzle | broad rounded snout',
    [
        (-1.66, 0.08, 0.08, 0, 1.38),
        (-1.61, 0.20, 0.14, 0, 1.39),
        (-1.48, 0.29, 0.19, 0, 1.40),
        (-1.31, 0.30, 0.18, 0, 1.42),
        (-1.19, 0.23, 0.15, 0, 1.43)
    ],
    MUZZLE,
    40
)

jaw = loft(
    'Lower jaw',
    [
        (-1.52, 0.07, 0.045, 0, 1.27),
        (-1.43, 0.18, 0.075, 0, 1.28),
        (-1.25, 0.23, 0.08, 0, 1.29),
        (-1.17, 0.12, 0.05, 0, 1.30)
    ],
    MUZZLE,
    32
)


# ==========================================
# NOSE AND NOSTRILS
# ==========================================

ellipsoid(
    'Nose | soft broad nose',
    (0, -1.665, 1.445),
    (0.145, 0.075, 0.105),
    NOSE
)

for s in (-1, 1):
    ellipsoid(
        'Nostril ' + str(s),
        (s * 0.072, -1.724, 1.475),
        (0.022, 0.012, 0.018),
        MOUTH,
        20,
        12
    )


# ==========================================
# EYES
# ==========================================

for s, side in ((-1, 'L'), (1, 'R')):

    ellipsoid(
        'Eye socket ' + side,
        (s * 0.315, -1.015, 1.685),
        (0.083, 0.045, 0.095),
        MUZZLE
    )

    ellipsoid(
        'Eye ' + side,
        (s * 0.337, -1.052, 1.69),
        (0.048, 0.032, 0.060),
        EYE,
        24,
        16
    )

    ellipsoid(
        'Eye glint ' + side,
        (s * 0.349, -1.079, 1.716),
        (0.014, 0.009, 0.018),
        HILITE,
        16,
        10
    )


# ==========================================
# EARS
# ==========================================

for s, side in ((-1, 'L'), (1, 'R')):

    ear = ellipsoid(
        'Ear ' + side,
        (s * 0.285, -0.79, 1.965),
        (0.125, 0.105, 0.17),
        FUR
    )

    ear.rotation_euler[1] = s * 0.18

    inner = ellipsoid(
        'Inner ear ' + side,
        (s * 0.285, -0.884, 1.97),
        (0.071, 0.022, 0.105),
        EAR_IN
    )

    inner.rotation_euler[1] = s * 0.18


# ==========================================
# LEGS AND PAWS
# ==========================================

legs = []

for x, side in ((-0.34, 'L'), (0.34, 'R')):

    for y, part in ((-0.27, 'Front'), (0.39, 'Back')):

        leg = loft(
            f'{part} leg {side}',
            [
                (0.10, 0.105, 0.105, x, y),
                (0.20, 0.095, 0.105, x, y),
                (0.37, 0.105, 0.12, x, y + 0.015),
                (0.53, 0.13, 0.14, x * 0.94, y + 0.025),
                (0.66, 0.16, 0.15, x * 0.90, y + 0.035)
            ],
            FUR,
            28,
            axis='Z'
        )

        paw = ellipsoid(
            f'{part} paw {side}',
            (x, y - 0.045, 0.105),
            (0.145, 0.205, 0.105),
            PAW
        )

        legs.extend([leg, paw])


# ==========================================
# TAIL
# ==========================================

ellipsoid(
    'Tiny tail',
    (0, 0.675, 0.96),
    (0.075, 0.10, 0.075),
    FUR,
    24,
    16
)


# ==========================================
# MOUTH
# ==========================================

curve_obj(
    'Mouth line',
    [
        (-0.09, -1.625, 1.30),
        (0, -1.646, 1.285),
        (0.09, -1.625, 1.30)
    ],
    0.012,
    MOUTH
)


# ==========================================
# FUR TUFTS
# ==========================================

for i, (x, y, z, sz) in enumerate([
    (-0.12, -0.78, 1.985, 0.045),
    (0, -0.72, 2.005, 0.05),
    (0.12, -0.78, 1.985, 0.045)
]):

    ellipsoid(
        'Crown fur tuft ' + str(i),
        (x, y, z),
        (sz, 0.075, 0.065),
        FUR,
        20,
        12
    )


# ==========================================
# EXPORT GLB
# ==========================================

character = [
    o for o in bpy.context.scene.objects
    if o.type in {'MESH', 'CURVE'}
]

bpy.ops.object.select_all(action='DESELECT')

for o in character:
    o.select_set(True)

bpy.context.view_layer.objects.active = head

glb_path = os.path.join(OUT, 'capybara.glb')

bpy.ops.export_scene.gltf(
    filepath=glb_path,
    export_format='GLB',
    use_selection=True,
    export_apply=True
)

print('GLB exported:', glb_path)


# ==========================================
# RENDER SETTINGS - CPU ONLY
# ==========================================

sc = bpy.context.scene

# Use Cycles CPU instead of GPU / Vulkan
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = 24

if hasattr(sc.cycles, 'use_denoising'):
    sc.cycles.use_denoising = True

# Disable GPU device usage
try:
    prefs = bpy.context.preferences.addons.get('cycles')

    if prefs:
        prefs.preferences.get_devices()

        for device in prefs.preferences.devices:
            device.use = False

except Exception as e:
    print('GPU disable notice:', e)

print('Render engine: Cycles')
print('Render device: CPU')


# ==========================================
# IMAGE SETTINGS
# ==========================================

sc.render.resolution_x = 900
sc.render.resolution_y = 900
sc.render.resolution_percentage = 100

sc.render.image_settings.file_format = 'PNG'
sc.render.film_transparent = False

sc.view_settings.view_transform = 'AgX'


# ==========================================
# WORLD
# ==========================================

world = bpy.data.worlds.new('Studio World')

world.node_tree.nodes['Background'].inputs[
    'Color'
].default_value = (0.48, 0.58, 0.72, 1)

world.node_tree.nodes['Background'].inputs[
    'Strength'
].default_value = 0.7

sc.world = world


# ==========================================
# GROUND
# ==========================================

bpy.ops.mesh.primitive_plane_add(
    size=200,
    location=(0, 0, -0.025)
)

ground = bpy.context.object
ground.name = 'Studio floor'

ground_mat = simple_mat(
    'Studio floor material',
    (0.72, 0.80, 0.88),
    0.9
)

ground.data.materials.append(ground_mat)


# ==========================================
# LIGHTING
# ==========================================

for name, loc, power, size in [
    ('Key', (-4, -5, 6), 850, 4),
    ('Fill', (4, -2, 3.5), 500, 3),
    ('Rim', (1, 4, 5), 1000, 3)
]:

    data = bpy.data.lights.new(name, 'AREA')
    data.energy = power
    data.shape = 'DISK'
    data.size = size

    ob = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(ob)

    ob.location = loc

    ob.rotation_euler = (
        Vector((0, -0.3, 1.0)) - ob.location
    ).to_track_quat('-Z', 'Y').to_euler()


# ==========================================
# CAMERA
# ==========================================

camdata = bpy.data.cameras.new('Preview Camera')

cam = bpy.data.objects.new(
    'Preview Camera',
    camdata
)

bpy.context.collection.objects.link(cam)

cam.location = (3.0, -5.7, 2.65)

target = Vector((0, -0.35, 1.0))

cam.rotation_euler = (
    target - cam.location
).to_track_quat('-Z', 'Y').to_euler()

camdata.lens = 55
sc.camera = cam


# ==========================================
# MAIN PREVIEW
# ==========================================

sc.render.filepath = os.path.abspath(
    'capybara_preview.png'
)

bpy.ops.render.render(write_still=True)

print('Main preview generated.')


# ==========================================
# TURNAROUND IMAGES
# ==========================================

views = [
    ('front', (0, -6, 1.2)),
    ('side', (6, 0, 1.2)),
    ('back', (0, 6, 1.2)),
    ('three_quarter', (4, -5, 2.2))
]

for name, loc in views:

    cam.location = loc

    cam.rotation_euler = (
        Vector((0, 0, 1.0)) - cam.location
    ).to_track_quat('-Z', 'Y').to_euler()

    camdata.type = 'ORTHO'
    camdata.ortho_scale = 3.35

    sc.render.filepath = os.path.abspath(
        f'capybara_{name}.png'
    )

    bpy.ops.render.render(write_still=True)

    print('Generated view:', name)


print('===================================')
print('CAPYBARA BUILD COMPLETED')
print('GLB AND PREVIEWS GENERATED')
print('===================================')
