"""Prepare a fixed new transfer panel; never import or evaluate a model."""
import argparse
import datetime
import hashlib
import importlib.metadata
import json
from pathlib import Path
import re
import time

HERE = Path(__file__).resolve().parent

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def write_new(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--old-inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    if re.fullmatch("[0-9a-f]{40}", args.source_commit) is None:
        raise ValueError("published source commit required")
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    result = {"schema": "pft.functional-kl.transfer-preparation.v1",
        "source_commit": args.source_commit,
        "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "complete": False, "model_imports": 0, "model_forwards": 0,
        "candidate_fits": 0, "automatic_retries": 0,
        "integrity_errors": [], "input_identities": {}}
    write_new(args.output / "STARTED.json", result)
    bound = {}
    failure = None
    try:
        protocol = json.loads((HERE / "DATA_PROTOCOL.json").read_text())
        freeze = json.loads((HERE / "DATA_SOURCE_FREEZE.json").read_text())
        required = {"prepare_transfer_inputs.py", "DATA_PROTOCOL.json", "tinyshakespeare_prefix.txt"}
        if set(freeze["files"]) != required:
            raise ValueError("data source binding must be complete")
        bound = {HERE / name: expected for name, expected in freeze["files"].items()}
        bound[args.tokenizer] = protocol["tokenizer_sha256"]
        bound[args.old_inputs] = protocol["old_input_archive_sha256"]
        for path, expected in bound.items():
            if sha(path) != expected:
                raise ValueError("registered source/input differs: " + path.name)
        if sha(HERE / "tinyshakespeare_prefix.txt") != protocol["corpus_prefix_sha256"]:
            raise ValueError("corpus prefix protocol differs")
        result["source_freeze_sha256"] = sha(HERE / "DATA_SOURCE_FREEZE.json")
        result["input_identities"] = {str(p): d for p, d in bound.items()}
        import numpy as np
        from tokenizers import Tokenizer
        result["runtime"] = {"numpy": np.__version__, "tokenizers": importlib.metadata.version("tokenizers")}
        corpus = (HERE / "tinyshakespeare_prefix.txt").read_bytes()
        if len(corpus) != 65536 or not corpus.isascii():
            raise ValueError("registered ASCII prefix differs")
        tokenizer = Tokenizer.from_file(str(args.tokenizer))
        tokens = np.asarray(tokenizer.encode(corpus.decode("ascii")).ids, dtype=np.int64)
        starts = np.asarray(protocol["token_starts"], dtype=np.int64)
        if len(starts) != 32 or not np.array_equal(starts, 4096 + 160 * np.arange(32)):
            raise ValueError("registered starts differ")
        if tokens.ndim != 1 or int(starts[-1]) + 128 >= len(tokens):
            raise ValueError("fixed panel does not fit the fixed prefix; no replacement")
        contexts = np.stack([tokens[i:i + 128] for i in starts])
        labels = tokens[starts + 128]
        if (contexts.shape != (32, 128) or labels.shape != (32,)
                or np.any(contexts < 0) or np.any(contexts >= 50304)
                or np.any(labels < 0) or np.any(labels >= 50304)):
            raise ValueError("registered token dimensions or vocabulary failed")
        with np.load(args.old_inputs, allow_pickle=False) as old:
            original_rows = []
            for name in old.files:
                if name.endswith("_prompt"):
                    row = old[name]
                    if row.shape == (128,):
                        original_rows.append(row.copy())
                if name in ("protection_contexts", "holdout_contexts"):
                    matrix = old[name]
                    if matrix.ndim != 2 or matrix.shape[1] != 128:
                        raise ValueError("old context width differs")
                    original_rows.extend(row.copy() for row in matrix)
        seen = {row.tobytes() for row in original_rows}
        new_keys = [row.tobytes() for row in contexts]
        if len(set(new_keys)) != 32 or any(key in seen for key in new_keys):
            raise ValueError("duplicate or old exact context; no new panel selection")
        target = args.output / "TRANSFER_INPUTS.npz"
        with target.open("xb") as stream:
            np.savez_compressed(stream, contexts=contexts, labels=labels, token_starts=starts)
        result.update(complete=True, corpus_prefix_tokens=len(tokens),
            token_starts=starts.tolist(), old_context_rows_compared=len(original_rows),
            exact_old_context_overlap_count=0,
            model_pretraining_unseen_claim=False, independent_iid_sample_claim=False,
            role="Fixed transfer panel excluded from all fitting and hyperparameter selection",
            archive={"filename": target.name, "bytes": target.stat().st_size, "sha256": sha(target)},
            arrays={name: {"shape": list(value.shape), "dtype": str(value.dtype),
                    "sha256": hashlib.sha256(value.tobytes()).hexdigest()}
                    for name, value in {"contexts": contexts, "labels": labels, "token_starts": starts}.items()})
    except BaseException as exc:
        failure = exc
        result["error"] = repr(exc)
    finally:
        for path, expected in bound.items():
            try:
                if sha(path) != expected:
                    result["integrity_errors"].append(path.name + " changed")
            except BaseException as exc:
                result["integrity_errors"].append(path.name + ": " + repr(exc))
        result["complete"] = bool(result["complete"] and not result["integrity_errors"] and failure is None)
        result["scientific_success"] = result["complete"]
        result["wall_seconds"] = time.monotonic() - started
        write_new(args.output / "RESULTS.json", result)
        print(json.dumps(result, allow_nan=False), flush=True)
    if failure is not None:
        raise failure
    if not result["complete"]:
        raise RuntimeError("preparation integrity failed")

if __name__ == "__main__":
    main()
