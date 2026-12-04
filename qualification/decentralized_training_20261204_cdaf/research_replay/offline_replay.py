"""Relocated post-exposure replay; sealed scripts and results stay unchanged."""
import argparse
import ast
from datetime import datetime, timezone
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import resource
import struct
import subprocess
import sys
import time
import zipfile

PACKAGE_SHA = "79d0a5ae0e1a88274212ef6db13d732de490122b31c476b3808e14a48a374886"
INPUTS_SHA = "d4fff5a020fd4bff1784f5a7b5cf11ab32be17dc786422cda827fccbcea18a45"
OLD_SOURCE = "/workspace/scratch/119312d02645/neuron_audit/"
BASELINE_OUTPUT_SHA = "cd6ae86eb645f766f369b1eb0ea675a6e3c1f9cf17de91e94b55662ff7096abb"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def read_json(path):
    return json.loads(path.read_text())


def put(root, name, raw):
    relative = Path(name)
    assert not relative.is_absolute() and ".." not in relative.parts
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)


def unpack_evidence(path, root):
    raw = path.read_bytes()
    assert sha(raw) == PACKAGE_SHA, "Evidence archive differs"
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        manifest = json.loads(z.read("PACKAGE_MANIFEST.json"))
        expected = {v["stored_path"] for v in manifest["files"].values()}
        assert len(manifest["files"]) == 32
        assert len(z.namelist()) == len(set(z.namelist())) == 34
        assert set(z.namelist()) == expected | {"README.md", "PACKAGE_MANIFEST.json"}
        for name, item in manifest["files"].items():
            data = z.read(item["stored_path"])
            assert len(data) == item["stored_bytes"] and sha(data) == item["stored_sha256"]
            assert item["encoding"] in ("identity", "gzip")
            decoded = gzip.decompress(data) if item["encoding"] == "gzip" else data
            assert len(decoded) == item["original_bytes"] and sha(decoded) == item["original_sha256"]
            put(root, name, decoded)
        for name in ("README.md", "PACKAGE_MANIFEST.json"):
            put(root, name, z.read(name))
    return {"archive_sha256": sha(raw), "zip_members": 34, "verified_evidence_entries": 32}


def unpack_inputs(path, root):
    raw = path.read_bytes()
    assert sha(raw) == INPUTS_SHA, "Replay input archive differs"
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        manifest = json.loads(z.read("REPLAY_INPUTS_MANIFEST.json"))
        expected = set(manifest["files"]) | {"REPLAY_INPUTS_MANIFEST.json", "ATTRIBUTION.md"}
        assert len(z.namelist()) == len(set(z.namelist())) == len(expected)
        assert set(z.namelist()) == expected
        for name in sorted(expected):
            data = z.read(name)
            if name in manifest["files"]:
                item = manifest["files"][name]
                assert len(data) == item["bytes"] and sha(data) == item["sha256"]
            put(root, name, data)
    return manifest


def verify_nested(evidence, inputs):
    checks = 0
    for directory in ("pen_source_group_probe", "uji_fixed_transfer"):
        for name, item in read_json(evidence / directory / "MANIFEST.json")["files"].items():
            path = inputs / name[7:] if name.startswith("source/") else evidence / directory / name
            raw = path.read_bytes()
            assert len(raw) == item["bytes"] and sha(raw) == item["sha256"], name
            checks += 1
    for name, item in read_json(evidence / "pen_training_provenance/RECEIPT.json")["files"].items():
        raw = (evidence / "pen_training_provenance" / name).read_bytes()
        assert len(raw) == item["bytes"] and sha(raw) == item["sha256"], name
        checks += 1
    lock = read_json(evidence / "uji_fixed_transfer/LOCK.json")
    relocations = {}
    for name, expected in lock["files"].items():
        if name.startswith(OLD_SOURCE):
            path = inputs / name[len(OLD_SOURCE):]
            relocations[name] = str(path)
        else:
            path = evidence / "uji_fixed_transfer" / name
        assert sha(path.read_bytes()) == expected, name
        checks += 1
    plan = read_json(evidence / "pen_source_group_probe/plan_lock.json")
    assert sha((evidence / "pen_source_group_probe/PLAN.md").read_bytes()) == plan["plan_sha256"]
    assert sha((evidence / "pen_source_group_probe/probe.py").read_bytes()) == plan["script_sha256"]
    identity = read_json(evidence / "uji_fixed_transfer/PREPROCESS_IDENTITY.json")
    assert sha((evidence / "pen_source_group_probe/probe.py").read_bytes()) == identity["source_file_sha256"]
    assert sha((evidence / "pen_source_group_probe/results.json").read_bytes()) == identity["source_mapping_result_sha256"]
    return {"nested_hash_checks": checks + 4, "absolute_pin_relocations": relocations,
            "source_path_relocated_to": str(inputs)}


