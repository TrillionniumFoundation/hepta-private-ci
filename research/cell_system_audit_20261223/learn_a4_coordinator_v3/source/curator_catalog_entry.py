"""Separate curator hash/ID export; never invoked by the scientific learner."""
import argparse
import pathlib
import sys
import time
import traceback


def main():
    if sys.flags.optimize or not sys.flags.isolated or not sys.dont_write_bytecode:
        raise RuntimeError("original isolated -I -B unoptimized curator")
    parser = argparse.ArgumentParser()
    for name in ("inputs", "inputs-sha256", "go", "go-sha256", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    source_root = pathlib.Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(source_root / "source"))
    from bindings import require, pin, pinned, decode, checked_path, put_json
    from science_gate import admit_sources
    cp, gp = pin(args.inputs, 65536), pin(args.go, 65536)
    require(cp["sha256"] == args.inputs_sha256 and gp["sha256"] == args.go_sha256,
            "exact separate curator input and GO")
    config, go = decode(pinned(cp, 65536)), decode(pinned(gp, 65536))
    require(config["schema"] == "hepta.learn.har.a4-curator-catalog-inputs.v3"
            and go["schema"] == "hepta.learn.har.a4-curator-catalog.go.v1"
            and go["status"] == "GO" and go["role"] == "independent_curator"
            and go["input_sha256"] == cp["sha256"]
            and go["source_manifest_sha256"] == config["source_manifest"]["sha256"]
            and go["model_calls"] == go["training_updates"] == 0
            and go["maximum_active_ns"] == 60_000_000_000,
            "curator-only explicit fixed source and original data")
    before_source = admit_sources(source_root, config["source_manifest"])
    output = checked_path(args.output)
    require(not output.exists() and output.parent.is_dir(), "new curator evidence directory")
    require(pathlib.Path(go["output"]) == output / "CURATOR_CATALOG.json",
            "exact separately authorized catalog path")
    output.mkdir()
    import runtime_owner
    import runtime_measure
    runtime_owner.configure(config["runtime_owner_contract"])
    before = runtime_measure.snapshot(output, exclusive=True)
    deadline = before["clock"]["monotonic_ns"] + 60_000_000_000
    put_json(output / "BEGIN.json", {
        "schema": "hepta.learn.har.a4-curator-catalog-begin.v3",
        "inputs": cp, "go": gp, "original_before": before,
        "original_deadline_ns": deadline, "model_calls": 0,
        "role": "independent_curator_not_learner",
    }, 65536)
    result = None
    try:
        from reference_loader import load_references
        from curator_catalog import create
        references = load_references(source_root / "references")
        result = create(output / "CURATOR_CATALOG.json",
                        curator_result_pin=config["curator_result"],
                        original_curator_go_pin=gp, references=references)
        require(admit_sources(source_root, config["source_manifest"]) == before_source,
                "complete curator source closure unchanged")
        after = runtime_measure.snapshot(output, exclusive=True)
        cost = runtime_measure.difference(before, after)
        require(time.monotonic_ns() < deadline, "original curator deadline")
        put_json(output / "RESULT.json", {
            "schema": "hepta.learn.har.a4-curator-catalog-result.v3", "status": "COMPLETE",
            "catalog": result, "input": cp, "go": gp, "before": before, "after": after,
            "measured_prepare_data_cost": cost, "model_calls": 0, "training_updates": 0,
            "learner_E_release": False, "independent_curator_label_reads": ["V1", "V2", "E"],
            "scope": "all catalog label validation and retention before after; final receipt write is outer measurement instrumentation",
        }, 65536)
        require(time.monotonic_ns() < deadline, "deadline includes curator result retention")
    except BaseException:
        put_json(output / "FAILURE.json", {
            "schema": "hepta.learn.har.a4-curator-catalog-failure.v3", "status": "UNKNOWN",
            "original_before": before, "catalog_if_written": result,
            "error": traceback.format_exc(), "automatic_retry": 0,
        }, 65536)
        raise
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
