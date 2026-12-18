"""Run unchanged Rust tests and all synthetic cases, including cancellation diagnostics."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

import compare


def compare_all(root, rustc, tmp):
    meta = json.loads((root / "fixtures.json").read_bytes())
    failure = None
    try:
        result = compare.verify(root, rustc, tmp)
    except AssertionError as err:
        if "inference parity failed" not in str(err):
            raise
        failure = str(err)
        result = {}
    # Use the very same executable that was just compiled by compare.verify.
    exe = tmp / "hx"
    table = root / "table.bin"
    output = dict(compiler=subprocess.check_output([rustc, "--version"], text=True).strip(),
                  source_sha256=sha256(compare.SRC.read_bytes()).hexdigest(),
                  original_tests=3, strict_failure=failure, fixtures=meta, cases={})
    for name in ("digits", "audio"):
        model = root / f"{name}.bin"
        if sha256(model.read_bytes()).hexdigest() != meta[name]["model_sha256"]:
            raise ValueError("model content changed")
        rows = []
        for i in range(meta[name]["items"]):
            x = root / f"{name}{i}.x"
            y = (root / f"{name}{i}.y").read_bytes()
            actual = subprocess.check_output([exe, table, model, x])
            a, b = compare.doubles(actual), compare.doubles(y)
            if len(a) != 16 * meta[name]["steps"] + 10 or len(a) != len(b):
                raise ValueError("output length mismatch")
            diffs = [abs(s - t) for s, t in zip(a, b)]
            predicted = a[-10:].index(max(a[-10:]))
            target = b[-10:].index(max(b[-10:]))
            row = dict(predicted=predicted, expected=target, wire_max_abs=max(diffs[:-10]),
                       logits_max_abs=max(diffs[-10:]),
                       rust_sha256=sha256(actual).hexdigest(), numpy_sha256=sha256(y).hexdigest(),
                       frames_sha256=sha256(x.read_bytes()).hexdigest(),
                       strict_pass=predicted == target and max(diffs) <= 2e-12)
            if not failure and result[name][i]["predicted"] != predicted:
                raise ValueError("inconsistent rerun")
            rows.append(row)
        output["cases"][name] = rows
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--rustc", default="rustc")
    args = parser.parse_args()
    with TemporaryDirectory() as d:
        print(json.dumps(compare_all(args.directory, args.rustc, Path(d)), indent=2))
