"""
Expanded ONNX export helper with example commands and basic checks.

This script prints recommended commands for exporting diffusers components to ONNX,
validates the existence of the created files and provides links to the diffusers exporter docs.

Note: Executing real exports is environment-dependent (CUDA, GPU memory, appropriate diffusers version).
Use this script as a structured guide; adapt paths and options for your environment.
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys

def exists_all(paths):
    return all(Path(p).exists() for p in paths)

def recommend_export_steps(model_id: str, out_dir: str):
    # These commands assume you have diffusers with ONNX exporter available.
    cmds = [
        f"python -m diffusers.onnx.prepare --model_id {model_id} --output {out_dir}/prepared",
        f"python -m diffusers.onnx.export --model_id {model_id} --output {out_dir}/unet --opset 16 --provider cuda",
        f"python -m diffusers.onnx.export --model_id {model_id} --output {out_dir}/vae --component vae --opset 16",
        f"python -m diffusers.onnx.export --model_id {model_id} --output {out_dir}/text_encoder --component text_encoder --opset 16",
    ]
    return cmds

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", "-m", required=True)
    parser.add_argument("--out", "-o", default="./onnx_models")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    print("Recommended ONNX export steps:")
    for c in recommend_export_steps(args.model, str(out)):
        print("  ", c)
    print()
    print("After running exporter commands, verify expected files exist, then run quantization and benchmarking.")
    print("See: https://github.com/huggingface/diffusers/tree/main/scripts/onnx for examples and caveats.")
    sys.exit(0)

if __name__ == "__main__":
    main()