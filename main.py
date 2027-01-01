import bpy
import math
import os
import sys
import argparse
from mathutils import Vector

# ------------------------------------------------------------
# StoryBook Studio - Blender 5.x compatible prototype
# Creates a vertical 10-second storybook pop-up scene.
# ------------------------------------------------------------

def get_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="output/storybook.mp4")
    parser.add_argument("--frames", type=int, default=300)
    parser.add_argument("--fps", type=int, default=30)
    return parser.parse_args(argv)

def mat(name, color, roughness=0.75, metallic=0.0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1.0)
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    if bs:
        bs.inputs["Base Color"].default_value = (*color, 1.0)
        bs.inputs["Roughness"].default_value = roughness
        bs.inputs["Metallic"].default_value = metallic
    return m

def assign(obj, material):
    if material:
        obj.data.materials.append(material)
    return obj

def bevel(obj, amount=0.08, segments=3):
    if obj.type == "MESH":
        mod = obj.modifiers.new("Soft rounded edges", "BEVEL")
        mod.width = amount
        mod.segments = segments
        obj.modifiers.new("Weighted corner normals", "WEIGHTED_NORMAL")
    return obj

def cube(name, loc, scale, material, bevel_amount=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    assign(obj, material)
    if bevel_amount:
        bevel(obj, bevel_amount)
    return obj

def uv_sphere(name, loc, scale, material):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=1, location=loc)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    assign(obj, material)
    bpy.ops.object.shade_smooth()
    return obj

def cone(name, loc, radius1, radius2, depth, material, vertices=24):
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=radius1, radius2=radius2,
                                    depth=depth, location=loc)
    obj = bpy.context.object
    obj.name = name
    assign(obj, material)
    bevel(obj, 0.025, 2)
    return obj

def cylinder(name, loc, radius, depth, material):
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=radius, depth=depth, location=loc)
    obj = bpy.context.object
    obj.name = name
    assign(obj, material)
    bevel(obj, 0.025, 2)
    return obj

def make_text(body, loc, size, material, name="Story text"):
    bpy.ops.object.text_add(location=loc, rotation=(math.radians(90), 0, 0))
    obj = bpy.context.object
    obj.name = name
    obj.data.body = body
    obj.data.size = size
    obj.data.align_x = "CENTER"
    obj.data.extrude = 0.001
    assign(obj, material)
    return obj

def animate_rotation(obj, frame_a, rot_a, frame_b, rot_b):
    obj.rotation_euler = rot_a
    obj.keyframe_insert(data_path="rotation_euler", frame=frame_a)
    obj.rotation_euler = rot_b
    obj.keyframe_insert(data_path="rotation_euler", frame=frame_b)

def animate_location(obj, frame_a, loc_a, frame_b, loc_b):
    obj.location = loc_a
    obj.keyframe_insert(data_path="location", frame=frame_a)
    obj.location = loc_b
    obj.keyframe_insert(data_path="location", frame=frame_b)

