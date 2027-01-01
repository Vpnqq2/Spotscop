#!/usr/bin/env python3
"""
StoryBook Studio - Blender 5.0.1 compatible prototype
Creates a vertical 9:16 animated pop-up storybook scene and renders an MP4.

Run:
  blender --background --python main.py -- --output output/storybook.mp4
Optional:
  --frames 300 --scale 50
"""

import bpy
import math
import os
import sys
import argparse
from mathutils import Vector

# ------------------------------------------------------------
# Arguments
# ------------------------------------------------------------

def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="output/storybook.mp4")
    parser.add_argument("--frames", type=int, default=300)
    parser.add_argument("--scale", type=int, default=int(os.environ.get("RENDER_SCALE", "50")))
    return parser.parse_args(argv)


def ensure_parent(path):
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)


# ------------------------------------------------------------
# Scene helpers
# ------------------------------------------------------------

def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for datablocks in (bpy.data.materials, bpy.data.curves, bpy.data.meshes, bpy.data.cameras, bpy.data.lights):
        # Keep datablocks cleanup conservative; Blender removes unused data on save.
        pass


def material(name, color, roughness=0.75, metallic=0.0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1.0)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return mat


def assign(obj, mat):
    if mat:
        obj.data.materials.append(mat)
    return obj


def cube(name, location, scale, mat, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    assign(obj, mat)
    if bevel:
        mod = obj.modifiers.new("Soft rounded edges", "BEVEL")
        mod.width = bevel
        mod.segments = 3
        obj.modifiers.new("Weighted corner normals", "WEIGHTED_NORMAL")
    return obj


def uv_sphere(name, location, scale, mat, segments=24, rings=12):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, radius=1, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    assign(obj, mat)
    bpy.ops.object.shade_smooth()
    return obj


def cone(name, location, radius1, radius2, depth, mat, vertices=24):
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=radius1, radius2=radius2, depth=depth, location=location)
    obj = bpy.context.object
    obj.name = name
    assign(obj, mat)
    bevel = obj.modifiers.new("Soft edges", "BEVEL")
    bevel.width = 0.035
    bevel.segments = 2
    obj.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
    return obj


def cylinder(name, location, radius, depth, mat, vertices=24):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=location)
    obj = bpy.context.object
    obj.name = name
    assign(obj, mat)
    bevel = obj.modifiers.new("Soft edges", "BEVEL")
    bevel.width = 0.025
    bevel.segments = 2
    obj.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
    return obj


def add_area_light(name, location, energy, size, target=(0, 0, 0)):
    bpy.ops.object.light_add(type="AREA", location=location)
    light = bpy.context.object
    light.name = name
    light.data.energy = energy
    light.data.shape = "DISK"
    light.data.size = size
    light.rotation_euler = (Vector(target) - light.location).to_track_quat("-Z", "Y").to_euler()
    return light


# ------------------------------------------------------------
# Book and pop-up world
# ------------------------------------------------------------

