"""
Penguin Slide - Character Selection Floating Ice Platform
Creates a standalone stylized 3D platform matching the reference:
a round floating ice island with a thick snowy rim and faceted blue ice sides.

Run:
    blender -b --python-exit-code 1 -P tools/build_character_platform.py

Optional:
    blender -b --python-exit-code 1 -P tools/build_character_platform.py -- --no-render
    blender -b --python-exit-code 1 -P tools/build_character_platform.py -- --output /custom/path/platform.glb
"""

import argparse
import math
import os
import sys
import random

import bpy
import bmesh
from mathutils import Vector

# ---------------------------------------------------------------------------
# Arguments and paths
# ---------------------------------------------------------------------------

parser = argparse.ArgumentParser()
parser.add_argument("--no-render", action="store_true")
parser.add_argument("--output", default="")
args = parser.parse_args(
    sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "assets", "kit")
PREVIEW_DIR = os.path.join(ROOT, "preview")
os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(PREVIEW_DIR, exist_ok=True)

OUTPUT = args.output or os.path.join(OUT_DIR, "character_platform.glb")
os.makedirs(os.path.dirname(os.path.abspath(OUTPUT)), exist_ok=True)

TAU = math.tau
random.seed(23)

# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------

def srgb_to_linear(value):
    value = value / 255.0
    if value <= 0.04045:
        return value / 12.92
    return ((value + 0.055) / 1.055) ** 2.4


def color(hex_value):
    values = [int(hex_value[i:i + 2], 16) for i in (0, 2, 4)]
    return tuple(srgb_to_linear(v) for v in values) + (1.0,)


def make_material(name, hex_color, roughness=0.35, metallic=0.0,
                  emission=0.0):
    material = bpy.data.materials.new(name)
    material.diffuse_color = color(hex_color)
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = color(hex_color)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission > 0:
        emission_socket = bsdf.inputs.get("Emission Color")
        if emission_socket:
            emission_socket.default_value = color(hex_color)
        strength_socket = bsdf.inputs.get("Emission Strength")
        if strength_socket:
            strength_socket.default_value = emission
    return material


MAT_ICE_TOP = make_material("Ice - polished blue top", "65CFFB", 0.2, 0.08)
MAT_ICE_LIGHT = make_material("Ice - bright facets", "A5E9FF", 0.18, 0.05)
MAT_ICE_MID = make_material("Ice - cyan facets", "39AEEB", 0.24, 0.08)
MAT_ICE_DARK = make_material("Ice - deep blue facets", "1677C3", 0.3, 0.12)
MAT_SNOW = make_material("Snow - soft white", "F5FAFF", 0.72)
MAT_SNOW_SHADE = make_material("Snow - cool shadow", "D9EDFA", 0.8)
MAT_GLOW = make_material("Soft cyan glow", "42DFFF", 0.28, 0.0, 1.8)

# ---------------------------------------------------------------------------
# Mesh helpers
# ---------------------------------------------------------------------------

def create_mesh_object(name, vertices, faces, materials, material_indices=None):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.clear()
    for material in materials:
        mesh.materials.append(material)
    mesh.update()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    if material_indices:
        for polygon, index in zip(mesh.polygons, material_indices):
            polygon.material_index = index

    return obj


def add_bevel(obj, width=0.06, segments=3):
    modifier = obj.modifiers.new("Soft rounded edges", "BEVEL")
    modifier.width = width
    modifier.segments = segments
    modifier.limit_method = "ANGLE"

    normal = obj.modifiers.new("Weighted corner normals", "WEIGHTED_NORMAL")
    normal.keep_sharp = True
    return obj


