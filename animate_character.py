import bpy
import os
import math
from mathutils import Vector

# ============================================================
# CAPYBARA RIG & ANIMATION
# Blender 5.x
# Input : sample.glb
# Output: output/capybara_animated.glb
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

INPUT_GLB = os.path.join(BASE_DIR, "sample.glb")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
OUTPUT_GLB = os.path.join(OUTPUT_DIR, "capybara_animated.glb")

FPS = 30

# ------------------------------------------------------------
# UTILITIES
# ------------------------------------------------------------

def log(message):
    print("[CAPYBARA] " + str(message))


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

    for datablocks in (
        bpy.data.meshes,
        bpy.data.curves,
        bpy.data.cameras,
        bpy.data.lights,
        bpy.data.armatures,
    ):
        pass


def import_character(path):
    if not os.path.isfile(path):
        raise FileNotFoundError(
            "Cannot find input GLB: " + path
        )

    log("Importing character: " + path)

    bpy.ops.import_scene.gltf(filepath=path)

    meshes = [
        obj for obj in bpy.context.scene.objects
        if obj.type == "MESH"
    ]

    if not meshes:
        raise RuntimeError(
            "No mesh objects found inside sample.glb"
        )

    log("Imported meshes: " + str(len(meshes)))

    return meshes


def get_character_bounds(meshes):
    points = []

    for obj in meshes:
        for corner in obj.bound_box:
            points.append(
                obj.matrix_world @ Vector(corner)
            )

    min_x = min(p.x for p in points)
    max_x = max(p.x for p in points)

    min_y = min(p.y for p in points)
    max_y = max(p.y for p in points)

    min_z = min(p.z for p in points)
    max_z = max(p.z for p in points)

    return {
        "min_x": min_x,
        "max_x": max_x,
        "min_y": min_y,
        "max_y": max_y,
        "min_z": min_z,
        "max_z": max_z,
        "center_x": (min_x + max_x) / 2,
        "center_y": (min_y + max_y) / 2,
        "height": max_z - min_z,
        "width": max_x - min_x,
        "depth": max_y - min_y,
    }


# ------------------------------------------------------------
# CREATE ARMATURE
# ------------------------------------------------------------

