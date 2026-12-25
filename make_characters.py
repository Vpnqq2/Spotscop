import bpy
import math
import os
from mathutils import Vector

# ------------------------------------------------------------
# Capybara GLB auto-rig + basic animation generator
# Input:  sample.glb in repository root
# Output: output/capybara_animated.glb
#
# IMPORTANT:
# This is an AUTOMATIC FIRST PASS. AI-generated single-mesh
# characters often need manual weight cleanup for production.
# ------------------------------------------------------------

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
INPUT_GLB = os.path.join(ROOT, "sample.glb")
OUTPUT_DIR = os.path.join(ROOT, "output")
OUTPUT_GLB = os.path.join(OUTPUT_DIR, "capybara_animated.glb")

# Character orientation assumptions after Blender's glTF import:
# Z = up, X = left/right, -Y = forward.
# If the imported character lies on its side, correct its rotation
# in Blender before rigging or adjust the import orientation.
FPS = 30

def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for datablocks in (bpy.data.actions, bpy.data.armatures, bpy.data.meshes):
        pass

def import_character(path):
    if not os.path.isfile(path):
        raise FileNotFoundError("Cannot find input GLB: " + path)
    bpy.ops.import_scene.gltf(filepath=path)
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError("The GLB did not contain any mesh objects.")
    # Keep every imported mesh and its materials/textures.
    bpy.context.view_layer.update()
    return meshes

def world_bounds(objects):
    points = []
    for obj in objects:
        for corner in obj.bound_box:
            points.append(obj.matrix_world @ Vector(corner))
    if not points:
        raise RuntimeError("Could not calculate character bounds.")
    mins = Vector((min(p.x for p in points), min(p.y for p in points), min(p.z for p in points)))
    maxs = Vector((max(p.x for p in points), max(p.y for p in points), max(p.z for p in points)))
    return mins, maxs

def make_bone(ebones, name, head, tail, parent=None, deform=True):
    b = ebones.new(name)
    b.head = head
    b.tail = tail
    b.use_deform = deform
    if parent:
        b.parent = parent
        b.use_connect = False
    return b

def build_armature(meshes):
    mins, maxs = world_bounds(meshes)
    size = maxs - mins
    center = (mins + maxs) * 0.5
    # Character is expected upright in Blender (Z-up).
    # Ratios make the rig adapt to the model's actual scale.
    h = size.z
    w = size.x
    d = size.y
    if h < max(w, d) * 0.72:
        print("WARNING: Character bounds do not look upright (Z-up).")
        print("Bounds size:", tuple(round(v, 4) for v in size))
        print("The rig may be placed incorrectly. Check model orientation.")

    x = max(w * 0.5, 0.05)
    z0 = mins.z
    z1 = maxs.z
    y = center.y
    # Approximate body landmarks. These are deliberately conservative
    # because the source is one fused mesh.
    z_ankle = z0 + h * 0.10
    z_knee = z0 + h * 0.27
    z_hip = z0 + h * 0.43
    z_spine = z0 + h * 0.56
    z_chest = z0 + h * 0.68
    z_neck = z0 + h * 0.79
    z_head = z0 + h * 0.88
    z_top = z1
    arm_y = y
    arm_x = x * 0.90
    elbow_x = x * 1.00
    wrist_x = x * 1.02
    front_y = mins.y - d * 0.02

    arm_data = bpy.data.armatures.new("Capybara_Armature")
    rig = bpy.data.objects.new("Capybara_Rig", arm_data)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    root = make_bone(eb, "root", (center.x, y, z0), (center.x, y, z_hip), deform=False)
    pelvis = make_bone(eb, "pelvis", (center.x, y, z_hip), (center.x, y, z_spine), root)
    spine = make_bone(eb, "spine", (center.x, y, z_spine), (center.x, y, z_chest), pelvis)
    chest = make_bone(eb, "chest", (center.x, y, z_chest), (center.x, y, z_neck), spine)
    neck = make_bone(eb, "neck", (center.x, y, z_neck), (center.x, y, z_head), chest)
    head = make_bone(eb, "head", (center.x, y, z_head), (center.x, y, z_top), neck)

    for side, sign in (("L", 1), ("R", -1)):
        hip = (center.x + sign*x*0.28, y, z_hip)
        knee = (center.x + sign*x*0.30, y, z_knee)
        ankle = (center.x + sign*x*0.30, front_y, z_ankle)
        toe = (center.x + sign*x*0.30, front_y - d*0.16, z0 + h*0.035)
        thigh = make_bone(eb, f"thigh.{side}", hip, knee, pelvis)
        shin = make_bone(eb, f"shin.{side}", knee, ankle, thigh)
        make_bone(eb, f"foot.{side}", ankle, toe, shin)

        shoulder = (center.x + sign*arm_x, arm_y, z_chest*0.98)
        elbow = (center.x + sign*elbow_x, arm_y, z_spine + h*0.02)
        wrist = (center.x + sign*wrist_x, arm_y - d*0.015, z_hip + h*0.10)
        hand = (center.x + sign*wrist_x, arm_y - d*0.04, z_hip + h*0.035)
        upper = make_bone(eb, f"upper_arm.{side}", shoulder, elbow, chest)
        fore = make_bone(eb, f"forearm.{side}", elbow, wrist, upper)
        make_bone(eb, f"hand.{side}", wrist, hand, fore)

    bpy.ops.object.mode_set(mode="OBJECT")
    rig.show_in_front = True
    arm_data.display_type = "OCTAHEDRAL"

    # Automatic weights: best-effort starting point for a single fused mesh.
    for obj in meshes:
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        rig.select_set(True)
        bpy.context.view_layer.objects.active = rig
        try:
            bpy.ops.object.parent_set(type="ARMATURE_AUTO")
        except Exception as exc:
            print("Automatic weights failed for", obj.name, ":", exc)
            # Fallback: parent without weights so the script can report failure clearly.
            obj.parent = rig
            raise RuntimeError(
                "Automatic weights failed. This mesh may need topology cleanup "
                "or manual weight painting before animation export."
            )
        # Ensure armature modifier exists and points to this rig.
        if not any(m.type == "ARMATURE" and m.object == rig for m in obj.modifiers):
            mod = obj.modifiers.new("Capybara_Armature", "ARMATURE")
            mod.object = rig

    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    return rig, (center, size, z0, z1)

