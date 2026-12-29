import bpy
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INPUT_GLB = ROOT / "tridify-e25251.glb"
OUTPUT_DIR = ROOT / "output"
OUTPUT_GLB = OUTPUT_DIR / "accessories_separated.glb"


def log(message):
    print(f"[GLB SPLITTER] {message}", flush=True)


def clear_scene():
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
    """Split disconnected mesh islands into separate Blender objects."""
    before = len([o for o in bpy.context.scene.objects if o.type == "MESH"])
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    result = bpy.ops.mesh.separate(type="LOOSE")
    bpy.ops.object.mode_set(mode="OBJECT")

    after = len([o for o in bpy.context.scene.objects if o.type == "MESH"])
    log(f"'{obj.name}': separated into {max(1, after - before + 1)} object(s) ({result}).")


def clean_and_name_objects():
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    # Remove empty mesh objects and assign stable, readable names.
    valid = []
    for obj in meshes:
        if obj.data is None or len(obj.data.vertices) == 0:
            bpy.data.objects.remove(obj, do_unlink=True)
            continue
        valid.append(obj)

    # Keep useful existing names when possible, but ensure uniqueness.
    for index, obj in enumerate(valid, start=1):
        base = (obj.name or "Accessory").strip().replace(" ", "_")
        if not base or base.lower().startswith("mesh"):
            base = "Accessory"
        obj.name = f"{base}_{index:02d}"
        obj.data.name = obj.name + "_Mesh"

    return valid


def export_glb(objects):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]

    result = bpy.ops.export_scene.gltf(
        filepath=str(OUTPUT_GLB),
        export_format="GLB",
        use_selection=True,
        export_apply=False,
        export_materials="EXPORT",
        export_texcoords=True,
        export_normals=True,
        export_colors=True,
        export_cameras=False,
        export_lights=False,
    )
    if "FINISHED" not in result:
        raise RuntimeError(f"GLB export failed: {result}")
    if not OUTPUT_GLB.exists() or OUTPUT_GLB.stat().st_size < 100:
        raise RuntimeError("Output GLB was not created correctly.")
    log(f"SUCCESS: {OUTPUT_GLB} ({OUTPUT_GLB.stat().st_size:,} bytes)")


def main():
    clear_scene()
    initial_meshes = import_glb(INPUT_GLB)

    # Iterate over a snapshot because separating creates new objects.
    for obj in list(initial_meshes):
        if obj.name in bpy.data.objects and obj.type == "MESH":
            separate_loose_parts(obj)

    objects = clean_and_name_objects()
    if not objects:
        raise RuntimeError("No usable mesh objects remain after separation.")

    log(f"Final independent mesh object count: {len(objects)}")
    if len(objects) == 1:
        log("WARNING: Only one connected mesh remains. The source may be welded together; loose-part separation cannot split touching geometry.")
    export_glb(objects)


if __name__ == "__main__":
    main()
