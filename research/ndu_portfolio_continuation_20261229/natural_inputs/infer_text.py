"""Load an exact private checkpoint and execute a new raw-text continuation."""
import argparse
import hashlib
import json
from pathlib import Path

import torch

from decode import continuation
from text_models import GRULanguageModel, hcsn_types


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--checkpoint-sha256", required=True)
    parser.add_argument("--kind", required=True, choices=("hcsn", "gru"))
    parser.add_argument("--width", type=int, required=True)
    parser.add_argument("--layers", type=int, required=True)
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--repo", default=str(Path(__file__).resolve().parents[3]))
    parser.add_argument("--seed", type=int, default=2941)
    parser.add_argument("--new-bytes", type=int, default=192)
    args = parser.parse_args()
    source = Path(args.checkpoint).read_bytes()
    actual = hashlib.sha256(source).hexdigest()
    if actual != args.checkpoint_sha256:
        raise ValueError("checkpoint identity differs from the selected training receipt")
    if args.kind == "hcsn":
        config_type, model_type = hcsn_types(args.repo)
        model = model_type(config_type(width=args.width, layers=args.layers, vocab_size=256, scan_mode="parallel"))
    else:
        model = GRULanguageModel(args.width, args.layers)
    torch.set_num_threads(2)
    model.load_state_dict(torch.load(args.checkpoint, weights_only=True, map_location="cpu"), strict=True)
    receipt = continuation(model, args.prompt, args.seed, args.new_bytes)
    receipt.update(checkpoint_sha256=actual, kind=args.kind, width=args.width, layers=args.layers,
                   loaded_with_weights_only=True)
    output = Path(args.output).resolve()
    repo = Path(args.repo).resolve()
    if output == repo or repo in output.parents:
        raise ValueError("private continuation artifacts must stay outside the repository")
    output.mkdir(parents=True, exist_ok=False)
    (output / "GENERATED.bin").write_bytes(bytes.fromhex(receipt["generated_hex"]))
    (output / "INFERENCE_RECEIPT.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
