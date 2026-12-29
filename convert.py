#!/usr/bin/env python3
"""
Convert one image to a GLB using the official TripoSR run.py.
Place this file in the ROOT of the GitHub repository, beside the images/ folder.
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", required=True, help="Input image path")
    parser.add_argument("--repo-dir", default="TripoSR", help="Cloned TripoSR repository")
    parser.add_argument("--output-dir", default="output", help="Output directory")
    parser.add_argument("--chunk-size", type=int, default=512)
    parser.add_argument("--mc-resolution", type=int, default=128)
    parser.add_argument("--bake-texture", action="store_true")
    args = parser.parse_args()

    image = Path(args.image).resolve()
    repo = Path(args.repo_dir).resolve()
    output = Path(args.output_dir).resolve()
    runner = repo / "run.py"

    if not image.is_file():
        raise SystemExit(f"Input image does not exist: {image}")
    if not runner.is_file():
        raise SystemExit(f"TripoSR run.py does not exist: {runner}")

    output.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env["OMP_NUM_THREADS"] = env.get("OMP_NUM_THREADS", "4")
    env["MKL_NUM_THREADS"] = env.get("MKL_NUM_THREADS", "4")
    env["OPENBLAS_NUM_THREADS"] = env.get("OPENBLAS_NUM_THREADS", "4")
    env["PYTHONUNBUFFERED"] = "1"

    command = [
        sys.executable,
        str(runner),
        str(image),
        "--device", "cpu",
        "--output-dir", str(output),
        "--model-save-format", "glb",
        "--chunk-size", str(args.chunk_size),
        "--mc-resolution", str(args.mc_resolution),
    ]
    if args.bake_texture:
        command.append("--bake-texture")

    print("Input image:", image, flush=True)
    print("TripoSR directory:", repo, flush=True)
    print("Output directory:", output, flush=True)
    print("Running:", " ".join(command), flush=True)

    subprocess.run(command, cwd=str(repo), env=env, check=True)

    # TripoSR normally writes output/0/mesh.glb for the first input image.
    candidates = [
        output / "0" / "mesh.glb",
        output / "mesh.glb",
    ]
    generated = next((p for p in candidates if p.is_file() and p.stat().st_size > 1024), None)

    # If the output layout changes in a future TripoSR revision, find a GLB
    # under the output folder instead of silently reporting success.
    if generated is None:
        found = [p for p in output.rglob("*.glb") if p.is_file() and p.stat().st_size > 1024]
        if found:
            generated = max(found, key=lambda p: p.stat().st_size)

    if generated is None:
        raise SystemExit(
            "TripoSR completed but no non-empty GLB was found under "
            f"{output}. Inspect the TripoSR log and its output format."
        )

    final_glb = output / "result.glb"
    if generated.resolve() != final_glb.resolve():
        shutil.copy2(generated, final_glb)

    print(f"SUCCESS: {final_glb} ({final_glb.stat().st_size:,} bytes)", flush=True)


if __name__ == "__main__":
    main()
