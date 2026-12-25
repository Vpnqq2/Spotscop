import bpy
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INPUT_GLB = os.path.join(BASE_DIR, "sample.glb")
OUTPUT_FBX = os.path.join(BASE_DIR, "sample_mixamo.fbx")


def log(message):
    print("[MIXAMO EXPORT] " + str(message), flush=True)


def import_glb(path):
    if not os.path.isfile(path):
        raise FileNotFoundError("Cannot find input GLB: " + path)

    log("Importing: " + path)
    result = bpy.ops.import_scene.gltf(filepath=path)

    if "FINISHED" not in result:
        raise RuntimeError("GLB import did not finish.")

    meshes = [
        obj for obj in bpy.context.scene.objects
        if obj.type == "MESH"
    ]

    if not meshes:
        raise RuntimeError("The GLB contains no mesh objects.")

    log("Mesh objects found: " + str(len(meshes)))
    return meshes


def export_fbx_compatible(meshes, output_path):

    # Keep only mesh objects for Mixamo Auto-Rigging.
    bpy.ops.object.select_all(action="DESELECT")

    for obj in list(bpy.context.scene.objects):
        if obj.type != "MESH":
            bpy.data.objects.remove(obj, do_unlink=True)

    meshes = [
        obj for obj in bpy.context.scene.objects
        if obj.type == "MESH"
    ]

    if not meshes:
        raise RuntimeError("No mesh objects remain for FBX export.")

    for obj in meshes:
        obj.select_set(True)

    bpy.context.view_layer.objects.active = meshes[0]

    # Detect supported properties in this Blender version.
    operator = bpy.ops.export_scene.fbx

    supported = {
        prop.identifier
        for prop in operator.get_rna_type().properties
    }

    requested = {
        "filepath": output_path,
        "check_existing": False,
        "use_selection": True,
        "object_types": {"MESH"},
        "apply_unit_scale": True,
        "apply_scale_options": "FBX_SCALE_ALL",
        "bake_space_transform": False,
        "mesh_smooth_type": "FACE",
        "use_mesh_modifiers": True,
        "use_mesh_modifiers_render": True,
        "add_leaf_bones": False,
        "path_mode": "COPY",
        "embed_textures": True,
        "axis_forward": "-Z",
        "axis_up": "Y",
        "use_custom_props": False,
        "bake_anim": False,
    }

    kwargs = {
        key: value
        for key, value in requested.items()
        if key in supported
    }

    if "filepath" not in kwargs:
        raise RuntimeError("FBX exporter has no filepath property.")

    ignored = sorted(set(requested) - set(kwargs))

    if ignored:
        log("Ignoring unsupported options: " + ", ".join(ignored))

    log("Exporting FBX: " + output_path)

    result = operator(**kwargs)

    if "FINISHED" not in result:
        raise RuntimeError("FBX export did not finish: " + str(result))

    if not os.path.isfile(output_path):
        raise RuntimeError("FBX file was not created.")

    if os.path.getsize(output_path) == 0:
        raise RuntimeError("FBX file is empty.")

    log("SUCCESS: " + output_path)
    log("File size: " + str(os.path.getsize(output_path)) + " bytes")


def main():

    log("Starting GLB to FBX conversion")
    log("Blender version: " + bpy.app.version_string)
    log("Script directory: " + BASE_DIR)

    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

    meshes = import_glb(INPUT_GLB)

    export_fbx_compatible(
        meshes,
        OUTPUT_FBX
    )

    log("Conversion completed!")


if __name__ == "__main__":
    main()