def create_ice_body():
    """
    Broad floating circular body.
    The side wall is deliberately faceted, with irregular polygon panels
    and a slightly tapered underside like a chunky floating ice island.
    """
    segments = 48
    rings = [
        (2.75, 0.15),   # upper shoulder, under the snow lip
        (2.62, -0.30),
        (2.28, -0.78),
        (1.72, -1.08),
        (0.95, -1.23),
    ]

    vertices = []
    for ring_index, (radius, z) in enumerate(rings):
        for i in range(segments):
            angle = TAU * i / segments
            # Slight organic irregularity, kept subtle so the platform stays round.
            variation = 1.0 + 0.018 * math.sin(angle * 5.0 + ring_index)
            rr = radius * variation
            zz = z + 0.035 * math.sin(angle * 7.0 + ring_index * 1.7)
            vertices.append((rr * math.cos(angle), rr * math.sin(angle), zz))

    faces = []
    indices = []
    for ring_index in range(len(rings) - 1):
        for i in range(segments):
            a = ring_index * segments + i
            b = ring_index * segments + (i + 1) % segments
            c = (ring_index + 1) * segments + (i + 1) % segments
            d = (ring_index + 1) * segments + i

            # Split some quads into triangles for stylized ice facets.
            if (i + ring_index) % 3 == 0:
                faces.extend([(a, b, c), (a, c, d)])
                indices.extend([
                    random.choice([1, 2, 3]),
                    random.choice([1, 2, 3])
                ])
            else:
                faces.append((a, b, c, d))
                indices.append(random.choice([1, 1, 2, 3]))

    # Bottom cap
    bottom_center = len(vertices)
    vertices.append((0, 0, -1.25))
    last_ring_start = (len(rings) - 1) * segments
    for i in range(segments):
        faces.append((
            last_ring_start + i,
            last_ring_start + (i + 1) % segments,
            bottom_center
        ))
        indices.append(random.choice([2, 3]))

    body = create_mesh_object(
        "Platform_Ice_Faceted_Body",
        vertices,
        faces,
        [MAT_ICE_TOP, MAT_ICE_LIGHT, MAT_ICE_MID, MAT_ICE_DARK],
        indices
    )
    return body


def create_snow_rim():
    """Thick rounded snowy ring around the top edge."""
    segments = 64
    cross_segments = 12
    major_radius = 2.72
    minor_radius = 0.27
    center_z = 0.20

    vertices = []
    for i in range(segments):
        angle = TAU * i / segments
        # Gentle unevenness gives the snow a hand-shaped cartoon silhouette.
        wave = 0.035 * math.sin(angle * 5.0) + 0.02 * math.sin(angle * 9.0)
        for j in range(cross_segments):
            t = TAU * j / cross_segments
            radius = major_radius + (minor_radius + wave) * math.cos(t)
            z = center_z + (minor_radius * 0.82 + wave) * math.sin(t)
            vertices.append((radius * math.cos(angle),
                             radius * math.sin(angle), z))

    faces = []
    for i in range(segments):
        for j in range(cross_segments):
            a = i * cross_segments + j
            b = i * cross_segments + (j + 1) % cross_segments
            c = ((i + 1) % segments) * cross_segments + (j + 1) % cross_segments
            d = ((i + 1) % segments) * cross_segments + j
            faces.append((a, b, c, d))

    rim = create_mesh_object(
        "Platform_Snow_Rim",
        vertices,
        faces,
        [MAT_SNOW]
    )
    for polygon in rim.data.polygons:
        polygon.use_smooth = True
    return rim


def create_top_surface():
    """Flat, gently domed icy top where the character stands."""
    segments = 64
    rings = [
        (0.55, 0.315),
        (1.25, 0.305),
        (1.95, 0.285),
        (2.48, 0.245),
    ]

    vertices = [(0, 0, 0.32)]
    for radius, z in rings:
        for i in range(segments):
            angle = TAU * i / segments
            ripple = 0.018 * math.sin(angle * 6.0) * (radius / 2.5)
            vertices.append((
                radius * math.cos(angle),
                radius * math.sin(angle),
                z + ripple
            ))

    faces = []
    for i in range(segments):
        faces.append((0, 1 + i, 1 + (i + 1) % segments))

    for ring_index in range(len(rings) - 1):
        start_a = 1 + ring_index * segments
        start_b = start_a + segments
        for i in range(segments):
            faces.append((
                start_a + i,
                start_a + (i + 1) % segments,
                start_b + (i + 1) % segments,
                start_b + i
            ))

    top = create_mesh_object(
        "Platform_Ice_Top_Surface",
        vertices,
        faces,
        [MAT_ICE_TOP]
    )
    for polygon in top.data.polygons:
        polygon.use_smooth = True

    # A subtle inner highlight ring around the standing area.
    bpy.ops.mesh.primitive_torus_add(
        major_radius=1.78,
        minor_radius=0.018,
        major_segments=64,
        minor_segments=8,
        location=(0, 0, 0.315)
    )
    ring = bpy.context.object
    ring.name = "Platform_Subtle_Ice_Ring"
    ring.data.materials.append(MAT_ICE_LIGHT)
    for polygon in ring.data.polygons:
        polygon.use_smooth = True

    return top


