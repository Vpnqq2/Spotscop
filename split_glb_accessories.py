#!/usr/bin/env python3
import argparse
import os
import subprocess
import sys
from pathlib import Path

def main():
    p = argparse.ArgumentParser(description="Convert one image to GLB with TripoSR.")
    p.add_argument("--image", required=True)
    p.add_argument("--repo-dir", default="TripoSR")
    p.add_argument("--output-dir", default="output")
    p.add_argument("--chunk-size", type=int, default=512)
    p.add_argument("--mc-resolution", type=int, default=128)
    p.add_argument("--bake-texture", action="store_true")
    a = p.parse_args()

    image = Path(a.image).resolve()
    repo = Path(a.repo_dir).resolve()
    output = Path(a.output_dir).resolve()
    if not image.is_file():
        raise SystemExit(f"Input image not found: {image}")
    if image.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
        raise SystemExit("Supported formats: PNG, JPG, JPEG, WEBP")
    run_py = repo / "run.py"
    if not run_py.is_file():
        raise SystemExit(f"TripoSR run.py not found: {run_py}")

    output.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.setdefault("OMP_NUM_THREADS", "4")
    env.setdefault("MKL_NUM_THREADS", "4")
    env.setdefault("OPENBLAS_NUM_THREADS", "4")
    env["PYTHONUNBUFFERED"] = "1"

    cmd = [
        sys.executable, str(run_py), str(image),
        "--device", "cpu",
        "--output-dir", str(output),
        "--model-save-format", "glb",
        "--chunk-size", str(a.chunk_size),
        "--mc-resolution", str(a.mc_resolution),
    ]
    if a.bake_texture:
        cmd.append("--bake-texture")
    print("Starting TripoSR on CPU:", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=str(repo), env=env, check=True)

    generated = output / "0" / "mesh.glb"
    if not generated.is_file() or generated.stat().st_size < 1024:
        raise SystemExit("TripoSR did not produce a valid mesh.glb")
    final_file = output / "result.glb"
    final_file.write_bytes(generated.read_bytes())
    print(f"SUCCESS: {final_file} ({final_file.stat().st_size:,} bytes)")

if __name__ == "__main__":
    main()