def create_rig(bounds):

    cx = bounds["center_x"]
    cy = bounds["center_y"]

    bottom = bounds["min_z"]
    top = bounds["max_z"]

    height = max(top - bottom, 0.1)
    width = max(bounds["width"], height * 0.25)

    def z(value):
        return bottom + height * value

    armature_data = bpy.data.armatures.new(
        "Capybara_Armature"
    )

    armature = bpy.data.objects.new(
        "Capybara_Rig",
        armature_data
    )

    bpy.context.collection.objects.link(armature)

    bpy.context.view_layer.objects.active = armature
    armature.select_set(True)

    bpy.ops.object.mode_set(mode="EDIT")

    bones = {}

    def add_bone(name, head, tail, parent=None, connected=False):
        bone = armature_data.edit_bones.new(name)
        bone.head = head
        bone.tail = tail

        if parent:
            bone.parent = bones[parent]

        bone.use_connect = connected
        bones[name] = bone

    # Main body
    add_bone(
        "root",
        (cx, cy, bottom),
        (cx, cy, z(0.18))
    )

    add_bone(
        "pelvis",
        (cx, cy, z(0.18)),
        (cx, cy, z(0.38)),
        "root"
    )

    add_bone(
        "spine",
        (cx, cy, z(0.38)),
        (cx, cy, z(0.56)),
        "pelvis"
    )

    add_bone(
        "chest",
        (cx, cy, z(0.56)),
        (cx, cy, z(0.72)),
        "spine"
    )

    add_bone(
        "neck",
        (cx, cy, z(0.72)),
        (cx, cy, z(0.82)),
        "chest"
    )

    add_bone(
        "head",
        (cx, cy, z(0.82)),
        (cx, cy, z(0.96)),
        "neck"
    )

    # Arms
    shoulder_z = z(0.68)
    elbow_z = z(0.49)
    hand_z = z(0.34)

    arm_x = width * 0.32
    hand_x = width * 0.48

    for side, sign in (("L", -1), ("R", 1)):

        add_bone(
            "upper_arm." + side,
            (cx + sign * arm_x, cy, shoulder_z),
            (cx + sign * hand_x, cy, elbow_z),
            "chest"
        )

        add_bone(
            "forearm." + side,
            (cx + sign * hand_x, cy, elbow_z),
            (cx + sign * hand_x, cy, hand_z),
            "upper_arm." + side
        )

        add_bone(
            "hand." + side,
            (cx + sign * hand_x, cy, hand_z),
            (cx + sign * hand_x, cy, z(0.28)),
            "forearm." + side
        )

    # Legs
    hip_z = z(0.28)
    knee_z = z(0.14)
    foot_z = bottom + height * 0.025

    leg_x = width * 0.16

    for side, sign in (("L", -1), ("R", 1)):

        add_bone(
            "thigh." + side,
            (cx + sign * leg_x, cy, hip_z),
            (cx + sign * leg_x, cy, knee_z),
            "pelvis"
        )

        add_bone(
            "shin." + side,
            (cx + sign * leg_x, cy, knee_z),
            (cx + sign * leg_x, cy, foot_z),
            "thigh." + side
        )

        add_bone(
            "foot." + side,
            (cx + sign * leg_x, cy, foot_z),
            (
                cx + sign * leg_x,
                cy - height * 0.08,
                foot_z
            ),
            "shin." + side
        )

    bpy.ops.object.mode_set(mode="OBJECT")

    armature.show_in_front = True
    armature.display_type = "WIRE"

    log("Armature created")

    return armature


# ------------------------------------------------------------
# AUTOMATIC SKINNING
# ------------------------------------------------------------

def bind_meshes(meshes, armature):

    for obj in meshes:

        if obj.type != "MESH":
            continue

        bpy.ops.object.select_all(action="DESELECT")

        obj.select_set(True)
        armature.select_set(True)

        bpy.context.view_layer.objects.active = armature

        try:
            bpy.ops.object.parent_set(
                type="ARMATURE_AUTO"
            )

            log("Automatic weights applied: " + obj.name)

        except Exception as error:

            log(
                "Automatic weights failed for "
                + obj.name + ": " + str(error)
            )

            # Safe fallback: keep the mesh attached to root.
            # This fallback does not provide full limb deformation.
            if "root" not in obj.vertex_groups:
                group = obj.vertex_groups.new(name="root")

                if len(obj.data.vertices) > 0:
                    group.add(
                        list(range(len(obj.data.vertices))),
                        1.0,
                        "REPLACE"
                    )

            obj.parent = armature

            modifier = None

            for mod in obj.modifiers:
                if mod.type == "ARMATURE":
                    modifier = mod
                    break

            if modifier is None:
                modifier = obj.modifiers.new(
                    "Capybara_Armature",
                    "ARMATURE"
                )

            modifier.object = armature

    bpy.ops.object.select_all(action="DESELECT")


# ------------------------------------------------------------
# ANIMATION HELPERS
# ------------------------------------------------------------

def set_rotation(armature, bone_name, x=0, y=0, z=0):

    bone = armature.pose.bones.get(bone_name)

    if bone:
        bone.rotation_mode = "XYZ"
        bone.rotation_euler = (
            math.radians(x),
            math.radians(y),
            math.radians(z)
        )


def set_location(armature, bone_name, x=0, y=0, z=0):

    bone = armature.pose.bones.get(bone_name)

    if bone:
        bone.location = (x, y, z)