def create_hanging_ice_chunks():
    """Small angular ice teeth hanging from the underside of the snow rim."""
    for i in range(15):
        angle = TAU * i / 15 + random.uniform(-0.08, 0.08)
        radius = random.uniform(2.60, 2.78)
        length = random.uniform(0.18, 0.48)
        width = random.uniform(0.10, 0.20)
        z_top = random.uniform(0.08, 0.18)

        x = radius * math.cos(angle)
        y = radius * math.sin(angle)

        bpy.ops.mesh.primitive_cone_add(
            vertices=6,
            radius1=width,
            radius2=width * 0.65,
            depth=length,
            location=(x, y, z_top - length * 0.42)
        )
        tooth = bpy.context.object
        tooth.name = "Platform_Snow_Ice_Drip_%02d" % i
        tooth.data.materials.append(
            MAT_ICE_LIGHT if i % 2 else MAT_SNOW_SHADE
        )
        tooth.rotation_euler[2] = angle
        bevel = tooth.modifiers.new("Rounded icy edge", "BEVEL")
        bevel.width = 0.035
        bevel.segments = 2
        tooth.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")


def create_lower_ice_facets():
    """A few larger crystal-like protrusions around the lower edge."""
    for i in range(9):
        angle = TAU * i / 9 + 0.18
        radius = random.uniform(2.05, 2.35)
        x = radius * math.cos(angle)
        y = radius * math.sin(angle)
        scale = random.uniform(0.22, 0.38)

        bpy.ops.mesh.primitive_ico_sphere_add(
            subdivisions=1,
            radius=1,
            location=(x, y, -0.78 + random.uniform(-0.12, 0.10))
        )
        crystal = bpy.context.object
        crystal.name = "Platform_Lower_Crystal_Facet_%02d" % i
        crystal.scale = (scale * 1.15, scale * 0.75, scale * 1.35)
        crystal.rotation_euler = (
            random.uniform(-0.4, 0.4),
            random.uniform(-0.4, 0.4),
            angle
        )
        crystal.data.materials.append(
            MAT_ICE_LIGHT if i % 2 else MAT_ICE_MID
        )


def create_soft_glow_ring():
    """Thin cyan accent under the island; decorative, not a collider."""
    bpy.ops.mesh.primitive_torus_add(
        major_radius=2.95,
        minor_radius=0.035,
        major_segments=96,
        minor_segments=10,
        location=(0, 0, -1.12)
    )
    glow = bpy.context.object
    glow.name = "Platform_Cyan_Glow_Ring"
    glow.data.materials.append(MAT_GLOW)
    for polygon in glow.data.polygons:
        polygon.use_smooth = True


def create_collider():
    """Godot import hint: simple box collider for the standing surface."""
    bpy.ops.mesh.primitive_cube_add(
        size=1,
        location=(0, 0, 0.23)
    )
    collider = bpy.context.object
    collider.name = "character_platform_0-convcolonly"
    collider.dimensions = (4.65, 4.65, 0.22)
    bpy.ops.object.transform_apply(
        location=False, rotation=False, scale=True
    )
    collider.display_type = "WIRE"
    collider.hide_render = True
    return collider


# ---------------------------------------------------------------------------
# UVs and export
# ---------------------------------------------------------------------------

def ensure_uvs():
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH":
            continue
        if obj.data.uv_layers:
            continue
        uv_layer = obj.data.uv_layers.new(name="UVMap")
        for polygon in obj.data.polygons:
            for loop_index in polygon.loop_indices:
                uv_layer.data[loop_index].uv = (0.0, 0.0)


