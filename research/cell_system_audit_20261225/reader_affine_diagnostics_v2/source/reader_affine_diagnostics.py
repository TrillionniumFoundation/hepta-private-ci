"""Bounded cold diagnostic of retained T1 features; never runs science."""
import argparse
from fractions import Fraction as F
import hashlib
import importlib.util
import json
import math
import os
import pathlib
import resource
import stat
import struct
import sys
import time

Q = 1 << 24
COLD_SHA = "d59171a35d2644cd0f932fe797836cad185dacd0dee8efe55bcabf790bd69e74"
RESULT_SHA = "135bd52ef0054d13e1bf28fe0766ca440589da23d32ede10804c54e320562abe"
A2_SHA = "636b7b3f36ac77abe2d48b1f4a29308dc2fdca12fc874599d8e87b68301089f1"
SOURCE_NAMES = {
    "reader_affine_diagnostics.py", "diagnostic_io.py", "ridge_geometry.py",
    "references/exact_learning.py", "references/wire.py",
    "references/model_worker_sequence_v3.rs", "references/features.rs", "references/contract.rs",
    "DERIVATION_ZH.md", "METHOD_CONTRACT.json", "SOURCE_BINDINGS.json",
}
START_WALL, START_CPU = time.monotonic_ns(), time.process_time_ns()


