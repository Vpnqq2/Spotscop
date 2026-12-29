import bpy
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INPUT_GLB = ROOT / "tridify-e25251.glb"
OUTPUT_DIR = ROOT / "output"
OUTPUT_GLB = OUTPUT_DIR / "accessories_separated.glb"

# This script separates disconnected mesh islands. It does NOT infer which
# islands belong to the same real-world accessory.


def log(message):
    print(f"[GLB SPLITTER] {message}", flush=True)


def clear_scene():
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)


def import_glb(path):
    if not path.is_file():
        raise FileNotFoundError(
            f"Input GLB not found: {path}\n"
            "Place tridify-e25251.glb in the repository root."
        )
    log(f"Importing {path.name} ({path.stat().st_size:,} bytes)")
    result = bpy.ops.import_scene.gltf(filepath=str(path))
    if "FINISHED" not in result:
        raise RuntimeError(f"GLB import failed: {result}")
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError("The GLB contains no mesh objects.")
    log(f"Imported {len(meshes)} mesh object(s).")
    return meshes


def separate_loose_parts(obj):
    """Separate every disconnected mesh island into its own Blender object."""
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    if obj.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    result = bpy.ops.mesh.separate(type="LOOSE")
    bpy.ops.object.mode_set(mode="OBJECT")
    log(f"Separated '{obj.name}' ({result}).")


def clean_and_name_objects():
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    valid = []
    for obj in meshes:
        if obj.data is None or len(obj.data.vertices) == 0:
            bpy.data.objects.remove(obj, do_unlink=True)
        else:
            valid.append(obj)

    for index, obj in enumerate(valid, start=1):
        # Keep material slots and mesh data; only make object/data names unique.
        base = (obj.name or "Accessory").strip().replace(" ", "_")
        if not base or base.lower().startswith("mesh"):
            base = "Part"
        obj.name = f"{base}_{index:05d}"
        obj.data.name = f"{obj.name}_Mesh"
    return valid


def export_glb(objects):
    if not objects:
        raise RuntimeError("No objects to export.")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]

    # Blender versions expose different glTF exporter properties. Build the
    # argument list from the properties supported by this installed version.
    operator = bpy.ops.export_scene.gltf
    supported = {p.identifier for p in operator.get_rna_type().properties}
    requested = {
        "filepath": str(OUTPUT_GLB),
        "export_format": "GLB",
        "use_selection": True,
        "export_apply": False,
        "export_materials": "EXPORT",
        "export_texcoords": True,
        "export_normals": True,
        "export_cameras": False,
        "export_lights": False,
    }
    kwargs = {key: value for key, value in requested.items() if key in supported}

    log(f"Exporting {len(objects)} mesh object(s) to GLB...")
    log(f"Blender version: {bpy.app.version_string}")
    result = operator(**kwargs)
    if "FINISHED" not in result:
        raise RuntimeError(f"GLB export failed: {result}")
    if not OUTPUT_GLB.exists() or OUTPUT_GLB.stat().st_size < 100:
        raise RuntimeError("Output GLB was not created correctly.")
    log(f"SUCCESS: {OUTPUT_GLB} ({OUTPUT_GLB.stat().st_size:,} bytes)")


def main():
    clear_scene()
    initial_meshes = import_glb(INPUT_GLB)

    for obj in list(initial_meshes):
        if obj.name in bpy.data.objects and obj.type == "MESH":
            separate_loose_parts(obj)

    objects = clean_and_name_objects()
    if not objects:
        raise RuntimeError("No usable mesh objects remain after separation.")

    log(f"Final independent mesh object count: {len(objects)}")
    if len(objects) > 500:
        log(
            "WARNING: The source produced a very large number of disconnected "
            "mesh islands. These are not necessarily complete accessories. "
            "This file preserves them as separate objects; automatic grouping "
            "into named accessories requires spatial/layout information."
        )
    elif len(objects) == 1:
        log(
            "WARNING: Only one connected mesh remains. Loose-part separation "
            "cannot split geometry that is welded together."
        )

    export_glb(objects)


if __name__ == "__main__":
    main()