def load_functions(path, names, namespace, records):
    # Compile unchanged function ASTs only. Do not execute sealed module-level
    # timers, fixed paths, network acquisition, resource limits or main().
    text = path.read_text()
    tree = ast.parse(text, filename=str(path))
    selected = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    assert {node.name for node in selected} == set(names)
    records[str(path)] = {node.name: sha(ast.get_source_segment(text, node).encode()) for node in selected}
    exec(compile(ast.Module(body=selected, type_ignores=[]), str(path), "exec"), namespace)
    return namespace


def constant(path, name):
    tree = ast.parse(path.read_text())
    nodes = [n for n in tree.body if isinstance(n, ast.Assign)
             and any(isinstance(t, ast.Name) and t.id == name for t in n.targets)]
    assert len(nodes) == 1
    return ast.literal_eval(nodes[0].value)


def replay_pen(evidence, inputs, output, lib, blobs, fn, np):
    results, mappings, cohorts, arrays = {}, {}, {}, {}
    with zipfile.ZipFile(inputs / "pendigits.zip") as archive:
        for split, suffix in (("train", "tra"), ("historical_test", "tes")):
            rows, groups, mapping, mapping_evidence = fn["map_split"](archive, suffix)
            mappings[split], cohorts[split] = mapping, set(map(int, groups))
            arrays[split + "_labels"], arrays[split + "_groups"] = rows[:, 16], groups
            metrics, correct, baseline_features = {}, {}, None
            for name, blob in blobs.items():
                features, logits, spikes = fn["forward"](lib, rows, blob)
                if baseline_features is None:
                    baseline_features = features
                assert np.array_equal(features.view(np.uint32), baseline_features.view(np.uint32))
                arrays[split + "_" + name + "_logits"] = logits
                if split == "historical_test" and name == "original":
                    packet = b"PENLOG01" + struct.pack("<I", len(rows))
                    packet += b"".join(struct.pack("<BH10f", int(np.argmax(s)), int(z), *s)
                                       for s, z in zip(logits, spikes))
                    assert sha(packet) == BASELINE_OUTPUT_SHA
                    mapping_evidence["original_scalar_output_sha256"] = sha(packet)
                metrics[name], correct[name] = fn["summarize"](logits, rows[:, 16], groups)
            comparisons = {f"{name}_vs_{ref}": fn["compare"](correct[ref], correct[name], groups)
                           for ref in ("original", "ce") for name in blobs if name != ref}
            results[split] = {"mapping_evidence": mapping_evidence, "metrics": metrics, "comparisons": comparisons}
    results["scope"] = {"fresh_test": False, "fitting_performed": False,
                        "source_group_to_writer": "inference, not documented field semantics",
                        "identity_scope": "(archive split, raw COMMENT group token)",
                        "raw_tokens_reused_across_splits": sorted(cohorts["train"] & cohorts["historical_test"]),
                        "writer_cohorts_distinct_according_to_archive_names": True,
                        "replication_is_fixed_prediction_reweighting": True}
    save(output / "pen_results.json", results)
    save(output / "pen_source_mapping.json", mappings)
    np.savez_compressed(output / "pen_replay_outputs.npz", **arrays)
    assert results == read_json(evidence / "pen_source_group_probe/results.json"), "PEN statistics differ"
    assert mappings == read_json(evidence / "pen_source_group_probe/source_mapping.json"), "PEN mapping differs"
    return {"all_retained_statistics_exact": True, "all_row_mapping_exact": True,
            "original_full_test_output_sha256": BASELINE_OUTPUT_SHA,
            "edited_historical_per_row_reference_available": False,
            "new_replay_logit_arrays_retained": True, "complete_forwards": 8}