def reset_pose(armature):

    for bone in armature.pose.bones:
        bone.location = (0, 0, 0)
        bone.rotation_mode = "XYZ"
        bone.rotation_euler = (0, 0, 0)
        bone.scale = (1, 1, 1)


def key_all(armature, frame):

    for bone in armature.pose.bones:
        bone.keyframe_insert(
            data_path="location",
            frame=frame,
            group=bone.name
        )

        bone.keyframe_insert(
            data_path="rotation_euler",
            frame=frame,
            group=bone.name
        )


def prepare_action(armature, name):

    reset_pose(armature)

    if armature.animation_data is None:
        armature.animation_data_create()

    armature.animation_data.action = None

    action = bpy.data.actions.new(name=name)

    armature.animation_data.action = action

    return action


# ------------------------------------------------------------
# IDLE ANIMATION
# ------------------------------------------------------------

def create_idle(armature):

    action = prepare_action(armature, "Idle")

    frames = [1, 16, 31]

    for frame in frames:

        reset_pose(armature)

        breathing = 1 if frame == 16 else 0

        set_rotation(
            armature,
            "chest",
            x=-2 * breathing
        )

        set_rotation(
            armature,
            "head",
            x=1 * breathing
        )

        key_all(armature, frame)

    return action, 31


# ------------------------------------------------------------
# RUN ANIMATION
# ------------------------------------------------------------

def create_run(armature):

    action = prepare_action(armature, "Run")

    for frame, phase in (
        (1, 0),
        (7, 1),
        (13, 0),
        (19, -1),
        (25, 0)
    ):

        reset_pose(armature)

        set_rotation(
            armature,
            "upper_arm.L",
            x=35 * phase
        )

        set_rotation(
            armature,
            "upper_arm.R",
            x=-35 * phase
        )

        set_rotation(
            armature,
            "forearm.L",
            x=-15
        )

        set_rotation(
            armature,
            "forearm.R",
            x=-15
        )

        set_rotation(
            armature,
            "thigh.L",
            x=-35 * phase
        )

        set_rotation(
            armature,
            "thigh.R",
            x=35 * phase
        )

        set_rotation(
            armature,
            "shin.L",
            x=20 if phase == 1 else 0
        )

        set_rotation(
            armature,
            "shin.R",
            x=20 if phase == -1 else 0
        )

        set_rotation(
            armature,
            "spine",
            x=3
        )

        key_all(armature, frame)

    return action, 25


# ------------------------------------------------------------
# JUMP ANIMATION
# ------------------------------------------------------------

def create_jump(armature):

    action = prepare_action(armature, "Jump")

    frames = [
        (1, 0),
        (6, 0.25),
        (12, 0.8),
        (18, 0.8),
        (25, 0.3),
        (31, 0)
    ]

    for frame, amount in frames:

        reset_pose(armature)

        set_location(
            armature,
            "root",
            z=amount * 0.35
        )

        set_rotation(
            armature,
            "thigh.L",
            x=-25 * amount
        )

        set_rotation(
            armature,
            "thigh.R",
            x=-25 * amount
        )

        set_rotation(
            armature,
            "upper_arm.L",
            x=-45 * amount
        )

        set_rotation(
            armature,
            "upper_arm.R",
            x=-45 * amount
        )

        key_all(armature, frame)

    return action, 31


# ------------------------------------------------------------
# SLIDE ANIMATION
# ------------------------------------------------------------

def create_slide(armature):

    action = prepare_action(armature, "Slide")

    frames = [
        (1, 0),
        (7, 1),
        (20, 1),
        (27, 0)
    ]

    for frame, amount in frames:

        reset_pose(armature)

        set_rotation(
            armature,
            "spine",
            x=55 * amount
        )

        set_rotation(
            armature,
            "chest",
            x=20 * amount
        )

        set_rotation(
            armature,
            "thigh.L",
            x=-55 * amount
        )

        set_rotation(
            armature,
            "thigh.R",
            x=-55 * amount
        )

        set_rotation(
            armature,
            "upper_arm.L",
            x=30 * amount
        )

        set_rotation(
            armature,
            "upper_arm.R",
            x=30 * amount
        )

        set_location(
            armature,
            "root",
            z=-0.08 * amount
        )

        key_all(armature, frame)

    return action, 27


