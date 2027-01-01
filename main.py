import bpy
import math
import os
import sys
from mathutils import Vector

# StoryBook Studio v0.1 — procedural Blender prototype
# Run: blender -b --python main.py -- --output output/storybook.mp4

def arg_value(flag, default):
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    return argv[argv.index(flag) + 1] if flag in argv else default

OUTPUT = os.path.abspath(arg_value("--output", "output/storybook.mp4"))
os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
for datablocks in (bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
    pass

def mat(name, color, roughness=0.72, metallic=0.0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (*color, 1)
    bs.inputs["Roughness"].default_value = roughness
    bs.inputs["Metallic"].default_value = metallic
    return m

leather = mat("Forest green leather", (0.025, 0.105, 0.075))
gold = mat("Embossed warm gold", (0.72, 0.43, 0.12), 0.32, 0.65)
paper = mat("Warm ivory paper", (0.88, 0.78, 0.58))
paper_edge = mat("Page edges", (0.67, 0.54, 0.35))
grass = mat("Velvet moss", (0.12, 0.27, 0.13))
trunk = mat("Tree bark", (0.20, 0.105, 0.055))
leaf1 = mat("Pine green", (0.08, 0.27, 0.15))
leaf2 = mat("Leaf highlights", (0.18, 0.39, 0.19))
fox_orange = mat("Fox copper", (0.78, 0.23, 0.065))
fox_cream = mat("Fox cream", (0.95, 0.78, 0.53))
dark = mat("Eyes and nose", (0.018, 0.012, 0.009), 0.25)
sky = mat("Deep twilight", (0.045, 0.085, 0.13))

def cube(name, loc, scale, material, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.name = name
    o.dimensions = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if material: o.data.materials.append(material)
    if bevel:
        mod = o.modifiers.new("Soft crafted edges", "BEVEL")
        mod.width = bevel
        mod.segments = 3
        o.modifiers.new("Weighted corner normals", "WEIGHTED_NORMAL")
    return o

def uv(name, loc, scale, material, segments=24, rings=16):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, radius=1, location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    if material: o.data.materials.append(material)
    bpy.ops.object.shade_smooth()
    return o

def cone(name, loc, radius1, radius2, depth, material, vertices=12):
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=radius1, radius2=radius2, depth=depth, location=loc)
    o = bpy.context.object
    o.name = name
    if material: o.data.materials.append(material)
    return o

def cylinder(name, loc, radius, depth, material, vertices=24):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=loc)
    o = bpy.context.object
    o.name = name
    if material: o.data.materials.append(material)
    return o

# Desk and book base
cube("Dark wooden stage", (0, 0, -0.34), (8.5, 8.5, 0.35), mat("Walnut", (0.075, 0.035, 0.018)), 0.12)
cube("Book lower cover", (0, 0, -0.08), (5.25, 3.65, 0.22), leather, 0.12)
cube("Page block", (0, 0, 0.075), (5.02, 3.43, 0.16), paper_edge, 0.055)
cube("Open left page", (-1.27, 0, 0.18), (2.48, 3.34, 0.055), paper, 0.035)
right_page = cube("Animated right page", (1.27, 0, 0.22), (2.48, 3.34, 0.055), paper, 0.035)
# Gold cover details
for y in (-1.45, 1.45):
    cube("Gold cover border", (0, y, -0.205), (4.85, 0.035, 0.018), gold, 0.008)
for x in (-2.35, 2.35):
    cube("Gold cover border", (x, 0, -0.205), (0.035, 2.92, 0.018), gold, 0.008)

# Page hinge animation: right page rotates over the spine.
right_page.rotation_mode = 'XYZ'
right_page.location = (1.27, 0, 0.22)
right_page.keyframe_insert(data_path="location", frame=1)
right_page.keyframe_insert(data_path="rotation_euler", frame=1)
right_page.rotation_euler[1] = math.radians(-2)
right_page.keyframe_insert(data_path="rotation_euler", frame=150)
right_page.rotation_euler[1] = math.radians(-178)
right_page.keyframe_insert(data_path="rotation_euler", frame=210)
right_page.rotation_euler[1] = math.radians(-180)
right_page.keyframe_insert(data_path="rotation_euler", frame=300)
# Set pivot at inner edge with origin moved to spine
bpy.context.scene.frame_set(1)
bpy.context.view_layer.objects.active = right_page
bpy.ops.object.origin_set(type='ORIGIN_CURSOR', center='MEDIAN')
# Use page turn as a stylized page flip; book stays visually stable.

# Pop-up forest on right page
# Ground island
ground = cube("Pop-up forest platform", (1.28, 0.0, 0.43), (2.35, 2.9, 0.20), grass, 0.12)
# Layered rolling hills
for loc, sc in [((1.25, 0.55, 0.55),(1.8,1.1,0.38)), ((1.9,-0.45,0.57),(1.1,1.2,0.42))]:
    h = uv("Paper hill", loc, sc, leaf1)
# Trees
for i, (x,y,h) in enumerate([(0.55,-0.85,1.15),(1.95,-0.85,1.35),(0.55,0.85,1.0),(2.0,0.75,1.15)]):
    cylinder("Folded paper tree trunk", (x,y,0.75+h*0.25), 0.075, h*0.55, trunk, 12)
    cone("Pop-up pine lower", (x,y,0.88+h*0.52), 0.42, 0.02, h*0.72, leaf1, 10)
    cone("Pop-up pine upper", (x,y,1.12+h*0.62), 0.30, 0.01, h*0.55, leaf2, 10)

# Tiny mushrooms and flowers
for x,y in [(0.75,-0.15),(1.65,0.25),(2.1,0.0)]:
    cylinder("Mushroom stem", (x,y,0.62), 0.035, 0.18, paper, 10)
    uv("Mushroom cap", (x,y,0.73), (0.13,0.12,0.07), fox_orange, 16, 8)

# Procedural cute fox, facing camera (-Y)
fox_root = bpy.data.objects.new("FOX_ROOT", None)
bpy.context.collection.objects.link(fox_root)
def parent_to(o, parent):
    o.parent = parent
    return o
body = uv("Fox body", (1.25,-0.35,0.91), (0.34,0.22,0.24), fox_orange)
parent_to(body, fox_root)
head = uv("Fox head", (1.25,-0.53,1.18), (0.27,0.24,0.25), fox_orange)
parent_to(head, fox_root)
muzzle = uv("Fox muzzle", (1.25,-0.75,1.10), (0.16,0.10,0.11), fox_cream)
parent_to(muzzle, fox_root)
nose = uv("Fox nose", (1.25,-0.84,1.13), (0.045,0.035,0.035), dark, 16, 8)
parent_to(nose, fox_root)
for x in (1.10,1.40):
    ear = cone("Fox pointed ear", (x,-0.50,1.43), 0.105, 0.012, 0.28, fox_orange, 12)
    parent_to(ear, fox_root)
for x in (1.16,1.34):
    eye = uv("Fox eye", (x,-0.735,1.23), (0.027,0.018,0.035), dark, 12, 8)
    parent_to(eye, fox_root)
tail = uv("Fox fluffy tail", (0.88,-0.22,0.98), (0.34,0.13,0.14), fox_orange)
parent_to(tail, fox_root)
tail_tip = uv("Fox tail cream tip", (0.63,-0.22,1.00), (0.12,0.14,0.13), fox_cream)
parent_to(tail_tip, fox_root)
# Animate fox small walk/bob
fox_root.location = (0,0,0)
fox_root.keyframe_insert(data_path="location", frame=1)
fox_root.location.x = 0.18
fox_root.keyframe_insert(data_path="location", frame=95)
fox_root.location.x = 0.30
fox_root.keyframe_insert(data_path="location", frame=145)
fox_root.location.x = 0.30
fox_root.keyframe_insert(data_path="location", frame=300)
# Blender's default Bezier interpolation is sufficient for this prototype.

# Title plaque
title = cube("Gold title plaque", (0,-1.78,0.045), (1.5,0.22,0.035), gold, 0.045)

# Camera
bpy.ops.object.camera_add(location=(0,-8.8,7.4))
cam = bpy.context.object
cam.name = "Storybook portrait camera"
target = Vector((0,0,0.55))
direction = target - cam.location
cam.rotation_euler = direction.to_track_quat('-Z','Y').to_euler()
cam.data.lens = 48
bpy.context.scene.camera = cam

# Lighting
bpy.ops.object.light_add(type='AREA', location=(-3.5,-4.5,7))
key = bpy.context.object
key.name = "Warm softbox"
key.data.energy = 1100
key.data.shape = 'DISK'
key.data.size = 5
key.rotation_euler = (Vector((0,0,0.4))-key.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.light_add(type='AREA', location=(4,2,5))
fill = bpy.context.object
fill.name = "Cool rim light"
fill.data.energy = 850
fill.data.color = (0.55,0.72,1.0)
fill.data.size = 4
fill.rotation_euler = (Vector((0,0,0.5))-fill.location).to_track_quat('-Z','Y').to_euler()

scene = bpy.context.scene
scene.render.engine = 'BLENDER_EEVEE_NEXT'
scene.eevee.taa_render_samples = 16
scene.render.resolution_x = 1080
scene.render.resolution_y = 1920
scene.render.resolution_percentage = int(os.environ.get('RENDER_SCALE', '50'))
scene.render.fps = 30
scene.frame_start = 1
scene.frame_end = 300
scene.world.color = (0.025,0.025,0.025)
scene.view_settings.view_transform = 'AgX'
scene.render.image_settings.file_format = 'FFMPEG'
scene.render.ffmpeg.format = 'MPEG4'
scene.render.ffmpeg.codec = 'H264'
scene.render.ffmpeg.constant_rate_factor = 'MEDIUM'
scene.render.filepath = OUTPUT
scene.camera.data.dof.use_dof = True
scene.camera.data.dof.focus_object = fox_root
scene.camera.data.dof.aperture_fstop = 8
scene.frame_set(1)

# Save a native project alongside the video for debugging/reuse.
blend_path = os.path.splitext(OUTPUT)[0] + ".blend"
bpy.ops.wm.save_as_mainfile(filepath=blend_path)
bpy.ops.render.render(animation=True)
print("STORYBOOK_RENDER_COMPLETE", OUTPUT, blend_path)
