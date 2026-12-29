"""Check registered NPZ edit and test attachment, without changing either source tree."""
import argparse
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import tempfile

import numpy as np


HERE = Path(__file__).resolve().parent
STEM = HERE.with_name("causal_stem_20261229")
REGISTERED = HERE.with_name("causal_integration_20261229")
SIZES = ("compact", "0.1B", "0.5B", "1B")
SOURCE = "a4a38d83aafc0e64ba5a00a0305366ac23c6a41939e3d5d3b15e35905c02e041"
PARENT = "43196b58894989dfd4c2e748ff362adf39034e8170965f5e993ea7368e41221b"
FIXTURE = "297a88de9a61997330d10cc9908dfc3d721fc0df6757bf15cf2dc1aaffd96bc4"
RELEASE = "29a266de424cbe9aee465b47fb329a4e65d176c6bacbdad5d783f313c6fc26d2"
HOST = "f49b329c57c5ac812d5a6dbf1a5c3675b64e538c"


def check(ok, what):
    if not ok:
        raise ValueError(what)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pinned(path, digest):
    data = path.read_bytes()
    check(sha(data) == digest, str(path))
    return data


def check_host(pins, root):
    check(pins["host"] == HOST, "host revision")
    count = 0
    for group in ("source", "boundary", "review"):
        for name, digest in pins[group].items():
            raw = (root / name).read_bytes()
            check(hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest() == digest, name)
            count += 1
    return count


def check_patch():
    before = pinned(REGISTERED/"causal_registered.rs", PARENT)
    suffix = b'\n#[path = "causal_worker.rs"]\nmod worker;\n'
    patch = str(HERE/"attach.patch")
    with tempfile.TemporaryDirectory(dir=HERE) as td:
        src = Path(td)/"codex-rs/hepta-neuron/src/causal_registered.rs"
        src.parent.mkdir(parents=True)
        src.write_bytes(before)
        # Keep the disposable patch tree independent of any enclosing checkout.
        env = {**os.environ, 'GIT_CEILING_DIRECTORIES': str(HERE)}
        for args in (["--check"], []):
            subprocess.run(["git", "apply", *args, patch], cwd=td, env=env, check=True, timeout=15)
        check(src.read_bytes() == before + suffix, "registration delta")
        return sha(src.read_bytes())


def check_edit(size, packet, files):
    check(packet["manifest"] == RELEASE and len(packet["frames"]) == 4, "fixture shape")
    pair = []
    for file, expected in zip(("weights.npz", "ci_prior.npz"), packet["weights"], strict=True):
        name = f"results/{size}/{file}"
        raw = pinned(STEM/name, expected)
        check(files[name] == [len(raw), expected], name)
        with np.load(BytesIO(raw), allow_pickle=False) as data:
            check(sorted(data.files) == ["book", "gain", "head", "preset", "version"], name)
            check(str(data["preset"]) == size, name)
            pair.append({key: data[key] for key in data.files})
    parent, edited = pair
    expected = parent["head"].copy()
    check(expected.dtype == np.float32 and expected.shape[0] == 28, size)
    expected[8] *= np.float32(.75)
    expected[8, -1] += np.float32(.225)
    for key in parent:
        a = expected if key == "head" else parent[key]
        b = edited[key]
        check(a.shape == b.shape and a.dtype == b.dtype and a.tobytes() == b.tobytes(), key)
    n = int(np.count_nonzero(parent["head"] != edited["head"]))
    check(n == expected.shape[1], "row eight changed coefficients")
    return {"sha256_base": packet["weights"][0], "sha256_edit": packet["weights"][1],
            "edited_flat_row_zero_based": 8, "scalar_changes": n,
            "head_shape": list(expected.shape)}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--host", type=Path, help="Optional pinned host source before any patches")
    args = ap.parse_args()
    pins = json.loads(pinned(REGISTERED/"SOURCE.json", SOURCE))
    fixture = json.loads(pinned(REGISTERED/"readouts.json", FIXTURE))
    files = json.loads(pinned(STEM/"RELEASE.json", RELEASE))["files"]
    counts = {size: check_edit(size, p, files) for size, p in zip(SIZES, fixture, strict=True)}
    print(json.dumps({
        "kind": "local_offline_weight_and_source_verification",
        "host": HOST, "host_blobs_rechecked": check_host(pins, args.host) if args.host else 0,
        "source_manifest_sha256": SOURCE, "release_sha256": RELEASE, "fixture_sha256": FIXTURE,
        "registered_weights": counts, "scalar_changes": sum(p["scalar_changes"] for p in counts.values()),
        "original_parent_sha256": PARENT, "temporary_patched_parent_sha256": check_patch(),
        "sha256": {name: sha((HERE/name).read_bytes()) for name in
                   ("causal_worker.rs", "attach.patch", "verify.py")},
        "rust_executed_by_this_verifier": False, "live_worker_calls": 0,
        "independent_outcomes": 0, "authority": "DENY_ALL",
        "rust_test_expected_only": {"commits": 16, "pending_reopens": 8, "history_replays": 16,
                                    "registered_proposals": 4}
    }, indent=2))


if __name__ == "__main__":
    main()
