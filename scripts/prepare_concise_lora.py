#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "huggingface-hub>=0.25",
#   "safetensors>=0.4",
#   "numpy>=1.26",
# ]
# ///
"""Download and filter the NemoChonk concise-think LoRA for Basalt (#4231).

Basalt's Mistral5 runtime LoRA loader mounts adapters on shared FFN weights
(`shared_w2`) without touching individual routed experts. This script downloads
`rdsm/NemoChonk-Nano-95B-A7B-Preview-concise-think-lora` and extracts the 5
supported MoE layers (`32, 33, 34, 36, 37` -> 10 BF16 tensors, ~2.29 MB) so
`nemochonk-concise` swaps in 0 ms on top of `nemochonk-nano-95b`.
"""

from __future__ import annotations

import argparse
import json
import struct
from pathlib import Path

from huggingface_hub import hf_hub_download

REPO_ID = "rdsm/NemoChonk-Nano-95B-A7B-Preview-concise-think-lora"
TARGET_LAYERS = {32, 33, 34, 36, 37}


def _keep_key(name: str) -> bool:
    if ".ffn.shared_w2.lora_" not in name:
        return False
    parts = name.split(".")
    for i, part in enumerate(parts):
        if part == "layers" and i + 1 < len(parts) and parts[i + 1].isdigit():
            return int(parts[i + 1]) in TARGET_LAYERS
    return False


def filter_safetensors_raw(src: Path, dst: Path, revision: str) -> list[str]:
    """Copy matching BF16 tensors byte-for-byte without needing torch."""
    raw = src.read_bytes()
    header_len = struct.unpack("<Q", raw[:8])[0]
    header = json.loads(raw[8 : 8 + header_len].decode("utf-8"))
    data_start = 8 + header_len

    new_header: dict[str, object] = {
        "__metadata__": {
            "source": f"{REPO_ID}@{revision[:8]}",
            "filtered": "shared_w2_only_L32_33_34_36_37",
        }
    }
    chunks: list[bytes] = []
    offset = 0
    kept: list[str] = []

    for key in sorted(header.keys()):
        if key == "__metadata__" or not _keep_key(key):
            continue
        meta = header[key]
        start, end = meta["data_offsets"]
        blob = raw[data_start + start : data_start + end]
        new_header[key] = {
            "dtype": meta["dtype"],
            "shape": meta["shape"],
            "data_offsets": [offset, offset + len(blob)],
        }
        chunks.append(blob)
        offset += len(blob)
        kept.append(key)

    if len(kept) != 10:
        raise RuntimeError(f"Expected 10 shared_w2 tensors, found {len(kept)}: {kept}")

    header_bytes = json.dumps(new_header, separators=(",", ":")).encode("utf-8")
    pad = (-len(header_bytes)) % 8
    header_bytes += b" " * pad

    dst.parent.mkdir(parents=True, exist_ok=True)
    with dst.open("wb") as f:
        f.write(struct.pack("<Q", len(header_bytes)))
        f.write(header_bytes)
        for chunk in chunks:
            f.write(chunk)

    return kept


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Basalt-compatible filtered concise LoRA.")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path(r"E:\Basalt\adapters\nemochonk-concise-think-lora-filtered"),
        help="Output adapter directory.",
    )
    parser.add_argument(
        "--revision",
        default="adaf3e59",
        help="HuggingFace revision or commit SHA (default: adaf3e59).",
    )
    args = parser.parse_args()

    print(f"Downloading {REPO_ID}@{args.revision} ...")
    weights_path = Path(
        hf_hub_download(repo_id=REPO_ID, filename="adapter_model.safetensors", revision=args.revision)
    )
    cfg_path = Path(
        hf_hub_download(repo_id=REPO_ID, filename="adapter_config.json", revision=args.revision)
    )
    src_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))

    out_dir: Path = args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    out_weights = out_dir / "adapter_model.safetensors"
    kept = filter_safetensors_raw(weights_path, out_weights, args.revision)

    out_cfg = {
        "peft_type": "LORA",
        "r": src_cfg.get("r", 32),
        "lora_alpha": float(src_cfg.get("lora_alpha", 32.0)),
        "bias": "none",
        "target_modules": ["shared_w2"],
        "base_model_name_or_path": src_cfg.get(
            "base_model_name_or_path", "mistralai/NemoChonk-Nano-95B-A7B-Preview"
        ),
    }
    (out_dir / "adapter_config.json").write_text(
        json.dumps(out_cfg, indent=2) + "\n", encoding="utf-8"
    )

    size_mb = out_weights.stat().st_size / (1024 * 1024)
    print(f"Wrote {len(kept)} BF16 tensors ({size_mb:.2f} MB) to {out_dir}")
    print("Point `nemochonk-concise` in basalt_config_multi.json at this folder (scale: 0.85).")


if __name__ == "__main__":
    main()
