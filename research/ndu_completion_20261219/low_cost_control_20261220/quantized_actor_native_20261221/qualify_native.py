"""One isolated real-profile integer qualification worker; no model or targets."""
import argparse
import datetime
import json
from pathlib import Path
import resource
import struct
import sys
sys.dont_write_bytecode = True
import time
import traceback

from native_identity import dump, identity, require
from native_loader import NativeDot, owned_call


def vectors(limits):
    yield "zero", [0] * 96
    yield "upper", list(limits)
    yield "lower", [-v for v in limits]
    for i in range(96):
        for sign in (-1, 1):
            row = [0] * 96
            row[i] = sign * limits[i]
            yield f"basis_{i}_{sign}", row
    for sign in (-1, 1):
        yield f"alternating_{sign}", [sign * (1 if i % 2 else -1) * limits[i] for i in range(96)]


def integer_reference(vector, profile):
    require(all(abs(v) <= limit for v, limit in zip(vector, profile["input_abs_limits"])), "Reference domain")
    result = []
    for j in range(3):
        total = profile["integer_bias"][j]
        for i in range(96):
            total += vector[i] * profile["integer_weight"][i][j]
            require(abs(total) <= profile["accumulator_abs_bounds"][j], "Reference prefix escaped proof")
        result.append(total)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--build", required=True, type=Path)
    parser.add_argument("--build-manifest-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    require(output != args.build.resolve() and not output.is_relative_to(args.build.resolve()), "Qualification output must be separate")
    output.mkdir(parents=True, exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
    started, code, native = time.monotonic(), 1, None
    record = dict(schema="hepta.quantized-native.integer-qualification.v1", command=sys.argv,
                  started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), automatic_retry=False,
                  build_manifest_sha256=args.build_manifest_sha256, calls_attempted=0, calls_completed=0,
                  calls_verified=0, generator_inference_executed=False, real_input_paths_executed=False,
                  targets_read=False, python_version=sys.version,
                  python_executable_identity=identity(Path(sys.executable).resolve()))
    dump(output / "START.json", record)
    try:
        native = NativeDot(args.build, args.build_manifest_sha256, mode="integer_qualification")
        record.update(profile_sha256=native.backend_identity["profile_sha256"],
                      actor_id=native.profile["actor_id"], native_identity=native.backend_identity,
                      setup_wall_ns=native.setup_wall_ns)
        with (output / "cases.jsonl").open("x", encoding="utf-8") as stream:
            def emit(value):
                stream.write(json.dumps(value, sort_keys=True, allow_nan=False) + "\n")
                stream.flush()

            def call(label, vector, expected_status=0, **options):
                record["calls_attempted"] += 1
                index = record["calls_attempted"]
                emit(dict(phase="before_call", index=index, case=label, vector=vector,
                          expected_packed_status=expected_status, options=options))
                observed, payload = owned_call(native.function, struct.pack("<96q", *vector), **options)
                record["calls_completed"] += 1
                emit(dict(phase="returned", index=index, case=label, observation=observed))
                require(observed["returned_u64"] == expected_status, "Unexpected ABI/Core status: " + label)
                if expected_status:
                    require(observed["failure_bytes_unchanged"], "Rejected call changed input/output: " + label)
                else:
                    expected = integer_reference(vector, native.profile)
                    require(observed["outside_output_unchanged"] and list(struct.unpack("<3q", payload)) == expected,
                            "Integer dot or owned-byte preservation differs: " + label)
                record["calls_verified"] += 1
            limits, zero = native.profile["input_abs_limits"], [0] * 96
            for label, vector in vectors(limits):
                call(label, vector)
            call("adjacent_owned_ranges", zero, variant="adjacent")
            for length in (0, 760, 767):
                call(f"input_length_{length}", zero, 10, input_length=length)
            for length in (0, 8, 16, 23, 25):
                call(f"output_length_{length}", zero, 11, output_length=length)
            call("input_foreign_extent", zero, 1 << 32, input_length=769)
            call("output_foreign_extent", zero, 1 << 32, output_length=769)
            for variant in ("null_input", "null_output"):
                call(variant, zero, 2 << 32, variant=variant)
            for variant in ("overlap0", "overlap8"):
                call(variant, zero, 4 << 32, variant=variant)
            for i in (0, 47, 92, 95):
                for value in (-limits[i] - 1, limits[i] + 1, -(1 << 63), (1 << 63) - 1):
                    vector = zero.copy()
                    vector[i] = value
                    call(f"domain_{i}_{value}", vector, 12)
        require(record["calls_attempted"] == record["calls_completed"] == record["calls_verified"] == 228,
                "Qualification case inventory differs")
        record.update(normal_calls=198, refused_calls=30, diagnostic_integer_mac_count=198 * 288,
                      rejected_calls_dot_macs=0)
        code = 0
    except BaseException:
        record["failure"] = traceback.format_exc()
        print(record["failure"], file=sys.stderr, flush=True)
    if native is not None:
        try:
            native.check_unchanged()
            record["end_identity_unchanged"] = True
        except BaseException:
            record["end_identity_failure"] = traceback.format_exc()
            code = 1
    else:
        record["end_identity_unchanged"] = False
    record.update(passed=code == 0, exit_code=code, elapsed_seconds=time.monotonic() - started,
                  ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    dump(output / "RESULT.json", record)
    dump(output / "MANIFEST.json", {path.name: identity(path) for path in sorted(output.iterdir()) if path.is_file()})
    print(json.dumps(dict(passed=code == 0, calls_completed=record["calls_completed"], exit_code=code)), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
