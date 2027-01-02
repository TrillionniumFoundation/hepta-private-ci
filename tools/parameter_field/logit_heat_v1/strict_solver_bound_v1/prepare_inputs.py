"""Extract frozen training arrays and copy existing B without evaluation."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import numpy as np

EXPECTED = {
    "input/frozen_data.npz": "96fd374d610fe583b67dd76c5f95d68771933feb4d67f9719262c1d2fe4896a3",
    "first_run/central/B.npy": "e27b4f3728bcf8692ba3a16b215616a983def5a4d35299a33b0873d8f491aa59",
    "first_run/logical_shards/B.npy": "1e8eede5e3592e49fb8bf38103b2e2bcc3d792b7cebb8b3fb0166384d12e31a3",
    "first_run/result.json": "363d69ac476b0f7e77a0987e20a9036879fb9916e6cee5965334d895948cc056",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    source = Path(args.source_root).resolve()
    for name, expected in EXPECTED.items():
        if hashlib.sha256((source/name).read_bytes()).hexdigest() != expected:
            raise ValueError("original identity mismatch: " + name)
    output = root/"input"
    output.mkdir(exist_ok=False)
    with np.load(source/"input/frozen_data.npz", allow_pickle=False) as arrays:
        np.savez(output/"train_only.npz", gates=arrays["train_gates"],
                 labels=arrays["train_labels"], ids=arrays["train_ids"])
    for name in ("central", "logical_shards"):
        shutil.copyfile(source/("first_run/"+name+"/B.npy"), output/(name+"_B.npy"))
    receipt = {"schema": "hepta.strict-gradient-input-extraction.v1", "original_files": EXPECTED,
               "loaded_arrays": ["train_gates", "train_labels", "train_ids"],
               "original_test_arrays_decoded": 0, "parameter_evaluations": 0, "new_fits": 0,
               "outputs": {str(path.relative_to(root)): {"bytes": path.stat().st_size,
                   "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                   for path in sorted(output.iterdir())}}
    (root/"INPUT_EXTRACTION.json").write_text(json.dumps(receipt, indent=2)+"\n")
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