def replay_uji(evidence, inputs, output, lib, blobs, fn, np):
    paths, labels, writers, identities = [], [], [], []
    acquired = read_json(evidence / "uji_fixed_transfer/acquisition.json")
    assert sha((inputs / "uji.zip").read_bytes()) == acquired["zip_sha256"]
    with zipfile.ZipFile(inputs / "uji.zip") as archive:
        for writer in range(1, 12):
            basename = f"UJIpenchars-w{writer:02}"
            member = acquired["members"][basename]
            raw = archive.read(member["zip_member"])
            assert sha(raw) == member["sha256"]
            for character, points, ordinal in fn["parse_writer"](raw, writer):
                paths.append(points)
                labels.append(int(character))
                writers.append(writer)
                identities.append({"dataset_id": 160, "writer_file": basename, "segment_ordinal": ordinal,
                                   "character": character, "points": len(points)})
    assert identities == read_json(evidence / "uji_fixed_transfer/sample_identity.json")
    labels, writers = np.asarray(labels, dtype=np.uint8), np.asarray(writers, dtype=np.int64)
    results, arrays = {}, {"labels": labels, "writers": writers}
    for orientation in ("as_stored", "y_reflected"):
        oriented = [p.copy() for p in paths]
        if orientation == "y_reflected":
            for points in oriented:
                points[:, 1] *= -1
        transformed = fn["transform_paths"](oriented)
        assert transformed.shape == (220, 16) and np.all(np.isfinite(transformed))
        assert np.all((transformed >= 0) & (transformed <= 100))
        rows = np.column_stack([transformed, labels]).astype(np.uint8)
        arrays[orientation + "_inputs"] = rows[:, :16]
        metrics, correct, baseline_features = {}, {}, None
        for name, blob in blobs.items():
            features, logits, spikes = fn["forward"](lib, rows, blob)
            if baseline_features is None:
                baseline_features = features
            assert np.array_equal(features.view(np.uint32), baseline_features.view(np.uint32))
            metrics[name], correct[name] = fn["summarize"](logits, labels, writers)
            arrays[orientation + "_" + name + "_logits"] = logits
        comparisons = {f"{name}_vs_{ref}": fn["compare"](correct[ref], correct[name], writers)
                       for ref in ("original", "ce") for name in blobs if name != ref}
        for comparison in comparisons.values():
            comparison.pop("worst_group_replication_sensitivity")
            comparison.pop("uniform_tenfold_replication_pooled_delta")
        results[orientation] = {"metrics": metrics, "comparisons": comparisons,
                                "transformed_inputs_sha256": sha(rows[:, :16].copy().tobytes()),
                                "input_bytes": int(rows[:, :16].size)}
    results["scope"] = {"dataset_id": 160, "rows": 220, "writers": 11, "all_evaluation": True,
                        "orientation_certified": False, "primary_alignment_arm": None,
                        "candidate_or_orientation_selection": False, "fitting_performed": False,
                        "public_external_fixed_candidate_transfer": True}
    save(output / "uji_results.json", results)
    np.savez_compressed(output / "uji_replay_outputs.npz", **arrays)
    assert results == read_json(evidence / "uji_fixed_transfer/results.json"), "UJI statistics differ"
    comparisons = {}
    with np.load(evidence / "uji_fixed_transfer/outputs.npz", allow_pickle=False) as previous:
        assert set(previous.files) == set(arrays)
        for name, array in arrays.items():
            old = previous[name]
            assert old.dtype == array.dtype and old.shape == array.shape
            assert old.tobytes() == array.tobytes(), name
            comparisons[name] = {"shape": list(array.shape), "dtype": str(array.dtype),
                                 "sha256": sha(array.tobytes()), "exact_bits_equal": True}
    return {"all_retained_statistics_exact": True, "sample_identities_exact": True,
            "all_retained_arrays_exact": comparisons, "complete_forwards": 8}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-package", type=Path, required=True)
    parser.add_argument("--inputs-package", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--rebuild-scalar", action="store_true",
                        help="Compile pinned C locally; record a new binary identity and require exact output parity")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    started_cpu, started_wall = time.process_time(), time.perf_counter()
    child_start = resource.getrusage(resource.RUSAGE_CHILDREN)
    resource.setrlimit(resource.RLIMIT_CPU, (19, 20))
    for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[key] = "1"
    sys.dont_write_bytecode = True
    def deny_network(event, arguments):
        if event in ("socket.connect", "socket.getaddrinfo"):
            raise RuntimeError("Offline replay prohibits network access")
    sys.addaudithook(deny_network)
    receipt = {"started_utc": datetime.now(timezone.utc).isoformat(),
               "scope": "post-exposure reproducibility; not a fresh test or a training experiment",
               "adapter_sha256": sha(Path(__file__).read_bytes()), "training_steps": 0,
               "teacher_calls": 0, "network_access_permitted": False, "cpu_limit_seconds": 20}
    try:
        import ctypes
        import numpy as np
        import scipy
        from scipy.spatial import cKDTree
        evidence, inputs = output / "evidence", output / "inputs"
        receipt["evidence"] = unpack_evidence(args.evidence_package, evidence)
        receipt["input_manifest"] = unpack_inputs(args.inputs_package, inputs)
        receipt["binding_checks"] = verify_nested(evidence, inputs)
        original_library = inputs / "pen_scalar.so"
        library = original_library
        if args.rebuild_scalar:
            library = output / "rebuilt_pen_scalar.so"
            command = ["gcc", "-shared", "-fPIC", "-O2", "-ffp-contract=off",
                       str(inputs / "pen_scalar.c"), "-o", str(library), "-lm"]
            built = subprocess.run(command, capture_output=True, text=True, timeout=10, check=True)
            receipt["build"] = {"command": command, "stdout": built.stdout, "stderr": built.stderr}
        receipt["library"] = {"mode": "locally_rebuilt" if args.rebuild_scalar else "retained_original",
                              "sha256": sha(library.read_bytes()),
                              "original_sha256": sha(original_library.read_bytes()),
                              "same_bytes_as_original": library.read_bytes() == original_library.read_bytes()}
        lib = ctypes.CDLL(str(library))
        lib.pen_forward.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int,
                                   ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
        lib.pen_forward.restype = None
        pen_path, uji_path = evidence / "pen_source_group_probe/probe.py", evidence / "uji_fixed_transfer/run.py"
        fixed = constant(pen_path, "FIXED")
        assert fixed == constant(uji_path, "FIXED")
        blobs = {name: (inputs / relative).read_bytes() for name, (relative, _) in fixed.items()}
        for name, blob in blobs.items():
            assert len(blob) == 10664 and sha(blob) == fixed[name][1]
            assert blob[:8704] == blobs["original"][:8704]
        namespace = {"np": np, "io": io, "subprocess": subprocess, "hashlib": hashlib,
                     "cKDTree": cKDTree, "re": re}
        records = {}
        pen = load_functions(pen_path, ["digest", "map_split", "forward", "summarize", "compare"], namespace.copy(), records)
        uji = load_functions(uji_path, ["parse_writer"], namespace.copy(), records)
        load_functions(evidence / "uji_fixed_transfer/preprocess.py", ["transform_paths"], uji, records)
        load_functions(evidence / "uji_fixed_transfer/fixed_helpers.py", ["forward", "summarize", "compare"], uji, records)
        receipt["unchanged_function_sources"] = records
        receipt["pen"] = replay_pen(evidence, inputs, output, lib, blobs, pen, np)
        receipt["uji"] = replay_uji(evidence, inputs, output, lib, blobs, uji, np)
        receipt["runtime"] = {"python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__}
        assert sha(args.evidence_package.read_bytes()) == PACKAGE_SHA
        assert sha(args.inputs_package.read_bytes()) == INPUTS_SHA
        receipt["success"] = True
    except Exception as error:
        receipt["success"] = False
        receipt["error"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        children = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt["cost"] = {"process_cpu_seconds": time.process_time() - started_cpu,
                           "child_cpu_seconds": children.ru_utime + children.ru_stime - child_start.ru_utime - child_start.ru_stime,
                           "wall_seconds": time.perf_counter() - started_wall,
                           "scope": "imports, extraction, all binding checks, optional compilation, 16 complete forwards, full comparisons and output arrays; excludes interpreter startup and final receipt write"}
        receipt["generated_files"] = {p.name: {"sha256": sha(p.read_bytes()), "bytes": p.stat().st_size}
                                      for p in sorted(output.iterdir()) if p.is_file()}
        save(output / "REPLAY_RECEIPT.json", receipt)
    assert receipt["cost"]["process_cpu_seconds"] + receipt["cost"]["child_cpu_seconds"] < 20
    print(json.dumps({"success": True, "output": str(output), "receipt_sha256": sha((output / "REPLAY_RECEIPT.json").read_bytes()), "cost": receipt["cost"]}))


if __name__ == "__main__":
    main()
