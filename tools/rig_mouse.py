"""Blender: rig tools/character.glb, animate it, export models/mouse_anim.glb.

    blender --background --factory-startup --python tools/rig_mouse.py
"""
import json
import struct
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rig_data as rig  # noqa: E402

SOURCE = HERE / "character.glb"
OUT = HERE.parent / "models"
FEET = Vector((0, 0, 0.5))  # raise the model so its origin is under the feet

# glTF axes -> Blender axes
C = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))


def import_mesh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(SOURCE))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    assert len(meshes) == 1, "expected one mesh, found %d" % len(meshes)
    mesh = meshes[0]
    world = mesh.matrix_world.copy()
    mesh.parent = None
    mesh.data.transform(world)
    mesh.matrix_world = Matrix.Identity(4)
    for o in list(bpy.context.scene.objects):
        if o != mesh:
            bpy.data.objects.remove(o)
    mesh.name = "mouse_mesh"
    return mesh


def build_armature():
    data = bpy.data.armatures.new("mouse_rig")
    arm = bpy.data.objects.new("mouse_rig", data)
    bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for name, (parent, head, tail) in rig.BONES.items():
        b = data.edit_bones.new(name)
        b.head = C @ Vector(head) + FEET
        b.tail = C @ Vector(tail) + FEET
        if parent:
            b.parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm


def skin(mesh, arm):
    co = np.array([v.co for v in mesh.data.vertices])
    gltf = np.stack([co[:, 0], co[:, 2], -co[:, 1]], 1)
    for name, w in rig.weights(gltf).items():
        group = mesh.vertex_groups.new(name=name)
        for i in np.nonzero(w > 0.001)[0]:
            group.add([int(i)], float(w[i]), "REPLACE")
    mesh.data.transform(Matrix.Translation(FEET))
    mesh.parent = arm
    mesh.modifiers.new("Armature", "ARMATURE").object = arm


def animate(arm):
    bpy.context.scene.render.fps = rig.FPS
    arm.animation_data_create()
    for clip, (seconds, _loops) in rig.CLIPS.items():
        action = bpy.data.actions.new(clip)
        arm.animation_data.action = action
        frames = round(seconds * rig.FPS)
        for f in range(frames + 1):
            rot, move = rig.pose(clip, f / frames)
            for bone in arm.pose.bones:
                rest = bone.bone.matrix_local.to_3x3()
                turn = C @ Matrix(rig.rotation(*rot.get(bone.name, (0, 0, 0))).tolist()) @ C.transposed()
                bone.rotation_mode = "QUATERNION"
                bone.rotation_quaternion = (rest.inverted() @ turn @ rest).to_quaternion()
                bone.keyframe_insert("rotation_quaternion", frame=f)
                if bone.name == "root":
                    bone.location = rest.inverted() @ (C @ Vector(move))
                    bone.keyframe_insert("location", frame=f)
        arm.animation_data.action = None
        track = arm.animation_data.nla_tracks.new()
        track.name = clip
        track.strips.new(clip, 0, action)


def export():
    OUT.mkdir(exist_ok=True)
    glb = OUT / "mouse_anim.glb"
    bpy.ops.export_scene.gltf(filepath=str(glb), export_format="GLB",
                              export_animation_mode="NLA_TRACKS", export_skins=True)
    bpy.ops.export_scene.fbx(filepath=str(OUT / "mouse_anim.fbx"), add_leaf_bones=False,
                             bake_anim_use_nla_strips=True, bake_anim_use_all_actions=False,
                             path_mode="COPY", embed_textures=True)
    # fail the build if something is missing from the result
    raw = glb.read_bytes()
    info = json.loads(raw[20:20 + struct.unpack("<I", raw[12:16])[0]])
    names = {a["name"] for a in info.get("animations", [])}
    missing = set(rig.CLIPS) - names
    assert info.get("skins"), "no skeleton in the exported file"
    assert not missing, "missing animations: %s (got %s)" % (missing, names)
    print("OK:", glb, sorted(names))


mesh = import_mesh()
arm = build_armature()
skin(mesh, arm)
animate(arm)
export()
