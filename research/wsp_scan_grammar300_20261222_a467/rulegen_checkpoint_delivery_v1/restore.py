"""Verify a delivery, then restore all 40 original candidate NPZ files in a new directory."""
from pathlib import Path
import json
import shutil
import sys
from checkpoint_codec import pin, load_params, decode


def restore(delivery, target):
    delivery, target = Path(delivery), Path(target)
    if target.exists():
        raise ValueError("output must be a new directory")
    manifest = json.loads((delivery / "DELIVERY_MANIFEST.json").read_text())
    for name, expected in manifest.items():
        if pin((delivery / name).read_bytes()) != expected:
            raise ValueError("damaged delivery member: " + name)
    base = load_params(delivery / "inputs/downloads/hf/weights/instances/ncc5c260f/model.npz")
    originals = json.loads((delivery / "ORIGINAL_EVIDENCE_CONTENTS.json").read_text())
    count = 0
    for name, expected in originals.items():
        output = target / name
        output.parent.mkdir(parents=True, exist_ok=True)
        words = delivery / (name + ".words")
        if words.is_dir():
            raw, child = decode(words, base)
            count += 1
        else:
            raw = (delivery / name).read_bytes()
        if pin(raw) != expected:
            raise ValueError("original evidence bytes differ: " + name)
        with output.open("xb") as f:
            f.write(raw)
    if count != 40:
        raise ValueError("expected exactly 40 original checkpoints")
    print(json.dumps({"restored_original_checkpoints": count, "original_content_files": len(originals),
                      "all_original_bytes_match": True, "target": str(target)}))


if __name__ == "__main__":
    restore(sys.argv[1], sys.argv[2])