def setup_scene(args):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for datablocks in (bpy.data.meshes, bpy.data.curves, bpy.data.cameras, bpy.data.lights):
        pass

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = 48
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = int(os.environ.get("RENDER_SCALE", "50"))
    scene.render.fps = args.fps
    scene.frame_start = 1
    scene.frame_end = args.frames
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
    scene.render.ffmpeg.ffmpeg_preset = "GOOD"
    scene.render.filepath = os.path.abspath(args.output)
    scene.render.film_transparent = False

    world = bpy.data.worlds.new("Warm studio world") if not bpy.data.worlds else bpy.data.worlds[0]
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.055, 0.075, 0.10, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.45

    # Materials
    cover = mat("Deep forest green leather", (0.025, 0.12, 0.085))
    gold = mat("Antique gold", (0.72, 0.43, 0.12), 0.35, 0.65)
    paper = mat("Warm ivory paper", (0.91, 0.84, 0.67))
    paper_edge = mat("Page edges", (0.72, 0.64, 0.48))
    ink = mat("Dark ink", (0.10, 0.075, 0.045))
    grass = mat("Forest grass", (0.12, 0.34, 0.18))
    hill = mat("Moss green", (0.22, 0.43, 0.23))
    trunk = mat("Tree bark", (0.22, 0.10, 0.045))
    leaf1 = mat("Pine green", (0.06, 0.25, 0.13))
    leaf2 = mat("Light pine", (0.12, 0.38, 0.19))
    orange = mat("Fox orange", (0.82, 0.25, 0.055))
    cream = mat("Fox cream", (0.96, 0.83, 0.61))
    black = mat("Eyes and nose", (0.018, 0.012, 0.01), 0.25)
    red = mat("Mushroom red", (0.72, 0.08, 0.055))
    white = mat("Mushroom spots", (0.96, 0.88, 0.68))

    # Book base and cover
    cube("Book back cover", (0, 0.18, 0), (5.7, 0.34, 7.1), cover, 0.16)
    cube("Book spine", (-2.72, -0.02, 0), (0.35, 0.52, 7.1), cover, 0.12)
    cube("Page block", (0.12, -0.015, 0), (5.25, 0.18, 6.75), paper_edge, 0.07)

    # Open pages
    left_page = cube("Left open page", (-1.30, -0.14, 0), (2.45, 0.075, 6.35), paper, 0.035)
    right_page = cube("Right page - turning", (1.28, -0.14, 0), (2.45, 0.075, 6.35), paper, 0.035)

    # Decorative cover title
    make_text("THE LITTLE", (0, -0.205, 1.15), 0.38, gold, "Cover title line 1")
    make_text("WONDER", (0, -0.208, 0.55), 0.55, gold, "Cover title line 2")
    make_text("BOOK", (0, -0.208, -0.05), 0.48, gold, "Cover title line 3")

    # Page text on left page
    make_text("A WORLD", (-1.30, -0.205, 1.75), 0.28, ink, "Page heading")
    make_text("BEYOND THE", (-1.30, -0.205, 1.20), 0.20, ink, "Page subheading")
    make_text("PAPER...", (-1.30, -0.205, 0.78), 0.25, ink, "Page text")

    # Pop-up landscape on the right page
    cube("Pop-up grassy platform", (1.25, -0.34, -0.55), (2.35, 0.18, 2.45), grass, 0.18)
    # rolling hills
    for i, (x, z, sx, sz) in enumerate([
        (0.55, -0.55, 0.75, 0.42), (1.55, -0.45, 0.85, 0.50), (2.05, -0.95, 0.55, 0.35)
    ]):
        uv_sphere("Rounded pop-up hill %d" % i, (x, -0.49, z), (sx, 0.22, sz), hill)

    # Trees
    for i, (x, z, height) in enumerate([(0.55, 0.35, 1.65), (1.55, 0.55, 1.95), (2.05, -0.10, 1.25)]):
        cylinder("Tree trunk %d" % i, (x, -0.62, z), 0.10, height * 0.48, trunk)
        cone("Tree lower foliage %d" % i, (x, -0.64, z + 0.35), 0.52, 0.02, 0.95, leaf1)
        cone("Tree upper foliage %d" % i, (x, -0.65, z + 0.82), 0.39, 0.01, 0.82, leaf2)

    # Mushrooms
    for i, (x, z) in enumerate([(0.48, -1.45), (2.08, -1.55)]):
        cylinder("Mushroom stem %d" % i, (x, -0.68, z + 0.16), 0.075, 0.32, cream)
        uv_sphere("Mushroom cap %d" % i, (x, -0.70, z + 0.36), (0.25, 0.16, 0.15), red)
        for j in range(3):
            uv_sphere("Mushroom spot", (x - 0.12 + j * 0.12, -0.85, z + 0.39), (0.035, 0.018, 0.025), white)

    # Friendly stylized fox built from simple smooth forms
    fox_root = bpy.data.objects.new("Fox animation root", None)
    bpy.context.collection.objects.link(fox_root)
    fox_parts = []
    fox_parts.append(uv_sphere("Fox body", (1.15, -0.92, -0.78), (0.48, 0.27, 0.32), orange))
    fox_parts.append(uv_sphere("Fox head", (1.53, -0.98, -0.38), (0.34, 0.27, 0.32), orange))
    fox_parts.append(cone("Fox left ear", (1.34, -0.98, -0.02), 0.16, 0.015, 0.42, orange))
    fox_parts.append(cone("Fox right ear", (1.72, -0.98, -0.02), 0.16, 0.015, 0.42, orange))
    fox_parts.append(uv_sphere("Fox muzzle", (1.76, -1.20, -0.48), (0.20, 0.12, 0.15), cream))
    fox_parts.append(uv_sphere("Fox nose", (1.91, -1.30, -0.45), (0.065, 0.045, 0.055), black))
    fox_parts.append(uv_sphere("Fox tail", (0.70, -0.92, -0.62), (0.38, 0.22, 0.20), orange))
    fox_parts.append(uv_sphere("Fox tail tip", (0.42, -0.94, -0.57), (0.16, 0.19, 0.16), cream))
    fox_parts.append(uv_sphere("Fox left eye", (1.60, -1.22, -0.34), (0.045, 0.035, 0.055), black))
    fox_parts.append(uv_sphere("Fox right eye", (1.78, -1.22, -0.34), (0.045, 0.035, 0.055), black))
    for x in (0.92, 1.36):
        fox_parts.append(cylinder("Fox leg", (x, -0.92, -1.12), 0.075, 0.38, orange))
    for part in fox_parts:
        part.parent = fox_root

    # Animation: gentle fox bob and page turn near the end
    fox_root.location = (0, 0, 0)
    fox_root.keyframe_insert(data_path="location", frame=1)
    fox_root.location = (0.10, 0, 0.10)
    fox_root.keyframe_insert(data_path="location", frame=80)
    fox_root.location = (0.0, 0, 0.0)
    fox_root.keyframe_insert(data_path="location", frame=160)
    fox_root.location = (-0.08, 0, 0.08)
    fox_root.keyframe_insert(data_path="location", frame=240)
    fox_root.location = (0, 0, 0)
    fox_root.keyframe_insert(data_path="location", frame=args.frames)

    # Page rotates around its inner edge using an origin empty.
    hinge = bpy.data.objects.new("Page turning hinge", None)
    bpy.context.collection.objects.link(hinge)
    hinge.location = (0.05, -0.14, 0)
    right_page.parent = hinge
    right_page.matrix_parent_inverse = hinge.matrix_world.inverted()
    # Move the page's origin close to the spine.
    bpy.context.view_layer.objects.active = right_page
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    right_page.location.x = 1.28
    hinge.rotation_euler = (0, 0, 0)
    hinge.keyframe_insert(data_path="rotation_euler", frame=1)
    hinge.rotation_euler = (0, 0, math.radians(-8))
    hinge.keyframe_insert(data_path="rotation_euler", frame=150)
    hinge.rotation_euler = (0, 0, math.radians(-165))
    hinge.keyframe_insert(data_path="rotation_euler", frame=args.frames)

    # Camera and lighting
    bpy.ops.object.camera_add(location=(0, -15.8, 0.15))
    camera = bpy.context.object
    camera.name = "Vertical storybook camera"
    camera.rotation_euler = (Vector((0, -0.2, 0)) - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.lens = 48
    scene.camera = camera

    bpy.ops.object.light_add(type="AREA", location=(-4.5, -7.0, 6.5))
    key = bpy.context.object
    key.name = "Large soft key light"
    key.data.energy = 1100
    key.data.shape = "DISK"
    key.data.size = 7
    key.rotation_euler = (Vector((0, 0, 0)) - key.location).to_track_quat("-Z", "Y").to_euler()

    bpy.ops.object.light_add(type="AREA", location=(4.0, -4.0, 2.5))
    fill = bpy.context.object
    fill.name = "Warm fill light"
    fill.data.energy = 650
    fill.data.color = (1.0, 0.78, 0.52)
    fill.data.size = 5
    fill.rotation_euler = (Vector((0, 0, 0)) - fill.location).to_track_quat("-Z", "Y").to_euler()

    scene.view_settings.view_transform = "AgX"
    scene.frame_set(1)
    return scene

def main():
    args = get_args()
    output = os.path.abspath(args.output)
    os.makedirs(os.path.dirname(output), exist_ok=True)
    scene = setup_scene(args)

    # Save the editable Blender project beside the video.
    blend_path = os.path.splitext(output)[0] + ".blend"
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)

    # Render animation to MP4.
    scene.render.filepath = output
    bpy.ops.render.render(animation=True)
    print("STORYBOOK_RENDER_COMPLETE:", output)
    print("BLEND_PROJECT_SAVED:", blend_path)

if __name__ == "__main__":
    main()