def require(value, message):
    if not value:
        raise ValueError(message)


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def head_numbers(value):
    keys = ("query_q24", "key_q24", "value_q24", "local_q24")
    require(all(type(value[k]) is list and len(value[k]) == 12 for k in keys),
            "complete original head parameter lists")
    out = [v for k in keys for v in value[k]] + [value["bias_q24"]]
    require(all(type(v) is int for v in out), "actual Q24 integers")
    require(all(abs(v) == Q // 2 for v in out[:24]), "fixed Q/K half-unit parameters")
    require(all(-Q <= v <= Q for v in out[24:48])
            and Q // 4 <= out[48] <= 3 * Q // 4, "plastic parameter box")
    return out


def rust_weights(x, head, exact):
    """Only Q/K and W identity, not value/local/bias or final Reader predictions."""
    require(len(x) == 16 and all(len(row) == 12 for row in x), "fixed input geometry")
    require(all(type(v) is int and abs(v) <= Q // 48 for row in x for v in row)
            and all(sum(map(abs, row)) <= Q // 4 for row in x), "bounded actual input")
    projections = [[exact.rne(F(sum(a * b for a, b in zip(p, row, strict=True)), Q))
                    for row in x] for p in (head[:12], head[12:24])]
    query, key = projections
    require(all(abs(v) <= Q // 8 for row in projections for v in row),
            "Q/K dot clamp is inactive")
    weights = []
    for t in range(16):
        for s in range(t + 1):
            similarity = exact.rne(F(query[t] * key[s], Q))
            require(abs(similarity) <= Q // 64, "similarity clamp is inactive")
            distance = 1 + (160000 * (t - s)) // 100000
            weight = (Q + similarity) // distance
            require(1 <= distance <= 25 and weight > 0, "positive actual causal weight")
            weights.append(weight)
    return query, key, weights


def check_terminal(io):
    root = "/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs/1a2ac128058-d253-242f9/"
    items = {
        "request": ("request.json", 1372, "7f1133018230ec6773ad8082390db914eb5999137871dff9265067774823668e"),
        "exit": ("exit.json", 499, "df130b6af6fef489fdd45e3cb49a1f47fab91100bd4179a9b8464bfa2ddd2924"),
        "witness": ("exit.witness.json", 208, "404e3b07686d33e699f09119ad71031dfe4925522b0545c2ab24a8ce77049d33"),
    }
    pins = {k: {"path": root + row[0], "bytes": row[1], "sha256": row[2]}
            for k, row in items.items()}
    request, terminal, witness = (io.document(pins[k]) for k in items)
    require(request["job_id"] == terminal["job_id"] == witness["job_id"] == "1a2ac128058-d253-242f9"
            and request["launch_nonce"] == terminal["launch_nonce"] == witness["launch_nonce"]
            and witness["exit_sha256"] == pins["exit"]["sha256"]
            and terminal["terminal_publication_protocol"] == witness["terminal_publication_protocol"] == 1
            and terminal["exit_code"] == 0 and terminal["cancelled"] is terminal["timed_out"] is False
            and terminal["output_complete"] is terminal["output_durable"] is True,
            "same actually completed cold process and durable exit/witness")
    return pins


def sources(io, package, config):
    a2 = io.document(config["a2_source_manifest"])
    require(config["a2_source_manifest"]["sha256"] == A2_SHA and len(a2["files"]) == 178,
            "original actually qualified A2 source closure")
    originals = io.document(config["source_manifest"])
    require(len(originals["files"]) == 90, "actual integration source90")
    bindings = io.decode(io.read(package / "SOURCE_BINDINGS.json"))
    seen = set()
    for value in bindings["references"]:
        require(value["manifest"] in ("actual_A2_178", "actual_integration_90"), "known manifest")
        origin = a2 if value["manifest"] == "actual_A2_178" else originals
        rows = [r for r in origin["files"] if r["path"] == value["original_member"]]
        require(len(rows) == 1 and rows[0]["bytes"] == value["bytes"]
                and rows[0]["sha256"] == value["sha256"], "exact original source member identity")
        io.pinned({"path": str(package / value["local_member"]),
                   "bytes": value["bytes"], "sha256": value["sha256"]})
        seen.add(value["local_member"])
    require(seen == {v for v in SOURCE_NAMES if v.startswith("references/")},
            "all local reference sources bound")
    return {"a2_source_manifest": config["a2_source_manifest"],
            "original_integration_source_manifest": config["source_manifest"],
            "checked_reference_bindings": bindings["references"]}


def diagnose(io, geometry, cold, package, config):
    result = io.document(cold["original_result"])
    retained = io.document(result["candidate_result"])
    fitted = retained["actual_fit"]
    method = io.document(fitted["method"])
    inputs = io.document(method["inputs"])
    solver = io.document(method["original_result"])
    batch = io.document(fitted["feature_batch"])
    require(batch["learning_generation"] == 1 and batch["training_Reader_calls"] == 0
            and inputs["original_training_role"] == fitted["feature_batch"]
            and inputs["training_Reader_calls"] == 0
            and len(inputs["actual_native_sources"]) == len(inputs["exact_phi"])
            == len(inputs["targets"]) == 256, "same actually checked whole T1 generation1 population")
    parent_doc = io.document(cold["candidate"]["original_parent"])
    candidate_doc = io.document(cold["candidate"]["candidate"])
    parent_ints, candidate_ints = map(head_numbers, (parent_doc, candidate_doc))
    allowed = {"value_q24", "local_q24", "bias_q24"}
    require({k: v for k, v in parent_doc.items() if k not in allowed}
            == {k: v for k, v in candidate_doc.items() if k not in allowed}
            and parent_ints[:24] == candidate_ints[:24]
            and solver["theta_q24"] == cold["candidate"]["theta_q24"] == candidate_ints[24:]
            and solver["fixed_generation_parent_q24"] == parent_ints[24:],
            "exact parent/candidate fixed representation and retained returned theta")
    require(solver["solver_attempts"] == solver["solver_returns"] == 1
            and solver["raw_solver_result"]["status"] == 3
            and solver["raw_solver_result"]["active_mask"] == [0] * 25,
            "original interior one-solve result; no new optimization")
    origin_sources = sources(io, package, config)
    exact = module("retained_exact_learning", package / "references/exact_learning.py")
    wire = module("retained_wire", package / "references/wire.py")
    numeric = io.document(cold["numeric_bounds"])
    gap = geometry.fraction(numeric["exact_original_features"]["q24_gap_using_actual_displacement_upper_bound"])
    require(gap >= 0, "nonnegative original exact-feature optimization gap bound")
    phi, targets = [], inputs["targets"]
    for ordinal, native in enumerate(inputs["actual_native_sources"]):
        raw_input, raw_output = io.pinned(native["input"]), io.pinned(native["output"])
        frame = wire.words(raw_input)
        require(len(frame) == 265, "complete eligibility input frame")
        head = [wire.signed(v) for v in frame[24:73]]
        values = [wire.signed(v) for v in frame[73:]]
        require(head == parent_ints, "actual native consumed original parent head")
        x = [values[j * 12:(j + 1) * 12] for j in range(16)]
        decoded = wire.decode_eligibility(raw_input, raw_output)
        query, key, weights = rust_weights(x, head, exact)
        require(decoded["query_rows"] == query and decoded["key_rows"] == key
                and decoded["weights"] == weights, "native/Reader QK-W identity at T1 row " + str(ordinal))
        row = exact.exact_phi_from_retained_weights(x, weights)
        require([[v.numerator, v.denominator] for v in row] == inputs["exact_phi"][ordinal],
                "retained exact affine features match actual weights")
        require(all(abs(v) <= F(Q // 48, 2 * Q) for v in row[:24])
                and sum(map(abs, row[:24]), F()) <= F(1, 4) and row[-1] == 1,
                "affine domain used by Reader error bound")
        phi.append(row)
    require(all(type(v) is int and v in (0, 1) for v in targets), "binary original T1 targets")
    raw = solver["raw_solver_result"]["x"]
    require(len(raw) == 25 and all(type(v) is float and math.isfinite(v) for v in raw),
            "original finite unquantized solution")
    numeric_result = geometry.summarize(
        phi, targets, [F(v, Q) for v in parent_ints[24:]],
        [F(v, Q) for v in candidate_ints[24:]], list(map(F.from_float, raw)), gap)
    return {
        "schema": "hepta.learn.reader-affine-T1-diagnostic.v1",
        "status": "ALL_RETAINED_T1_WEIGHT_IDENTITIES_MATCH",
        "cold_result_sha256": COLD_SHA, "original_integration_result": cold["original_result"],
        "original_parent": cold["candidate"]["original_parent"],
        "original_candidate": cold["candidate"]["candidate"],
        "original_method": fitted["method"], "original_fit_inputs": method["inputs"],
        "actual_native_rows_checked": 256, "actual_causal_weights_compared": 256 * 136,
        "source_identity": origin_sources, "numerical_diagnostics": numeric_result,
        "native_full_custody_chain_reuses_completed_cold_V2": True,
        "all_input_HIA_ELF_equivalence_claimed": False,
        "integer_Reader_output_emulated": False,
        "new_science_calls": {"Reader": 0, "native": 0, "solver": 0, "V1_label_reads": 0, "E_reads": 0},
        "original_files_modified": False, "historical_originals_reconstructed": False,
        "old_failed_study_reclassified": False, "new_candidate_created": False,
        "adoption_authority": False, "formal_study_closed": False,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cold-result", required=True)
    parser.add_argument("--cold-result-sha256", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    require(sys.flags.isolated == 1 and sys.dont_write_bytecode and sys.flags.optimize == 0,
            "fresh isolated unoptimized no-bytecode process")
    package = pathlib.Path(__file__).resolve().parent
    manifest_path = pathlib.Path(args.manifest)
    require(manifest_path == package / "SOURCE_MANIFEST.json" and not manifest_path.is_symlink(),
            "literal package manifest")
    raw = manifest_path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == args.manifest_sha256, "frozen diagnostic manifest")
    manifest = json.loads(raw)
    require(manifest["schema"] == "hepta.learn.reader-affine-diagnostic-sources.v1"
            and {r["path"] for r in manifest["files"]} == SOURCE_NAMES
            and len(manifest["files"]) == len(SOURCE_NAMES), "complete unique source set")
    for value in manifest["files"]:
        path = package / value["path"]
        require(not path.is_symlink() and path.resolve().is_relative_to(package),
                "source member cannot escape package")
        data = path.read_bytes()
        require(len(data) == value["bytes"] and hashlib.sha256(data).hexdigest() == value["sha256"],
                "unchanged diagnostic source member")
    sys.path.insert(0, str(package))
    import diagnostic_io as io
    import ridge_geometry as geometry
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (120, 120))
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024 ** 3, 2 * 1024 ** 3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024 ** 2, 8 * 1024 ** 2))
    require(args.cold_result_sha256 == COLD_SHA, "only the actually completed cold V2 receipt")
    cold_pin = {"path": args.cold_result, "bytes": 4686, "sha256": COLD_SHA}
    cold = io.document(cold_pin)
    require(cold["status"] == "ALL_BOUNDED_ORIGINALS_VERIFIED"
            and cold["original_result"]["sha256"] == RESULT_SHA
            and cold["new_science_calls"] == {"Reader": 0, "native": 0, "solver": 0, "E_reads": 0},
            "actual cold result and original scientific identity")
    start = io.document(cold["original_start"])
    config = io.document(start["execution_inputs"])
    output = io.checked_path(args.output)
    protected = [package, pathlib.Path(cold_pin["path"]).parent,
                 pathlib.Path(cold["checker_manifest"]["path"]).parent,
                 pathlib.Path(cold["original_result"]["path"]).parent,
                 pathlib.Path(config["source_root"]), pathlib.Path(start["execution_inputs"]["path"]).parent,
                 pathlib.Path(config["curator_result"]["path"]).parent,
                 pathlib.Path(config["a2_source_manifest"]["path"]).parent,
                 pathlib.Path("/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs")]
    require(not output.exists() and output.parent.is_dir()
            and all(not output.is_relative_to(p) and not p.is_relative_to(output) for p in protected),
            "new independent diagnostic output directory")
    io.install_boundary(output)
    cold_terminal = check_terminal(io)
    for pin in cold["outer_terminal"].values():
        if type(pin) is dict:
            io.pinned(pin)
    report = diagnose(io, geometry, cold, package, config)
    report["cold_result"] = cold_pin
    report["cold_durable_terminal"] = cold_terminal
    report["source_manifest"] = {"path": str(manifest_path), "bytes": len(raw),
                                 "sha256": args.manifest_sha256}
    report["original_read_inventory"] = sorted(io.READS.values(), key=lambda row: row["path"])
    report["engineering_cost_separate_from_original_science"] = {
        "wall_ns_before_result_write": time.monotonic_ns() - START_WALL,
        "process_cpu_ns_before_result_write": time.process_time_ns() - START_CPU,
        "new_solver_Reader_native_calls": 0,
        "cost_window": "after stdlib imports through before result serialization/write/fsync; excludes startup and finalization",
        "requires_separate_outer_terminal_and_cost": True,
        "limits": {"cpu_seconds": 120, "address_space_bytes": 2 * 1024 ** 3,
                   "result_bytes": 8 * 1024 ** 2}}
    output.mkdir(mode=0o700)
    pin = io.write_new(output / "READER_AFFINE_T1_DIAGNOSTIC.json", report)
    print(json.dumps({"status": report["status"], "result": pin}, sort_keys=True))


if __name__ == "__main__":
    main()



