"""Execute one separately approved fixed 2,048-call qualification on saved inputs."""

import argparse
import gzip
import json
from pathlib import Path
import resource
import sys
import time
import traceback

from inputs import inspect, metadata, read, require, sha


def write(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-pins", type=Path, required=True)
    parser.add_argument("--expected-input-pins-sha256", required=True)
    parser.add_argument("--source-freeze", type=Path, required=True)
    parser.add_argument("--expected-source-freeze-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--run-native", action="store_true", help="explicit execution; obtain root review before using")
    args = parser.parse_args()
    require(args.run_native, "native execution was not explicitly requested")
    source = Path(__file__).resolve().parent
    require(args.source_freeze.resolve() == source / "SOURCE_FREEZE.json", "canonical new source freeze")
    freeze_raw = read(args.source_freeze, args.expected_source_freeze_sha256)
    frozen = json.loads(freeze_raw)
    for name, pin in frozen["files"].items():
        require(metadata(read(source / name)) == pin, "frozen new qualification source " + name)
    pins_raw = read(args.input_pins, args.expected_input_pins_sha256)
    require(pins_raw == (source / "INPUT_PINS.json").read_bytes(), "frozen input pins")
    pins = json.loads(pins_raw)
    require(pins["status"] == "PINNED_NO_NATIVE" and pins["native_calls"] == 0, "pre-execution pins")
    locations = {key: Path(value) for key, value in pins["locations"].items()}
    destination = args.output.resolve()
    for root in [source] + list(locations.values()):
        require(destination != root.resolve() and root.resolve() not in destination.parents, "output outside frozen/original roots")
    destination.mkdir(parents=True, exist_ok=False)
    started, cpu_started = time.perf_counter_ns(), time.process_time_ns()
    report = dict(schema="hepta.ring-delay.fair-input-qualification.v1", status="FAIL",
                  native_calls=0, new_fits=0, new_random_data=False, native_repeated_by_family=False)
    native = None
    try:
        identity, snapshots = inspect(locations["fair_run"], locations["recovery_products"], locations["native_run"])
        require(identity == pins["identity"], "all original pinned inputs and native identity before execution")
        for name, raw in snapshots.items():
            path = destination / "input_snapshot" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(raw)
        (destination / "INPUT_PINS.json").write_bytes(pins_raw)
        write(destination / "RUN_INPUT.json", dict(argv=sys.argv, input_pins_sha256=sha(pins_raw),
              source_freeze_sha256=sha(freeze_raw), original_locations=pins["locations"],
              scope="row zero of eight saved seeds; no new generation, fitting, gate dispatch, or model comparison"))
        old_source = locations["native_run"] / "source"
        sys.path.insert(0, str(old_source))
        from verify_native import Native
        from reference import PUSH, READ, checkpoint, command, decode, next_checkpoint, readout
        for name in ("verify_native", "reference", "build", "generate_source", "emitter", "cases"):
            require(Path(sys.modules[name].__file__).resolve() == old_source / (name + ".py"),
                    "actual imported frozen helper: " + name)

        results, final_states, valid_reads, missing_reads = {}, [], 0, 0
        loop_started = time.perf_counter_ns()
        with gzip.open(destination / "NATIVE_TRACE.jsonl.gz", "xt", encoding="utf-8") as trace:
            native = Native(locations["native_run"] / "build", trace)
            for prefix in identity["prefixes"]:
                seed, codes = prefix["seed"], prefix["codes"]
                state, outputs = checkpoint([0] * 5, generation=7), []
                for index, code in enumerate(codes):
                    sequence = 2 * index + 1
                    value = code * 8192
                    status, output = native.step(f"seed-{seed}/event-{index}/push", state, b"\x6d" * 104,
                                                command(state, PUSH, sequence, value=value))
                    require(status == 104 and readout(output) == (0, 0, 0), "whole accepted PUSH")
                    state = next_checkpoint(output)
                    status, output = native.step(f"seed-{seed}/event-{index}/read-lag4", state, b"\x6d" * 104,
                                                command(state, READ, sequence + 1, lag=4))
                    actual = readout(output)
                    expected = (1, 1, codes[index - 4] * 8192) if index >= 4 else (0, 1, 0)
                    require(status == 104 and actual == expected, "independent original-code delay target")
                    state = next_checkpoint(output)
                    valid_reads += actual[0]
                    missing_reads += 1 - actual[0]
                    outputs.append(dict(events=index + 1, read_valid=actual[0], epoch=actual[1], value_q24=actual[2],
                                        native_read_call=native.calls, input_code=code))
                final = decode(state)
                require((final["generation"], final["epoch"], final["revision"], final["sequence"],
                         final["head"], final["count"]) == (7, 1, 256, 256, 3, 5), "finite final metadata without RESET")
                with (destination / f"FINAL_SEED_{seed}.bin").open("xb") as stream:
                    stream.write(state)
                final_states.append(dict(seed=seed, sha256=sha(state), bytes=len(state)))
                results[seed] = outputs
        loop_wall = time.perf_counter_ns() - loop_started
        require(native.calls == 2048 and native.rejections == 0 and (valid_reads, missing_reads) == (992, 32),
                "fixed unique-sequence call budget and read validity")
        captures = []
        for target in identity["capture_targets"]:
            observed = results[target["seed"]][target["events"] - 1]
            require(observed["read_valid"] == 1 and observed["value_q24"] == target["exact_target_q24"]
                    and target["numerator"] * (1 << 24) == observed["value_q24"] * target["denominator"],
                    "original family/capture label equals the same native readout")
            captures.append(dict(**target, native_read_call=observed["native_read_call"],
                                 actual_q24=observed["value_q24"], source_sha256=identity["scientific_files"][target["source"]]["sha256"],
                                 matches=True, new_native_calls=0))
        write(destination / "CAPTURE_CHECKS.json", captures)
        write(destination / "READOUTS.json", results)
        after, _ = inspect(locations["fair_run"], locations["recovery_products"], locations["native_run"])
        require(after == identity, "all 200 originals, frozen native source, build, and library unchanged")
        for name, pin in frozen["files"].items():
            require(metadata(read(source / name)) == pin, "new qualification source unchanged " + name)
        require(args.source_freeze.read_bytes() == freeze_raw, "new source freeze unchanged")
        require(sha(native.path.read_bytes()) == native.library_sha256, "same original native library")
        report.update(status="PASS", unique_native_sequences=8, original_raw_npz=8,
                      checked_family_trace_files=32, checked_family_trace_events=4096,
                      saved_capture_files=160, saved_capture_label_checks=len(captures),
                      push_calls=1024, read_calls=1024, reset_calls=0,
                      valid_reads=valid_reads, insufficient_reads=missing_reads, rejections=0,
                      all_original_inputs_unchanged=True, all_native_source_and_build_unchanged=True,
                      source_and_workspace_unchanged=True, all_buffer_guards_intact=True,
                      library_sha256=native.library_sha256, native_loop_wall_ns=loop_wall,
                      trace_sha256=sha((destination / "NATIVE_TRACE.jsonl.gz").read_bytes()),
                      final_checkpoints=final_states,
                      numeric_frame_bytes_per_call=dict(source=84, workspace=72, output=104),
                      bytes_passed_across_calls=dict(source=2048 * 84, workspace=2048 * 72, output=2048 * 104),
                      oracle_calls=2048, statistics_unit="eight seeds; families share input, horizons share prefixes",
                      cost_scope="whole qualification includes input IO, original helper/oracle, guards and traces; native_ns only sums the 2048 f0 calls; no equal-budget or speed comparison",
                      claim_scope="exact finite saved-row delay target; no other target/model/owner/adoption/RSI claim")
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        if native is not None:
            report.update(native_calls=native.calls, native_ns=native.native_ns,
                          recorded_rejections=native.rejections)
        report.update(wall_ns=time.perf_counter_ns() - started, cpu_ns=time.process_time_ns() - cpu_started,
                      process_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                      rss_scope="whole Linux qualification process, including NumPy input metadata, source snapshots, oracle, and logs")
        write(destination / "QUALIFICATION.json", report)
        print(json.dumps({key: report[key] for key in ("status", "native_calls", "native_ns", "valid_reads",
              "insufficient_reads", "saved_capture_label_checks", "wall_ns", "error") if key in report}, sort_keys=True))


if __name__ == "__main__":
    main()