def make_page_mesh(name, width, height, thickness_mat, parent, z=0.13, grid_x=18, grid_y=10):
    # Curved page mesh, with its hinge on the book spine (local X=0).
    verts = []
    faces = []
    for j in range(grid_y + 1):
        v = j / grid_y
        y = (v - 0.5) * height
        for i in range(grid_x + 1):
            u = i / grid_x
            x = u * width
            # A slight natural curl at the outer edge.
            curl = 0.035 * (u ** 2) * math.sin(v * math.pi)
            verts.append((x, y, curl))
    for j in range(grid_y):
        for i in range(grid_x):
            a = j * (grid_x + 1) + i
            b = a + 1
            c = b + grid_x + 1
            d = a + grid_x + 1
            faces.append((a, b, c, d))
    mesh = bpy.data.meshes.new(name + " Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(thickness_mat)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    obj.location = (0, 0, z)
    solid = obj.modifiers.new("Paper thickness", "SOLIDIFY")
    solid.thickness = 0.012
    bevel = obj.modifiers.new("Soft paper edge", "BEVEL")
    bevel.width = 0.006
    bevel.segments = 2
    return obj


def create_book(mats):
    # The book lies in XY, with the spine along the Y axis.
    cube("Dark green book cover", (0, 0, 0.02), (4.55, 3.15, 0.22), mats["cover"], 0.10)
    cube("Page block", (0, 0, 0.145), (4.32, 2.98, 0.12), mats["page_edge"], 0.045)
    cube("Left inner page", (-1.06, 0, 0.222), (2.08, 2.82, 0.025), mats["paper"], 0.025)
    cube("Right inner page", (1.06, 0, 0.225), (2.08, 2.82, 0.025), mats["paper"], 0.025)

    # Raised spine and small gold corner accents.
    cube("Book spine", (0, 0, 0.17), (0.24, 3.12, 0.25), mats["cover_dark"], 0.06)
    for y in (-1.42, 1.42):
        cube("Gold cover detail", (0, y, 0.145), (4.25, 0.035, 0.025), mats["gold"], 0.012)

    # Hinge object at the central spine; the page mesh extends in +X.
    hinge = bpy.data.objects.new("Turning page hinge", None)
    bpy.context.collection.objects.link(hinge)
    hinge.location = (0.0, 0.0, 0.255)
    page = make_page_mesh("Animated turning page", 2.08, 2.82, mats["paper"], hinge, z=0.0)
    page.modifiers.new("Paper smoothing", "SUBSURF").levels = 1

    # Page turn animation around the spine.
    hinge.rotation_euler[2] = 0.0
    hinge.keyframe_insert(data_path="rotation_euler", frame=1)
    hinge.rotation_euler[2] = 0.0
    hinge.keyframe_insert(data_path="rotation_euler", frame=75)
    hinge.rotation_euler[2] = math.radians(-178)
    hinge.keyframe_insert(data_path="rotation_euler", frame=150)
    hinge.rotation_euler[2] = math.radians(-178)
    hinge.keyframe_insert(data_path="rotation_euler", frame=300)

    # Smooth the page-turn timing.
    if hinge.animation_data and hinge.animation_data.action:
        for fc in hinge.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"

    return hinge


def create_forest(m):
    # Low, stylized paper hills on the right page.
    for idx, (x, y, sx, sy, sz) in enumerate([
        (0.95, -0.25, 0.85, 0.58, 0.23),
        (1.75, 0.25, 0.62, 0.52, 0.20),
        (0.45, 0.62, 0.55, 0.42, 0.16),
    ]):
        uv_sphere(f"Soft green hill {idx}", (x, y, 0.48), (sx, sy, sz), m["hill"])

    # Pine trees made from trunks and stacked rounded cones.
    tree_positions = [
        (0.45, -0.35, 0.68), (1.12, 0.45, 0.82),
        (1.82, -0.35, 0.72), (1.62, 0.72, 0.64),
        (0.65, 0.88, 0.58)
    ]
    for idx, (x, y, h) in enumerate(tree_positions):
        cylinder(f"Tree trunk {idx}", (x, y, 0.50 + h * 0.34), 0.055, h * 0.68, m["wood"], 12)
        for layer in range(3):
            z = 0.58 + h * (0.42 + layer * 0.20)
            radius = 0.28 - layer * 0.055
            cone(f"Tree crown {idx}-{layer}", (x, y, z), radius, 0.015, 0.48, m["tree"], 16)

    # Bright little mushrooms.
    for idx, (x, y) in enumerate([(0.28, 0.15), (1.42, -0.70), (2.00, 0.22)]):
        cylinder(f"Mushroom stem {idx}", (x, y, 0.55), 0.055, 0.22, m["paper_white"], 16)
        uv_sphere(f"Mushroom cap {idx}", (x, y, 0.68), (0.17, 0.14, 0.09), m["mushroom"])

    # Small stepping stones.
    for idx in range(5):
        x = 0.25 + idx * 0.36
        y = -0.90 + 0.12 * math.sin(idx)
        uv_sphere(f"Path stone {idx}", (x, y, 0.39), (0.15, 0.11, 0.035), m["stone"])


def create_fox(m):
    # Friendly stylized fox assembled from simple smooth shapes.
    body = uv_sphere("Fox body", (1.18, -0.12, 0.88), (0.40, 0.23, 0.25), m["fox"])
    head = uv_sphere("Fox head", (1.48, -0.05, 1.13), (0.25, 0.23, 0.24), m["fox"])
    # Ears.
    for idx, x in enumerate((1.34, 1.58)):
        ear = cone(f"Fox ear {idx}", (x, -0.05, 1.39), 0.105, 0.012, 0.28, m["fox"], 20)
        ear.rotation_euler[1] = math.radians(-12 if idx == 0 else 12)
    # Cream muzzle and tail.
    uv_sphere("Fox muzzle", (1.66, -0.18, 1.06), (0.14, 0.13, 0.11), m["cream"])
    tail = uv_sphere("Fox fluffy tail", (0.78, -0.08, 0.96), (0.34, 0.15, 0.17), m["fox"])
    tail.rotation_euler[1] = math.radians(-24)
    uv_sphere("Tail cream tip", (0.53, -0.08, 1.10), (0.13, 0.14, 0.12), m["cream"])
    # Eyes and nose face toward camera.
    for idx, x in enumerate((1.42, 1.57)):
        uv_sphere(f"Fox eye {idx}", (x, -0.258, 1.17), (0.027, 0.018, 0.035), m["black"], 16, 8)
    uv_sphere("Fox nose", (1.76, -0.25, 1.07), (0.035, 0.025, 0.028), m["black"], 16, 8)

    # Gentle bob and a small forward movement.
    for obj in (body, head, tail):
        base_z = obj.location.z
        obj.location.z = base_z
        obj.keyframe_insert(data_path="location", frame=1)
        obj.location.z = base_z + 0.06
        obj.keyframe_insert(data_path="location", frame=45)
        obj.location.z = base_z
        obj.keyframe_insert(data_path="location", frame=90)
        obj.location.z = base_z + 0.04
        obj.keyframe_insert(data_path="location", frame=135)
        obj.location.z = base_z
        obj.keyframe_insert(data_path="location", frame=180)


def create_lighting_camera(m):
    world = bpy.context.scene.world
    world.color = (0.12, 0.12, 0.12)
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.035, 0.045, 0.065, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.35

    add_area_light("Large warm key", (1.0, -3.5, 7.0), 850, 5.0, (0, 0, 0))
    add_area_light("Soft fill", (-4.0, -1.0, 4.5), 500, 4.0, (0, 0, 0))
    add_area_light("Back rim", (2.5, 4.0, 5.0), 700, 3.0, (0, 0, 0))

    bpy.ops.object.camera_add(location=(0.0, -5.9, 8.7))
    camera = bpy.context.object
    camera.name = "Vertical storybook camera"
    target = Vector((0.0, 0.0, 0.55))
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 6.35
    bpy.context.scene.camera = camera


# ------------------------------------------------------------
# Build and render
# ------------------------------------------------------------

def setup_materials():
    return {
        "cover": material("Forest green leather", (0.035, 0.16, 0.105), 0.58),
        "cover_dark": material("Deep green spine", (0.018, 0.075, 0.052), 0.62),
        "gold": material("Muted gold", (0.72, 0.48, 0.16), 0.35, 0.55),
        "page_edge": material("Warm page edges", (0.73, 0.62, 0.43), 0.9),
        "paper": material("Ivory paper", (0.93, 0.86, 0.69), 0.92),
        "paper_white": material("Mushroom ivory", (0.95, 0.88, 0.72), 0.8),
        "hill": material("Meadow green", (0.25, 0.48, 0.24), 0.85),
        "tree": material("Pine green", (0.08, 0.29, 0.16), 0.8),
        "wood": material("Tree bark", (0.30, 0.16, 0.08), 0.9),
        "mushroom": material("Coral mushroom", (0.78, 0.19, 0.14), 0.6),
        "stone": material("Path stone", (0.55, 0.57, 0.48), 0.9),
        "fox": material("Fox orange", (0.88, 0.29, 0.075), 0.68),
        "cream": material("Fox cream", (0.96, 0.78, 0.53), 0.75),
        "black": material("Dark eyes", (0.018, 0.012, 0.01), 0.3),
    }


def setup_scene(args):
    clear_scene()
    scene = bpy.context.scene
    mats = setup_materials()

    create_book(mats)
    create_forest(mats)
    create_fox(mats)
    create_lighting_camera(mats)

    # Render engine: Blender 5.x uses BLENDER_EEVEE.
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = 32

    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = max(10, min(100, args.scale))
    scene.render.fps = 30
    scene.frame_start = 1
    scene.frame_end = max(2, args.frames)

    # Blender 5.0 changed the media selector: choose VIDEO before FFMPEG.
    image_settings = scene.render.image_settings
    if bpy.app.version >= (5, 0, 0):
        image_settings.media_type = "VIDEO"
        image_settings.file_format = "FFMPEG"
    else:
        image_settings.file_format = "FFMPEG"

    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.audio_codec = "NONE"
    scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
    scene.render.ffmpeg.ffmpeg_preset = "GOOD"

    scene.render.image_settings.color_mode = "RGB"
    scene.render.filepath = os.path.abspath(args.output)
    scene.render.use_file_extension = True

    # Color and sampling.
    scene.view_settings.view_transform = "AgX"
    scene.render.film_transparent = False

    # Set an initial frame and make the scene ready.
    scene.frame_set(1)
    return scene


def main():
    args = parse_args()
    ensure_parent(args.output)
    scene = setup_scene(args)

    blend_path = os.path.splitext(os.path.abspath(args.output))[0] + ".blend"
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print("STORYBOOK: starting render")
    print(f"STORYBOOK: Blender version {bpy.app.version_string}")
    print(f"STORYBOOK: output {os.path.abspath(args.output)}")
    print(f"STORYBOOK: frames {scene.frame_start}-{scene.frame_end}")

    bpy.ops.render.render(animation=True)

    # Verify that Blender actually produced the expected MP4.
    output_path = os.path.abspath(args.output)
    if not os.path.exists(output_path) or os.path.getsize(output_path) == 0:
        raise RuntimeError(f"Render finished but output file is missing: {output_path}")
    print(f"STORYBOOK: render complete: {output_path} ({os.path.getsize(output_path)} bytes)")


if __name__ == "__main__":
    main()