def export_glb():
    bpy.ops.object.select_all(action="DESELECT")
    for obj in bpy.context.scene.objects:
        if obj.type == "MESH":
            obj.select_set(True)

    bpy.context.view_layer.objects.active = bpy.context.scene.objects.get(
        "Platform_Ice_Faceted_Body"
    )

    bpy.ops.export_scene.gltf(
        filepath=OUTPUT,
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True
    )
    print("EXPORTED PLATFORM:", OUTPUT)


# ---------------------------------------------------------------------------
# Preview scene
# ---------------------------------------------------------------------------

def setup_preview():
    scene = bpy.context.scene

    # Camera
    bpy.ops.object.camera_add(location=(7.8, -9.5, 6.4))
    camera = bpy.context.object
    camera.name = "Preview_Camera"
    target = Vector((0, 0, -0.20))
    camera.rotation_euler = (target - camera.location).to_track_quat(
        "-Z", "Y"
    ).to_euler()
    camera.data.lens = 48
    scene.camera = camera

    # Lighting
    bpy.ops.object.light_add(type="AREA", location=(1, -5, 8))
    key = bpy.context.object
    key.name = "Large_Soft_Key"
    key.data.energy = 950
    key.data.shape = "DISK"
    key.data.size = 7
    key.rotation_euler = (Vector((0, 0, 0)) - key.location).to_track_quat(
        "-Z", "Y"
    ).to_euler()

    bpy.ops.object.light_add(type="AREA", location=(-5, 1, 3))
    fill = bpy.context.object
    fill.name = "Blue_Fill"
    fill.data.energy = 650
    fill.data.color = (0.55, 0.78, 1.0)
    fill.data.size = 6
    fill.rotation_euler = (Vector((0, 0, 0)) - fill.location).to_track_quat(
        "-Z", "Y"
    ).to_euler()

    bpy.ops.object.light_add(type="AREA", location=(4, 4, 4))
    rim = bpy.context.object
    rim.name = "Back_Rim_Light"
    rim.data.energy = 800
    rim.data.color = (0.65, 0.88, 1.0)
    rim.data.size = 5
    rim.rotation_euler = (Vector((0, 0, 0)) - rim.location).to_track_quat(
        "-Z", "Y"
    ).to_euler()

    world = bpy.data.worlds.new("Snow_Blue_World")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = color("9BCFFF")
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.55
    scene.world = world

    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = 1200
    scene.render.resolution_y = 1200
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = os.path.join(PREVIEW_DIR, "character_platform.png")

    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass

    scene.render.image_settings.color_mode = "RGBA"
    scene.camera.data.dof.use_dof = False


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    # Reset Blender first. This removes all datablocks, including materials.
    # Therefore materials must be created AFTER the reset, not at module load.
    bpy.ops.wm.read_factory_settings(use_empty=True)

    global MAT_ICE_TOP, MAT_ICE_LIGHT, MAT_ICE_MID, MAT_ICE_DARK
    global MAT_SNOW, MAT_SNOW_SHADE, MAT_GLOW

    MAT_ICE_TOP = make_material("Ice - polished blue top", "65CFFB", 0.2, 0.08)
    MAT_ICE_LIGHT = make_material("Ice - bright facets", "A5E9FF", 0.18, 0.05)
    MAT_ICE_MID = make_material("Ice - cyan facets", "39AEEB", 0.24, 0.08)
    MAT_ICE_DARK = make_material("Ice - deep blue facets", "1677C3", 0.3, 0.12)
    MAT_SNOW = make_material("Snow - soft white", "F5FAFF", 0.72)
    MAT_SNOW_SHADE = make_material("Snow - cool shadow", "D9EDFA", 0.8)
    MAT_GLOW = make_material("Soft cyan glow", "42DFFF", 0.28, 0.0, 1.8)

    # Build the floating platform.
    create_ice_body()
    create_top_surface()
    create_snow_rim()
    create_hanging_ice_chunks()
    create_lower_ice_facets()
    create_soft_glow_ring()
    create_collider()

    ensure_uvs()

    # Export only the platform and its collider.
    export_glb()

    if not args.no_render:
        setup_preview()
        bpy.ops.render.render(write_still=True)
        print(
            "PREVIEW:",
            os.path.join(PREVIEW_DIR, "character_platform.png")
        )

    print("DONE: character platform generated successfully.")


if __name__ == "__main__":
    main()