def key_pose(rig, frame, pose):
    bpy.context.scene.frame_set(frame)
    for bone_name, values in pose.items():
        pb = rig.pose.bones.get(bone_name)
        if not pb:
            continue
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = values
        pb.keyframe_insert(data_path="rotation_euler", frame=frame, group=bone_name)

def add_action(rig, name, frames, poses):
    action = bpy.data.actions.new(name)
    rig.animation_data_create()
    rig.animation_data.action = action
    for frame, pose in zip(frames, poses):
        key_pose(rig, frame, pose)
    # Make the action cyclic where appropriate.
    for fc in action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
        if name in ("Idle", "Run"):
            mod = fc.modifiers.new("CYCLES")
    rig.animation_data.action = None
    return action

def create_animations(rig):
    neutral = {}
    idle_a = {"spine": (0.025, 0, 0), "chest": (-0.025, 0, 0), "head": (0.015, 0, 0)}
    idle_b = {"spine": (-0.025, 0, 0), "chest": (0.025, 0, 0), "head": (-0.015, 0, 0)}
    add_action(rig, "Idle", [1, 16, 31], [idle_a, idle_b, idle_a])

    run_a = {
        "upper_arm.L": (0.55, 0, 0), "upper_arm.R": (-0.55, 0, 0),
        "forearm.L": (-0.25, 0, 0), "forearm.R": (0.25, 0, 0),
        "thigh.L": (-0.65, 0, 0), "thigh.R": (0.65, 0, 0),
        "shin.L": (0.35, 0, 0), "shin.R": (-0.35, 0, 0),
        "spine": (0.08, 0, 0)
    }
    run_b = {k: tuple(-v for v in val) for k, val in run_a.items()}
    add_action(rig, "Run", [1, 9, 17], [run_a, run_b, run_a])

    jump_a = {
        "upper_arm.L": (-0.75, 0, 0), "upper_arm.R": (-0.75, 0, 0),
        "thigh.L": (-0.35, 0, 0), "thigh.R": (-0.35, 0, 0),
        "spine": (-0.10, 0, 0)
    }
    jump_b = {"upper_arm.L": (0.15, 0, 0), "upper_arm.R": (0.15, 0, 0),
              "thigh.L": (0.25, 0, 0), "thigh.R": (0.25, 0, 0)}
    add_action(rig, "Jump", [1, 8, 16], [neutral, jump_a, jump_b])

    slide_a = {"spine": (0.45, 0, 0), "chest": (0.20, 0, 0),
               "upper_arm.L": (0.65, 0, 0), "upper_arm.R": (0.65, 0, 0),
               "thigh.L": (-0.55, 0, 0), "thigh.R": (-0.55, 0, 0)}
    slide_b = {"spine": (0.30, 0, 0), "chest": (0.10, 0, 0),
               "upper_arm.L": (0.45, 0, 0), "upper_arm.R": (0.45, 0, 0),
               "thigh.L": (-0.35, 0, 0), "thigh.R": (-0.35, 0, 0)}
    add_action(rig, "Slide", [1, 10, 20], [neutral, slide_a, slide_b])

    fall_a = {"spine": (0.65, 0, 0), "chest": (0.45, 0, 0),
              "upper_arm.L": (-0.9, 0, 0), "upper_arm.R": (0.9, 0, 0),
              "thigh.L": (0.55, 0, 0), "thigh.R": (-0.55, 0, 0)}
    add_action(rig, "Fall", [1, 10, 20], [neutral, fall_a, fall_a])

    # Put all actions on NLA tracks so the glTF exporter can include them.
    rig.animation_data_create()
    for action in list(bpy.data.actions):
        track = rig.animation_data.nla_tracks.new()
        track.name = action.name
        strip = track.strips.new(action.name, int(action.frame_range[0]), action)
        strip.name = action.name
        strip.action_frame_start = action.frame_range[0]
        strip.action_frame_end = action.frame_range[1]

def export_glb():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    bpy.ops.object.select_all(action="SELECT")
    bpy.context.scene.render.fps = FPS
    bpy.ops.export_scene.gltf(
        filepath=OUTPUT_GLB,
        export_format="GLB",
        export_animations=True,
        export_nla_strips=True,
        export_skins=True,
        export_apply=False
    )
    if not os.path.isfile(OUTPUT_GLB) or os.path.getsize(OUTPUT_GLB) < 1000:
        raise RuntimeError("GLB export failed or produced an unexpectedly small file.")
    print("SUCCESS:", OUTPUT_GLB, os.path.getsize(OUTPUT_GLB), "bytes")

def main():
    clear_scene()
    meshes = import_character(INPUT_GLB)
    rig, bounds = build_armature(meshes)
    create_animations(rig)
    export_glb()

if __name__ == "__main__":
    main()
