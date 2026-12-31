"""Independent frozen R4 source review. Does not import or execute R4 code.

Only source text, ASTs, archive metadata/field bytes and symbolic count formulas are
read. No registered observation, seed RNG, Stem, filter or readout is evaluated.
"""
import argparse
import ast
import hashlib
import io
import json
import math
from pathlib import Path
import struct
import zipfile

FROZEN_COMMIT = "4316505c3c540dcf183de84d7a827a99d3d1c908"
RECHECKED_COMMIT = "014bd327fe8df5fcff06cce6970ba37529949e21"
RELATIVE = Path("tools/hcsn/posterior_validation_20261230_r4")
GIT_BLOBS = {
    "__init__.py": "221ce25f6511c1164e56df44f3aff317d8b88bf9",
    "contract.py": "28db3748d48f2669de7ad006f31d31dd0965be20",
    "run.py": "1266d8e830372236b1c1e6a1abb4957d6346afad",
    "verify.py": "2d486d4d2274ec9ce1eb01b9a1e3b2207dd46be6",
    "execute.py": "b8afb4a344486fd8c7f0ab1a94b3d002845c45b3",
    "PROTOCOL_ZH.md": "fc3456623bfafb259d4d01acc3b827d14493b515",
    "SOURCE_MANIFEST.json": "64f08d278fb30838f8342763538e80fff05f0734",
    "SOURCE_ONLY_CHECK.json": "86d6fbda85f1a9d8aa8059fab48da9de0eab30bb",
}
ARRAY_HASHES = {
    "hcsn_prior": "e003236f2fa032efb1db42c48a240243e7f4369ff77161ad1554c90fae6f87f5",
    "hcsn_posterior_probe": "d6da1a416a44e6f2fa7817b587db7cb6643c78e84f2d2291a33ea6c55d0df8cd",
    "ewma_prior": "34ab9a89305be149b0f6ef73bc2b65a68261d66ffa68f72c11f96aa89fb22e6c",
    "ewma_posterior_probe": "0d9a565cc8f317fccbfc24187752a1ce0c9e68dcd6b4d54fabab70a245c617c7",
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def blob_sha(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()


def literal_assignments(tree):
    found = {}
    for node in tree.body:
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target = node.targets[0]
        try:
            value = ast.literal_eval(node.value)
        except (ValueError, TypeError):
            continue
        if isinstance(target, ast.Name):
            found[target.id] = value
        elif isinstance(target, ast.Tuple):
            if all(isinstance(part, ast.Name) for part in target.elts):
                found.update(zip((part.id for part in target.elts), value))
    return found


def old_scenario_literals(tree):
    def parse_call(node):
        assert isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "Scenario"
        values = [None, None, None, None, 0.0, ()]
        for i, item in enumerate(node.args):
            values[i] = ast.literal_eval(item)
        keys = ["name", "kind", "length", "reliability", "hazard", "switches"]
        for item in node.keywords:
            values[keys.index(item.arg)] = ast.literal_eval(item.value)
        return tuple(values)
    assignments = {n.targets[0].id: n.value for n in tree.body
                   if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)}
    base = assignments["BASE_SCENARIOS"]
    added = assignments["HELDOUT_SCENARIOS"]
    assert isinstance(base, ast.Tuple) and isinstance(added, ast.BinOp) and isinstance(added.op, ast.Add)
    assert isinstance(added.left, ast.Name) and added.left.id == "BASE_SCENARIOS"
    assert isinstance(added.right, ast.Tuple)
    return tuple(parse_call(item) for item in base.elts + added.right.elts)


def npy_parts(raw):
    stream = io.BytesIO(raw)
    assert stream.read(6) == b"\x93NUMPY"
    major, minor = stream.read(2)
    assert (major, minor) in ((1, 0), (2, 0), (3, 0))
    size_bytes = 2 if major == 1 else 4
    size = int.from_bytes(stream.read(size_bytes), "little")
    header = ast.literal_eval(stream.read(size).decode("utf-8" if major == 3 else "latin1"))
    payload = stream.read()
    return header, payload


def npy_payload(raw):
    header, payload = npy_parts(raw)
    assert header == {"descr": "<f4", "fortran_order": False, "shape": (2, 48)}
    assert len(payload) == 384
    floats = struct.unpack("<96f", payload)
    assert all(math.isfinite(value) for value in floats)
    assert all(floats[i] == -floats[i+48] for i in range(48))
    return payload


def review(root):
    root = Path(root).resolve()
    here = root / RELATIVE
    manifest = json.loads((here / "SOURCE_MANIFEST.json").read_text())
    old_check = json.loads((here / "SOURCE_ONLY_CHECK.json").read_text())
    sources, trees = {}, {}
    for name, expected_blob in GIT_BLOBS.items():
        raw = (here / name).read_bytes()
        assert blob_sha(raw) == expected_blob, ("frozen Git blob changed", name)
        digest = sha256(raw)
        sources[name] = dict(bytes=len(raw), git_blob=expected_blob, sha256=digest)
        if name in manifest["own_sources"]:
            assert digest == old_check["source_sha256"][str(RELATIVE / name)]
        if name.endswith(".py"):
            trees[name] = ast.parse(raw.decode(), filename=str(RELATIVE / name))
            compile(trees[name], str(RELATIVE / name), "exec")  # No exec/eval/import.
    dependencies = []
    for item in manifest["dependencies"]:
        raw = (root / item["path"]).read_bytes()
        assert sha256(raw) == item["sha256"]
        assert blob_sha(raw) == item["git_blob"]
        if "bytes" in item:
            assert len(raw) == item["bytes"]
        dependencies.append(dict(path=item["path"], sha256=sha256(raw), git_blob=blob_sha(raw), bytes=len(raw)))
    assert len(dependencies) == 20
    backend_metadata = {}
    for name in ("fast", "slow"):
        path = root / ("tools/hcsn/evidence_cell_20261230/results/evidence_" + name + ".npz")
        with zipfile.ZipFile(path) as archive:
            header, data = npy_parts(archive.read("metadata.npy"))
            assert header["descr"] == "|u1" and header["shape"] == (len(data),)
            meta = json.loads(data)
            assert meta["backend"] == "numpy" and meta["exact_receipt"] is False
            backend_metadata[name] = {key: meta[key] for key in ("backend", "exact_receipt", "contract")}
    fields_raw = (root / manifest["field_source_path"]).read_bytes()
    assert len(fields_raw) == 2606
    assert sha256(fields_raw) == manifest["field_archive_sha256"] == "b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade"
    arrays = {}
    with zipfile.ZipFile(io.BytesIO(fields_raw)) as archive:
        assert set(archive.namelist()) == {name + ".npy" for name in ARRAY_HASHES}
        for name, expected in ARRAY_HASHES.items():
            payload = npy_payload(archive.read(name + ".npy"))
            assert sha256(payload) == expected
            arrays[name] = dict(shape=[2, 48], dtype="<f4", bytes=len(payload), sha256=expected)
    constants = literal_assignments(trees["contract.py"])
    scenarios = constants["SCENARIOS"]
    original_tasks = (root / "tools/hcsn/task_edit_20261230_r2/tasks.py").read_text()
    assert scenarios == old_scenario_literals(ast.parse(original_tasks))
    assert constants["SEED_BASE"] == 67010000 and constants["PAIRS"] == 128 and constants["BOOTSTRAPS"] == 2000
    assert constants["BOOTSTRAP_BASE"] == 68000000
    seeds = [[constants["SEED_BASE"] + 100000*g + j for j in range(constants["PAIRS"])] for g in range(6)]
    seed_hash = sha256(json.dumps(seeds, separators=(",", ":")).encode())
    assert seed_hash == manifest["seed_schedule"]["ordered_nested_seed_list_sha256"]
    assert len({seed for group in seeds for seed in group}) == 768
    assert all(seed > 14010127 for group in seeds for seed in group)
    pairs, episodes = 6*128, 6*128*2
    events = 128*2*sum(spec[2] for spec in scenarios)
    assert events == 122880
    normal, erasures, cold = 2*(events+episodes), 2*episodes, 2*(scenarios[0][2]+1)
    derived = {
        "independent_pairs": pairs, "episodes": episodes,
        "primary_observations": events, "primary_hypothesis_updates": 12*events,
        "normal_core_steps": normal, "erasure_core_steps": erasures,
        "cold_replay_core_steps": cold, "total_core_steps": normal+erasures+cold,
        "total_float_bank_updates_including_cold": events+scenarios[0][2],
        "total_float_hypothesis_updates_including_cold": 12*(events+scenarios[0][2]),
        "checker_exact_reference_events": events, "checker_exact_hypothesis_updates": 12*events,
        "checker_deterministic_generator_replays": episodes,
    }
    assert all(manifest["planned_counts"][key] == value for key, value in derived.items())
    clock = (root / "tools/hcsn/clock_organ_20261230/model.py").read_text()
    copied = (root / "tools/hcsn/task_margin_edit_20261230_r3/posterior_bank.py").read_text()
    copied_equivalence = {}
    for name in ("UnknownBayesBank", "normalize", "weights"):
        def segment(text):
            node = next(n for n in ast.parse(text).body
                        if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and n.name == name)
            return ast.get_source_segment(text, node).encode()
        left, right = segment(clock), segment(copied)
        assert left == right, ("original and frozen R3 bank changed", name)
        copied_equivalence[name] = sha256(left)
    radius = math.sqrt(2*math.log(40)/128)
    simultaneous = math.sqrt(2*math.log(480)/128)
    return {
        "schema": "hepta.hcsn.r4-independent-science-static-review.v1",
        "status": "static-contract-checks-pass-with-documented-claim-boundaries",
        "frozen_source_commit": FROZEN_COMMIT, "unchanged_directory_rechecked_at_commit": RECHECKED_COMMIT,
        "reviewer": "science_source_review.py",
        "source_functions_executed": False, "registered_seed_data_generations": 0,
        "registered_seed_observations": 0, "core_calls": 0, "filter_updates": 0, "lp_calls": 0,
        "provider_job_dispatched": False, "provider_job_id": None,
        "scope": "AST/literal, Git blob/SHA256, stored NPZ bytes and symbolic count checks only",
        "source_hashes": sources, "dependency_hashes": dependencies,
        "field_archive_sha256": sha256(fields_raw), "field_arrays": arrays,
        "frozen_stem_metadata": backend_metadata,
        "original_scenarios_literal_equal": True, "r3_original_bank_source_segment_equal": copied_equivalence,
        "seed_ranges": [[group[0], group[-1]] for group in seeds], "seed_list_sha256": seed_hash,
        "derived_success_counts": derived,
        "statistics": {
            "sampling_unit": "independent generated seed, containing both mirrored episodes",
            "known_task_families": 6, "pairs_per_scenario": 128,
            "pointwise_95_hoeffding_radius": radius,
            "simultaneous_12_primary_95_hoeffding_radius": simultaneous,
            "minimum_static_repairs_minus_regressions_of_256": 13,
            "minimum_other_repairs_minus_regressions_of_256": -5,
            "descriptive_bootstrap_replicates": 2000,
            "population_noninferiority_established": False,
        },
        "open_conditions_at_frozen_commit": [
            "Bind cold input receipt, actual COLD_INPUTS.npy bytes and first independently reconstructed episode.",
            "Bind dispatched own-source bytes externally to actual frozen Git commit; pre/post equality alone is insufficient.",
            "On SIGTERM/timeout, treat last persisted ledger as partial and counts_finalized=false; do not claim complete failure cost.",
        ],
        "native_hia_qualified": False, "agentd_qualified": False,
        "new_seed_scientific_result_available": False, "automatic_adoption_supported": False,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = review(args.root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({key: result[key] for key in ("status", "registered_seed_observations",
        "core_calls", "provider_job_dispatched", "new_seed_scientific_result_available")}, ensure_ascii=False))


if __name__ == "__main__":
    main()

