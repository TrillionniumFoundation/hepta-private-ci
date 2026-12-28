"""Frozen cold check of the 2026-12-25 real bounded BVLS result; no rerun."""
import argparse
import hashlib
import json
import pathlib
import resource
import sys
import time


def main():
    parser = argparse.ArgumentParser()
    for option in ("result", "result-sha256", "checker-manifest", "checker-manifest-sha256", "output"):
        parser.add_argument("--" + option, required=True)
    args = parser.parse_args()
    package = pathlib.Path(__file__).absolute().parent
    manifest_path = pathlib.Path(args.checker_manifest)
    raw = manifest_path.read_bytes()
    if len(raw) > 65536 or hashlib.sha256(raw).hexdigest() != args.checker_manifest_sha256:
        raise ValueError("exact externally frozen checker manifest")
    manifest = json.loads(raw)
    names = {"bounded_bvls_cold_check.py", "cold_support.py", "cold_evidence.py",
             "bvls_optimality_bounds.py", "native_retained_readonly.py"}
    if {r["path"] for r in manifest["files"]} != names or len(manifest["files"]) != len(names):
        raise ValueError("complete five-member checker source")
    for row in manifest["files"]:
        path = package / row["path"]
        if path.is_symlink() or any(p.is_symlink() for p in path.parents):
            raise ValueError("no checker source symlinks")
        data = path.read_bytes()
        if len(data) != row["bytes"] or hashlib.sha256(data).hexdigest() != row["sha256"]:
            raise ValueError("checker source bytes changed")
    sys.path.insert(0, str(package))
    import cold_support as io
    io.require(sys.flags.isolated == 1 and sys.dont_write_bytecode and sys.flags.optimize == 0,
               "fresh isolated unoptimized no-bytecode verifier")
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (120, 120))
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024 ** 3, 2 * 1024 ** 3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024 ** 2, 8 * 1024 ** 2))
    original_pin = io.pin(args.result, 4 * 1024 * 1024)
    io.require(original_pin["sha256"] == args.result_sha256
               == "135bd52ef0054d13e1bf28fe0766ca440589da23d32ede10804c54e320562abe"
               and original_pin["bytes"] == 11080, "exact actual scientific result under review")
    result = io.document(original_pin)
    root = pathlib.Path(args.result).parent
    start_pin = io.pin(root / "INTEGRATION_START.json", 65536)
    start = io.document(start_pin)
    io.require(start["execution_inputs"]["sha256"]
               == "325bb15f95dcd418330e954f3c6b3a9780213679f38cce8eafe35644fe8f6be0",
               "same original bounded execution inputs")
    config = io.document(start["execution_inputs"])
    source = io.checked_path(config["source_root"])
    output = io.checked_path(args.output)
    protected = [root, source, pathlib.Path(config["curator_result"]["path"]).parent,
                 pathlib.Path(start["execution_inputs"]["path"]).parent, package]
    io.require(not output.exists() and output.parent.is_dir()
               and all(not output.is_relative_to(p) and not p.is_relative_to(output) for p in protected),
               "fresh independent cold report directory")
    io.install_boundary(output)
    source_manifest = io.document(config["source_manifest"])
    io.require(len(io.source_members(source, source_manifest)) == 90, "complete actual source90 closure")
    sys.path.insert(1, str(source / "source"))
    import bindings
    bindings.read = io.read
    from bounded_bvls_gate import admit, SCOPE
    from reference_loader import load_references
    io.require(admit(start["execution_inputs"], start["execution_go"], source) == config,
               "original input/GO/source/qualification closure without live admission")
    io.require(config["output_directory"] == str(root)
               and start["original_start"] == result["original_start"]
               and start["scope"] == result["scope"] == SCOPE
               and result["schema"] == "hepta.learn.bvls-integration-result.v1"
               and result["status"] == "CANDIDATE_ARTIFACT_CREATED_AWAITING_OUTER_DURABLE_EXIT"
               and result["selection_has_run"] is result["adoption_authority"] is False
               and result["E_reads"] == 0 and result["full_formal_study_complete"] is False
               and result["historical_failure_reclassified"] is False
               and result["deadline_ns"] == start["original_start"]["monotonic_ns"] + 1_200_000_000_000,
               "unaltered narrow experiment terminal and fixed original envelope")
    io.pinned(config["python"])
    io.pinned(config["baseline_dependencies"], 1048576)
    modules = load_references(source / "references")
    import cold_evidence as evidence
    import bvls_optimality_bounds as numerical
    outer = evidence.outer_terminal(start, result)
    state = evidence.prepare(config, start, result, modules)
    state["config"] = config
    cost = evidence.costs(state, modules)
    phi, targets, calls = evidence.native_sources(state, config, modules)
    candidate = evidence.candidate_chain(state, modules)
    from native_inputs import parameters
    bounds = numerical.verify(phi, targets, state["solver"], parameters(state["parent"].head)[24:], modules)
    io.require(state["curator"]._released is None
               and not any(k == "numpy" or k == "scipy" or k.startswith(("numpy.", "scipy.", "autograd"))
                           for k in sys.modules), "no E release or numerical-library activation")
    inputs_inventory = sorted(io.INVENTORY.values(), key=lambda r: r["path"])
    for item in inputs_inventory:
        io.pinned(item)
    output.mkdir(mode=0o700)
    native_pin = io.write_json(output / "NATIVE_ORIGINALS_CHECKED.json", {
        "schema": "hepta.learn.bvls-cold-native-originals.v1", "calls": calls,
        "original_native_calls_checked": 256, "required_files_per_call": 12, "new_native_calls": 0})
    bounds_pin = io.write_json(output / "NUMERICAL_BOUNDS.json", bounds)
    inventory_pin = io.write_json(output / "ORIGINAL_READ_INVENTORY.json", inputs_inventory)
    final = io.write_json(output / "COLD_CHECK_RESULT.json", {
        "schema": "hepta.learn.bvls-cold-result.v1", "status": "ALL_BOUNDED_ORIGINALS_VERIFIED",
        "original_result": original_pin, "original_start": start_pin, "outer_terminal": outer,
        "checker_manifest": io.pin(manifest_path), "original_source_manifest": config["source_manifest"],
        "candidate": candidate, "native_originals": native_pin, "numeric_bounds": bounds_pin,
        "original_read_inventory": inventory_pin, "original_unit_report": cost,
        "new_science_calls": {"Reader": 0, "native": 0, "solver": 0, "E_reads": 0},
        "check_wall_ns_before_result_write": time.monotonic_ns() - io.START_NS,
        "check_process_cpu_ns_before_result_write": time.process_time_ns(),
        "engineering_check_cost_is_separate_from_original_science_cost": True,
        "original_results_modified": False, "historical_missing_originals_reconstructed": False,
        "validation_utility_established": False, "selection_has_run": False,
        "adoption_authority": False, "full_formal_study_complete": False})
    print(json.dumps(final, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