# ------------------------------------------------------------
# FALL ANIMATION
# ------------------------------------------------------------

def create_fall(armature):

    action = prepare_action(armature, "Fall")

    frames = [
        (1, 0),
        (8, 0.4),
        (16, 1),
        (30, 1)
    ]

    for frame, amount in frames:

        reset_pose(armature)

        set_rotation(
            armature,
            "spine",
            x=75 * amount
        )

        set_rotation(
            armature,
            "chest",
            x=30 * amount
        )

        set_rotation(
            armature,
            "head",
            x=-20 * amount
        )

        set_rotation(
            armature,
            "upper_arm.L",
            x=-65 * amount
        )

        set_rotation(
            armature,
            "upper_arm.R",
            x=65 * amount
        )

        set_location(
            armature,
            "root",
            z=-0.12 * amount
        )

        key_all(armature, frame)

    return action, 30


# ------------------------------------------------------------
# CREATE NLA TRACKS
# ------------------------------------------------------------

def create_nla_tracks(armature, actions):

    if armature.animation_data is None:
        armature.animation_data_create()

    armature.animation_data.action = None

    for name, action, length in actions:

        track = armature.animation_data.nla_tracks.new()
        track.name = name

        strip = track.strips.new(
            name,
            1,
            action
        )

        strip.name = name
        strip.action_frame_start = 1
        strip.action_frame_end = length
        strip.blend_type = "REPLACE"
        strip.extrapolation = "NOTHING"

    log("NLA animation tracks created")


# ------------------------------------------------------------
# EXPORT GLB
# ------------------------------------------------------------

def export_glb():

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    log("Exporting GLB: " + OUTPUT_GLB)

    bpy.ops.object.select_all(action="SELECT")

    bpy.ops.export_scene.gltf(
        filepath=OUTPUT_GLB,
        export_format="GLB",
        use_selection=False,
        export_animations=True,
        export_nla_strips=True,
        export_skins=True,
        export_apply=False,
        export_materials="EXPORT",
        export_image_format="AUTO"
    )

    if not os.path.isfile(OUTPUT_GLB):
        raise RuntimeError("GLB export failed!")

    if os.path.getsize(OUTPUT_GLB) == 0:
        raise RuntimeError("Generated GLB is empty!")

    log(
        "SUCCESS! Output size: "
        + str(os.path.getsize(OUTPUT_GLB))
        + " bytes"
    )


# ------------------------------------------------------------
# MAIN
# ------------------------------------------------------------

def main():

    log("Starting Capybara animation pipeline")

    log("Script directory: " + BASE_DIR)
    log("Input file: " + INPUT_GLB)

    clear_scene()

    # Import original character
    meshes = import_character(INPUT_GLB)

    # Measure character
    bounds = get_character_bounds(meshes)

    log("Character height: " + str(bounds["height"]))
    log("Character width: " + str(bounds["width"]))

    # Create skeleton
    armature = create_rig(bounds)

    # Bind original meshes
    bind_meshes(meshes, armature)

    # Create animations
    actions = []

    actions.append(
        ("Idle", *create_idle(armature))
    )

    actions.append(
        ("Run", *create_run(armature))
    )

    actions.append(
        ("Jump", *create_jump(armature))
    )

    actions.append(
        ("Slide", *create_slide(armature))
    )

    actions.append(
        ("Fall", *create_fall(armature))
    )

    # Put animations in NLA
    create_nla_tracks(armature, actions)

    # Export final character
    export_glb()

    log("PIPELINE COMPLETED")


if __name__ == "__main__":
    main()
