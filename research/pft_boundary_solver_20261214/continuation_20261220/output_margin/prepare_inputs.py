"""Freeze exposed historical contexts and fixed, disjoint Alice panels."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from tokenizers import Tokenizer


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    root, output = args.workspace, args.destination
    if output.exists():
        raise ValueError("input archive already exists")
    tokenizer_path = root / "model_cache/pythia-14m/tokenizer.json"
    historical = root / "neuron_work/recovered_exposed_contexts.npz"
    alice = root / "data/alice.txt"
    expected = {
        tokenizer_path: "870f4e2baa6b683221fa52004d5d6f40ab8c9d31961617304b78c910c2c3caf2",
        historical: "e64675e3bf9b77a040fa442952ef6b9eadbb0740ee8371fa1a6dba66eb60c454",
        alice: "a3a27f8edbf7fcd9b8ba8435494440e24952deaa3e2f2d65192d4cb7ca403754"}
    for path, digest in expected.items():
        if sha(path) != digest:
            raise ValueError(f"source differs: {path.name}")
    tokens = np.asarray(Tokenizer.from_file(str(tokenizer_path)).encode(
        alice.read_text()).ids, dtype=np.int64)
    data, cases = {}, []
    with np.load(historical, allow_pickle=False) as prior:
        data["protection_contexts"] = prior["protection_contexts"].copy()
        data["protection_labels"] = prior["protection_labels"].copy()
        data["case_00_prompt"] = prior["target_context"][0].copy()
        data["case_00_target"] = prior["target_tokens"].copy()
        cases.append({"id": "case_00", "role": "same_exposed_two_token_boundary",
                      "target_length": 2})
    for offset in (1024, 4096, 8192):
        for length in (8, 16, 32):
            name = f"case_{len(cases):02d}"
            target = np.r_[tokens[offset + 128:offset + 128 + length], 0]
            if len(target) != length + 1 or 0 in target[:-1]:
                raise ValueError("registered target contains early EOS or is missing")
            data[name + "_prompt"] = tokens[offset:offset + 128].copy()
            data[name + "_target"] = target
            cases.append({"id": name, "role": "fixed_Alice_boundary",
                          "offset": offset, "target_length": length + 1})
    starts = 16000 + 160 * np.arange(64)
    if starts[-1] + 128 >= len(tokens):
        raise ValueError("fixed retention panel does not fit in source")
    data["holdout_contexts"] = np.stack([tokens[i:i + 128] for i in starts])
    data["holdout_labels"] = tokens[starts + 128]
    np.savez_compressed(output, **data)
    manifest = {"schema": "pft.margin-inputs.v1", "cases": cases,
                "corpus_tokens": len(tokens), "retention_starts": starts.tolist(),
                "retention_is_not_a_pretraining_holdout_claim": True,
                "old_final_split_read": False, "model_loaded": False,
                "sources": [{"filename": p.name, "sha256": d} for p, d in expected.items()],
                "archive": {"filename": output.name, "bytes": output.stat().st_size,
                            "sha256": sha(output)},
                "arrays": {k: {"shape": list(v.shape), "dtype": str(v.dtype),
                               "sha256": hashlib.sha256(v.tobytes()).hexdigest()}
                           for k, v in data.items()}}
    output.with_suffix(".json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"cases": len(cases), "archive_sha256": sha(output),
                      "model_forward_calls": 0}))


if __name__ == "__main__":
    main()
