"""One bounded C panel: first qualification, or two warmup plus twenty sweeps."""
import argparse
from contextlib import nullcontext
import hashlib
import json
from pathlib import Path
import time
from cost_environment import admit, environment


def main(args):
    actual_environment = environment()
    root, manifest = admit(args.package, args.manifest_sha256)
    if args.panel not in manifest["python_panels"]:
        raise ValueError("Unregistered Python panel")
    # Import the numerical/codec dependencies only after environment admission.
    import numpy as np
    import cost_models
    from cost_codec import roundtrip
    from cost_compare import compare, fingerprint, native_results
    from cost_failure import preserve_current
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    (output / "ENVIRONMENT.json").write_text(json.dumps(actual_environment, sort_keys=True, indent=2) + "\n")
    model = cost_models.load(root, args.panel)
    schedule = json.loads((root / "SCHEDULE.json").read_bytes())["python_panels"][args.panel]
    if len(schedule) != 22 or any(sorted(order) != list(range(256)) for order in schedule):
        raise ValueError("Two complete warmup and twenty complete measured sweeps required")
    expected, native, initial = None, None, None
    qualification_sha = None
    if args.phase == "qualify":
        if args.qualification is not None:
            raise ValueError("First qualification does not accept prior panel outputs")
        if model["kind"] == "hepta":
            native_path = Path(args.native_qualification) / "rows.jsonl"
            if hashlib.sha256(native_path.read_bytes()).hexdigest() != args.native_sha256:
                raise ValueError("Native first-qualification rows identity differs")
            complete = json.loads((native_path.parent / "COMPLETE.json").read_bytes())
            if (complete["phase"] != "qualify" or complete["rows"] != 2560
                    or complete["input_manifest_sha256"] != args.manifest_sha256):
                raise ValueError("Native qualification belongs to another input closure")
            native, initial = native_results(native_path, args.panel, model["mode"])
        orders = [list(range(256))]
    else:
        if args.qualification is None:
            raise ValueError("Timing requires the successful first panel qualification")
        directory = Path(args.qualification)
        seal = json.loads((directory / "COMPLETE.json").read_bytes())
        raw = (directory / "rows.jsonl").read_bytes()
        qualification_sha = hashlib.sha256(raw).hexdigest()
        if (not seal["passed"] or seal["phase"] != "qualify" or seal["panel"] != args.panel
                or seal["rows"] != 256 or seal["manifest_sha256"] != args.manifest_sha256
                or seal["rows_sha256"] != qualification_sha):
            raise ValueError("Successful complete panel qualification required")
        expected = [json.loads(line) for line in raw.splitlines()]
        if [row["row"] for row in expected] != list(range(256)):
            raise ValueError("Qualification row coverage differs")
        orders = schedule
    (output / "lineage.json").write_text(json.dumps(model["lineage"], sort_keys=True, indent=2) + "\n")
    (output / "payloads").mkdir()
    if args.phase == "qualify":
        (output / "reference_arrays").mkdir()
    began, cpu_began = time.perf_counter(), time.process_time()
    completed, failures = 0, 0
    path = output / "rows.jsonl"
    with path.open("x") as stream:
        for sweep, order in enumerate(orders):
            for row in order:
                if time.perf_counter()-began > 565:
                    raise TimeoutError("Bounded panel deadline; retained prefix is incomplete")
                request = model["requests"][row]
                observer = (model["support"].trace_execution(model["q"], model["runtime"])
                            if args.phase == "qualify" and model["kind"] == "hepta" else nullcontext(None))
                interval = time.perf_counter_ns()
                with observer as trace:
                    called = time.perf_counter_ns()
                    result = cost_models.invoke(model, request)
                    model_ns = time.perf_counter_ns()-called
                codec = roundtrip(result["image_u8"][0], result["sampled_tokens"][0])
                pipeline_ns = time.perf_counter_ns()-interval
                verified = time.perf_counter_ns()
                identity = fingerprint(result)
                if expected is not None and (identity != expected[row]["model_result_sha256"]
                        or codec["png_sha256"] != expected[row]["png_sha256"]
                        or codec["token_sha256"] != expected[row]["token_sha256"]):
                    preserve_current(output, {"panel": args.panel, "phase": args.phase,
                        "sweep": sweep, "row": row, "completed_rows": completed,
                        "expected": {key: expected[row][key] for key in
                                     ("model_result_sha256", "png_sha256", "token_sha256")},
                        "actual": {"model_result_sha256": identity,
                                   "png_sha256": codec["png_sha256"], "token_sha256": codec["token_sha256"]},
                        "model_ns": model_ns, "pipeline_ns": pipeline_ns, "retry": False}, result, codec)
                    raise ValueError("Measured output differs from its first qualification; actual words retained")
                check_record = None
                if args.phase == "qualify":
                    check, arrays, margins = compare(model, row, result, trace,
                                                    None if native is None else native[row],
                                                    None if initial is None else initial[row])
                    failures += bool(check.failures)
                    np.savez_compressed(output / f"reference_arrays/{row:03}.npz", **arrays)
                    check_record = {"passed": not check.failures, "failures": check.failures,
                                    "errors": check.errors, "cdf_margins": margins}
                counts = {name: int(result[name]) for name in ("controller_evaluations", "qvi_tick_examples",
                          "qvi_step_calls", "initialization_calls", "decoder_examples")}
                verification_ns = time.perf_counter_ns()-verified
                destruction = time.perf_counter_ns()
                del result
                drop_ns = time.perf_counter_ns()-destruction
                iteration_ns = time.perf_counter_ns()-interval
                record = {"panel": args.panel, "phase": args.phase, "sweep": sweep, "row": row,
                          "warmup": args.phase == "measure" and sweep < 2, "model_ns": model_ns,
                          "encode_ns": codec["encode_ns"], "decode_ns": codec["decode_ns"],
                          "token_format_ns": codec["token_format_ns"], "drop_ns": drop_ns,
                          "component_sum_ns": model_ns + codec["encode_ns"] + codec["decode_ns"] + codec["token_format_ns"] + drop_ns,
                          "pipeline_including_codec_verification_ns": pipeline_ns,
                          "verification_ns": verification_ns, "iteration_ns": iteration_ns,
                          "model_result_sha256": identity, "png_sha256": codec["png_sha256"],
                          "token_sha256": codec["token_sha256"], "counts": counts}
                if check_record is not None:
                    record["qualification"] = check_record
                # Actual identical repeated payloads share one immutable content-addressed member.
                for kind, extension in (("png", "png"), ("token", "txt")):
                    data = codec[kind + "_bytes"]
                    member = output / "payloads" / (codec[kind + "_sha256"] + "." + extension)
                    if member.exists():
                        if member.read_bytes() != data:
                            raise ValueError("Content-addressed output changed")
                    else:
                        with member.open("xb") as saved:
                            saved.write(data)
                stream.write(json.dumps(record, sort_keys=True, allow_nan=False) + "\n")
                stream.flush()
                completed += 1
    receipt = {"schema": "hepta.cost.python-panel.v2", "panel": args.panel, "phase": args.phase,
               "passed": failures == 0, "rows": completed, "failed_rows": failures,
               "manifest_sha256": args.manifest_sha256, "qualification_sha256": qualification_sha,
               "rows_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
               "wall_seconds": time.perf_counter()-began, "cpu_seconds": time.process_time()-cpu_began,
               "phase_observer_during_measurement": False,
               "loop_cap_seconds": 565, "loading_in_loop_cap": False, "outer_child_cap_seconds": 570,
               "warmup_sweeps": 2 if args.phase == "measure" else 0,
               "measured_sweeps": 20 if args.phase == "measure" else 0}
    (output / "COMPLETE.json").write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
    if failures:
        raise ValueError("First qualification failed; no timing is admitted")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for option in ("package", "manifest-sha256", "panel", "output"):
        parser.add_argument("--" + option, required=True)
    parser.add_argument("--phase", choices=("qualify", "measure"), required=True)
    parser.add_argument("--native-qualification")
    parser.add_argument("--native-sha256")
    parser.add_argument("--qualification")
    main(parser.parse_args())
