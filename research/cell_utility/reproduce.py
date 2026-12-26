"""Offline cross-repository replay, pinned inputs, no acquisition or activation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
LOCK = "ec5b241dd7014e63ede94402e15501a33eb94ef732fc3599317bbd9d1891785d"
EPOCHS = ("2f0c09259ed0f909c245901ead84526363d5d32ab7d348caf7e501aa0800795f",
          "0110990e62250242c4f26c0c6aec74658161e242a1ad1c8926598efccbb7ca49")
TIMES = {"native_ns", "wall_ns_including_spawn", "p50_ns", "p95_ns"}


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def manifest(chain):
    files = [p for p in HERE.iterdir() if p.suffix in (".py", ".rs", ".json")
             and p.name != "materials.json"]
    files.extend([HERE / "native/Cargo.toml", REPO / "codex-rs/Cargo.toml",
                  REPO / "codex-rs/hepta-intelligence/src/cell_circuit_route.rs",
                  REPO / "codex-rs/hepta-neuron/examples/head_contract_merge.rs"])
    for name in ("hepta-neuron", "hepta-types", "hepta-infer-core"):
        crate = REPO / "codex-rs" / name
        files.append(crate / "Cargo.toml")
        files.extend((crate / "src").rglob("*.rs"))
    bridge = chain / "qualification/trajectory-useful-learning"
    remote = [bridge / name for name in ("replay_cell_panel.py", "useful_learning_gate.py",
              "hia_residual_probe.py", "hia_full_residual_probe.py", "head_residual_q72_d65.hepta")]
    return {name: {str(p.relative_to(base)): digest(p) for p in paths}
            for name, base, paths in (("hepta-private-ci", REPO, files),
                                      ("Trillionnium-Chain", chain, remote))}


def stable(value):
    if isinstance(value, dict):
        return {k: stable(v) for k, v in value.items() if k not in TIMES}
    if isinstance(value, list):
        return [stable(x) for x in value]
    return value


def compare(result, target):
    if stable(json.loads(result)) != stable(json.loads((HERE / target).read_bytes())):
        raise ValueError("changed observation: "+target)
    print("matched", target, flush=True)


def main(args):
    chain, archive, build = args.chain, args.archive, args.build
    if args.inventory_only:
        print(json.dumps(manifest(chain), sort_keys=True, indent=2))
        return
    if json.loads((HERE / "materials.json").read_bytes()) != manifest(chain):
        raise ValueError("source or archived observation changed")
    if not (archive and build):
        raise ValueError("both --archive and --build are required")
    for name in ("temporal", "native_route", "replay", "head_contract_merge"):
        if not (build / name).is_file():
            raise ValueError("missing binary "+name)
    env = dict(os.environ, TAU=str(archive), CELL_BIN=str(build),
               TEMPORAL_BIN=str(build / "temporal"), OPENBLAS_NUM_THREADS="1",
               OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")

    def run(*command):
        return subprocess.check_output([sys.executable, "-B", *command], cwd=HERE, env=env, timeout=600)

    run("-m", "unittest", "discover", "-s", ".", "-p", "test_*.py")
    with tempfile.TemporaryDirectory() as temp:
        cache = Path(temp)
        if run("transfer.py", archive, build, cache).decode().strip() != LOCK:
            raise ValueError("mismatched fit")
        compare((cache/"freeze.json").read_bytes(), "freeze.json")
        run("transfer.py", archive, build, cache, "--evaluate", LOCK, "--chain", chain)
        for name in ("transfer_results.json", "chain_replay.json"):
            compare((cache/name).read_bytes(), name)
        compare(run("stream_owner.py", archive, cache/"weights.json"), "stream_results.json")
        compare(run("replica.py", archive, cache/"weights.json", "--epochs", *EPOCHS), "replica_results.json")
        compare(run("overlap.py", archive, cache/"panel.json"), "overlap_results.json")
        compare(run("outcomes.py", archive, cache), "outcome_results.json")
        compare(run("ambiguity.py"), "ambiguity_results.json")
        compare(run("rollout.py"), "rollout_results.json")
        for name in ("temporal", "temporal_budget"):
            compare(run(name+".py", build/"temporal"), name+"_results.json")
        compare(run("discover.py"), "discover_results.json")
        compare(run("route_study.py", archive, cache, build), "route_results.json")
        compare(run("ring_study.py", archive, cache), "ring_results.json")
        costs = json.loads(run("meter.py", archive, build, chain))
        if costs["original"] != json.loads((HERE / "transfer_results.json").read_bytes())["pins"]:
            raise ValueError("changed cost scope")
        print("new local observations", costs["costs"], costs["checks"], flush=True)
        if args.hepta:
            compare(run("hia_check.py", archive, build, cache, chain, args.hepta, args.compiler),
                    "hia_results.json")
        if args.growth:
            compare(run("growth.py"), "growth_results.json")
        print("completed local replay, HIA", bool(args.hepta), "growth", args.growth)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for flag in ("chain", "build", "archive", "hepta", "compiler"):
        parser.add_argument("--"+flag, type=lambda v: Path(v).resolve(), required=flag == "chain")
    parser.add_argument("--inventory-only", action="store_true")
    parser.add_argument("--growth", action="store_true")
    options = parser.parse_args()
    if bool(options.hepta) != bool(options.compiler):
        parser.error("pass --hepta and --compiler together")
    main(options)
