"""Check all three fixture attachments in a temporary tree. No network or Rust invocation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
BASE = HERE.with_name("causal_integration_20261229")
JOURNAL = HERE.with_name("causal_worker_20261229")
SRC = Path("codex-rs/hepta-neuron/src")
HOST = "f49b329c57c5ac812d5a6dbf1a5c3675b64e538c"


def check(ok, name):
    if not ok:
        raise ValueError(name)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(path, digest):
    data = path.read_bytes()
    check(sha(data) == digest, str(path))
    return data


def apply(root, patch):
    env = {**os.environ, "GIT_CEILING_DIRECTORIES": str(HERE)}
    for flags in (["--check"], []):
        subprocess.run(["git", "apply", *flags, str(patch)], check=True, cwd=root,
                       env=env, timeout=15)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", type=Path, required=True, help="untouched lookup source")
    host = parser.parse_args().host
    source = json.loads(pinned(BASE/"SOURCE.json",
        "a4a38d83aafc0e64ba5a00a0305366ac23c6a41939e3d5d3b15e35905c02e041"))
    check(source["host"] == HOST, "revision")
    paths = ["lib.rs", "cell_inference.rs", "cell_owner.rs", "cell_types.rs",
             "cell.rs", "cell_binding.rs", "inference_control.rs"]
    for name in paths:
        path = SRC/name
        raw = (host/path).read_bytes()
        actual = hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest()
        check(source["source"][str(path)] == actual, str(path))
    inference = (host/SRC/"cell_inference.rs").read_text().splitlines()
    order = (
        "pub fn infer_cell_with_clock", "owner.admit_inference(admission)?",
        "let dispatch_at_micros = clock_micros()", "control.execute_feature_view(&request)",
        "owner.record_host_queue_age(", "pub fn recover_cell_inference",
        ".ok_or(CellExecutionError::UnmeasuredQueueCost)?", ".read_feature(&request)",
    )
    lines = {}
    start = 0
    for text in order:
        line = next(i+1 for i in range(start, len(inference)) if text in inference[i])
        lines[text] = line
        start = line
    packet = pinned(BASE/"readouts.json",
        "297a88de9a61997330d10cc9908dfc3d721fc0df6757bf15cf2dc1aaffd96bc4")
    parent = pinned(BASE/"causal_registered.rs",
        "43196b58894989dfd4c2e748ff362adf39034e8170965f5e993ea7368e41221b")
    worker = pinned(JOURNAL/"causal_worker.rs",
        "ef5cf72d844dbb2c70b46a080cd1bdd571da4f4442778f8a6b6fc56f14d748d3")
    with tempfile.TemporaryDirectory(dir=HERE) as temp:
        src = Path(temp)/SRC
        src.mkdir(parents=True)
        (src/"lib.rs").write_bytes((host/SRC/"lib.rs").read_bytes())
        (src/"causal_registered.rs").write_bytes(parent)
        (src/"readouts.json").write_bytes(packet)
        (src/"causal_worker.rs").write_bytes(worker)
        (src/"causal_reopen.rs").write_bytes((HERE/"causal_reopen.rs").read_bytes())
        for patch in (BASE/"register.patch", JOURNAL/"attach.patch", HERE/"attach.patch"):
            apply(temp, patch)
        check((src/"causal_registered.rs").read_bytes() ==
              parent + b'\n#[path = "causal_worker.rs"]\nmod worker;\n', "worker attachment")
        check((src/"causal_worker.rs").read_bytes() ==
              worker + b'\n#[path = "causal_reopen.rs"]\nmod reopen;\n', "reopen attachment")
        staged = {file.name: sha(file.read_bytes()) for file in sorted(src.iterdir())}
    print(json.dumps({
        "kind": "offline_source_and_attachment_preflight", "host": HOST,
        "host_sources_rechecked": paths, "cell_inference_rs_ordered_calls": lines,
        "files": {name: sha((HERE/name).read_bytes()) for name in
                  ("verify.py", "causal_reopen.rs", "attach.patch")},
        "temporary_three_module_tree": staged, "ran_rust_in_this_verifier": False,
        "expected_child_exit_counts": {"71": 8, "72": 8, "73": 8, "74": 8},
        "expected_only": {"unmeasured_holds": 16, "post_measurement_recoveries": 8,
                          "committed_replays": 8, "negative_readback_trials": 32,
                          "pairs_of_equal_decisions": 8},
        "external_workers": 0, "authority": "DENY_ALL",
    }, indent=2))


if __name__ == "__main__":
    main()
