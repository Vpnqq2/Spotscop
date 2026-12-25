import bpy
import os
import sys

# ------------------------------------------------------------
# Convert a GLB character to an FBX suitable for Mixamo upload.
#
# Put this script beside sample.glb, then run:
# blender -b --python prepare_for_mixamo.py
#
# Output: sample_mixamo.fbx
# ------------------------------------------------------------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INPUT_GLB = os.path.join(BASE_DIR, "sample.glb")
OUTPUT_FBX = os.path.join(BASE_DIR, "sample_mixamo.fbx")


def log(message):
    print("[MIXAMO EXPORT] " + str(message))


def main():
    if not os.path.isfile(INPUT_GLB):
        raise FileNotFoundError(
            "Cannot find sample.glb beside this script: " + INPUT_GLB
        )

    # Start with an empty scene.
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

    # Import the original GLB.
    log("Importing: " + INPUT_GLB)
    bpy.ops.import_scene.gltf(filepath=INPUT_GLB)

    meshes = [
        obj for obj in bpy.context.scene.objects
        if obj.type == "MESH"
    ]

    if not meshes:
        raise RuntimeError("The GLB contains no mesh objects.")

    log("Mesh objects found: " + str(len(meshes)))

    # Select mesh objects only. This intentionally excludes any existing
    # armature so Mixamo can attempt its own Auto-Rigging on the mesh.
    bpy.ops.object.select_all(action="DESELECT")
    for obj in meshes:
        obj.select_set(True)

    bpy.context.view_layer.objects.active = meshes[0]

    # Export an FBX with geometry and material/texture references.
    # COPY asks Blender to copy external textures where possible.
    os.makedirs(BASE_DIR, exist_ok=True)

    log("Exporting FBX: " + OUTPUT_FBX)
    result = bpy.ops.export_scene.fbx(
        filepath=OUTPUT_FBX,
        use_selection=True,
        object_types={'MESH'},
        apply_unit_scale=True,
        bake_space_transform=False,
        mesh_smooth_type='FACE',
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        path_mode='COPY',
        embed_textures=True,
        axis_forward='-Z',
        axis_up='Y'
    )

    if 'FINISHED' not in result:
        raise RuntimeError("Blender FBX export did not finish.")

    if not os.path.isfile(OUTPUT_FBX) or os.path.getsize(OUTPUT_FBX) == 0:
        raise RuntimeError("FBX file was not created or is empty.")

    log("SUCCESS")
    log("Output: " + OUTPUT_FBX)
    log("Size: " + str(os.path.getsize(OUTPUT_FBX)) + " bytes")
    log("Upload sample_mixamo.fbx to Mixamo, not the original ZIP/GLB.")


if __name__ == "__main__":
    main()
