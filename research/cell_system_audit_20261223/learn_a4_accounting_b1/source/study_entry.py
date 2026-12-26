"""One B1 controller; the first probe precedes all scientific input admission."""
import sys


def main():
    source_path = __file__.rsplit("/", 1)[0]
    sys.path.insert(0, source_path)
    from prospective_start import capture
    origin = capture()
    # Only standard-library measurement bootstrap has run before this origin.
    # Argument parsing, source checks, runtime binding and all actual setup follow.
    import argparse
    import pathlib
    import traceback
    if not (sys.flags.optimize == 0 and sys.dont_write_bytecode and sys.flags.isolated == 1):
        raise RuntimeError("original isolated, unoptimized, no-bytecode controller")
    parser = argparse.ArgumentParser()
    for name in ("inputs", "inputs-sha256", "go", "go-sha256"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    source = pathlib.Path(source_path).resolve()
    root = source.parent
    from bindings import require, pin, checked_path, put_json
    from science_gate import admit_study_header, admit_study
    cp, gp = pin(args.inputs, 1048576), pin(args.go, 65536)
    require(cp["sha256"] == args.inputs_sha256 and gp["sha256"] == args.go_sha256,
            "original explicit B1 input and GO bytes")
    config = admit_study_header(cp, gp, root)
    require(pathlib.Path(config["source_root"]) == root, "same complete frozen source tree")
    output = checked_path(config["output_directory"])
    transport = checked_path(config["transport_root"])
    require(not output.exists() and output.parent.is_dir(), "new original study output")
    require(not transport.exists() and transport.parent.is_dir(), "new short transport root")
    import runtime_owner
    binding = runtime_owner.configure(config["runtime_owner_contract"])
    require(binding["controller"]["executable"] == config["python"]["path"],
            "original explicitly bound controller Python")
    output.mkdir(mode=0o700)
    put_json(output / "B1_ORIGINAL_START.json", {
        "schema": "hepta.learn.har.a4-start-record.b1", "original_before": origin,
        "input": cp, "go": gp, "original_runtime": binding,
        "history_assumed_zero": False, "restart_supported": False,
    }, 65536)
    from unit_envelope import EnvelopeBook
    book = EnvelopeBook(output)
    try:
        from prospective_accounting import initial_shared, assets
        initial = initial_shared(config, root, origin, book.last)
        book.bind_prior(initial)
        asset_receipt = assets(output, config)
        require(admit_study(cp, gp, root) == config,
                "full original A2 PASS gate after actual asset materialization")
        from reference_loader import load_references
        modules = load_references(root / "references")
        transport.mkdir(mode=0o700)
        from study_driver import run
        return run(root=output, source_root=root, config_pin=cp, go_pin=gp,
                   config=config, modules=modules, book=book, asset_receipt=asset_receipt)
    except BaseException:
        # A rejected or interrupted setup never becomes a successful zero row.
        # Raw h identity/logs remain mandatory even if this write also fails.
        put_json(output / "B1_ENTRY_FAILURE.json", {
            "schema": "hepta.learn.har.a4-entry-failure.b1", "status": "UNKNOWN",
            "original_start": origin, "last_original_observation": book.last,
            "original_begin_still_retained": True, "error": traceback.format_exc(),
            "no_retry_or_new_origin": True, "historical_total_active_ns": None,
        }, 1048576)
        raise


if __name__ == "__main__":
    raise SystemExit(main())
