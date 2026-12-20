"""Independently review the one externally pinned native-tissue execution."""

import argparse
import hashlib
import json
import resource
import sys
import time
import traceback
from fractions import Fraction
from pathlib import Path
from uuid import UUID

from independent_tissue import (
    check_retained_inputs,
    fraction,
    initial,
    replay_half,
    require,
)

SOURCE_PIN = "631ea1f9d18211d969660bc3dfd006cdcaefd3ff418b1cb24b85dde4bb98f8a7"
PUBLICATION = "5cdbfedbeba55f6c60e84c6c16e2898bc121ab3e"
BUILD_PIN = "f63c23d0f07144559730853f084514f938f333da9a687a4a8cf6b0c6ce0b89af"
LIBRARY_PIN = "d3147671163fc34e17f01646d11fc86b1c4702577c0654951e647fa52ef5d9e3"
PINS = {
    "WARM_PROCESS.json": "c869f24beb7d78e453d3a89717d48115e9c35b88b6194d52e148fe0a061f5a66",
    "COLD_PROCESS.json": "7bbbfcf1e5546bcad3ae120a283431e1dfca40b15e507895982d54e80f5fdf23",
    "SNAPSHOT.json": "34692b6066beddfc8fc9a5da0aceb9911a2410c02a570f265b15e9de33bcd107",
    "FINAL_STATE.json": "e339f06bab53ff3fbf32bd9bb4b80939afaa36ee1671b4b09c4df0aab721de76",
    "INPUTS.json": "6b8cb3aee2f507bbedc8421aed757eabf7e79fc25b925ee37b7aaa314d1b735c",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def json_read(path):
    return json.loads(path.read_bytes())


def identity(value):
    keys = {
        "schema",
        "boot_id",
        "pid_namespace_device",
        "pid_namespace_inode",
        "starttime_ticks",
        "pid",
    }
    require(
        type(value) is dict
        and set(value) == keys
        and value["schema"] == "hepta.linux-process-identity.v1",
        "kernel identity schema",
    )
    boot = UUID(value["boot_id"])
    require(boot.int > 0 and str(boot) == value["boot_id"], "canonical boot ID")
    for name in keys - {"schema", "boot_id"}:
        require(
            type(value[name]) is int and 0 <= value[name] < 2**64,
            "kernel integer identity",
        )
    require(
        0 < value["pid"] < 2**31 and value["pid_namespace_inode"] > 0,
        "PID/namespace range",
    )
    return tuple(value[key] for key in sorted(keys))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--source-manifest", required=True, type=Path)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    root, source, output = (
        args.root.resolve(),
        args.source_root.resolve(),
        args.output.resolve(),
    )
    require(
        not output.is_relative_to(root) and not output.is_relative_to(source),
        "separate review output",
    )
    output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter(), time.process_time()
    watched, report = (
        {},
        {"status": "FAIL", "schema": "hepta.native-tissue-independent-review.v1"},
    )

    def watch(path, expected=None):
        value = sha(path)
        if expected is not None:
            require(value == expected, "external or chained file pin: " + str(path))
        watched[str(path)] = value
        return value

    try:
        watch(args.source_manifest, SOURCE_PIN)
        manifest = json_read(args.source_manifest)
        require(
            manifest["schema"] == "hepta.native-tissue-source.v1"
            and manifest["publication"] == PUBLICATION
            and len(manifest["files"]) == 13,
            "published 13-source closure",
        )
        seen = set()
        for row in manifest["files"]:
            relative = Path(row["path"])
            require(
                not relative.is_absolute()
                and ".." not in relative.parts
                and row["path"] not in seen,
                "unique relative source path",
            )
            seen.add(row["path"])
            path = (source / relative).resolve()
            require(
                source in path.parents and path.stat().st_size == row["bytes"],
                "source size/path",
            )
            watch(path, row["sha256"])
        for name, expected in PINS.items():
            watch(root / name, expected)
        protocol_path = root / "PROTOCOL.json"
        watch(protocol_path)
        original = (
            source
            / "research/seven_cell_audit_20261220_continuation/native_tissue/protocol.json"
        )
        canonical = (
            json.dumps(json_read(original), indent=2, sort_keys=True, ensure_ascii=True)
            + "\n"
        )
        require(
            protocol_path.read_bytes() == canonical.encode("utf-8"),
            "canonical frozen protocol",
        )
        protocol = json_read(protocol_path)
        require(
            protocol["nodes"] == 7
            and protocol["steps"] == 64
            and protocol["cold_boundary"] == 32
            and protocol["state_scale"] == 2**24
            and protocol["damping_q8"] == [128, 160, 192, 224, 256, 288, 320]
            and protocol["rotation_q8"] == [-192, -128, -64, 0, 64, 128, 192],
            "fixed mathematical contract",
        )
        watch(root / "build/BUILD_RESULT.json", BUILD_PIN)
        build = json_read(root / "build/BUILD_RESULT.json")
        require(
            build["status"] == "PASS" and build["library_sha256"] == LIBRARY_PIN,
            "qualified build",
        )
        watch(root / "build/libtemporal_be_q24.so", LIBRARY_PIN)
        watch(root / "build/temporal_be_q24.hepta", build["generated_sha256"])
        for name, expected in build["source_files"].items():
            watch(
                source
                / "research/seven_cell_audit_20261220_continuation/hia_temporal"
                / name,
                expected,
            )
        inputs = json_read(root / "INPUTS.json")
        check_retained_inputs(protocol, inputs)
        states, allowance, clock = initial(protocol), Fraction(2), 0
        identities, totals = {}, {}
        for stage, start, end, state_file in (
            ("warm", 0, 32, "SNAPSHOT.json"),
            ("cold", 32, 64, "FINAL_STATE.json"),
        ):
            process = json_read(root / (stage.upper() + "_PROCESS.json"))
            require(
                process["schema"] == "hepta.native-tissue-process.v1"
                and process["stage"] == stage
                and process["status"] == "PASS"
                and process["source_pin"] == SOURCE_PIN
                and process["publication"] == PUBLICATION
                and process["frozen_source_unchanged"] is True
                and process["library_unchanged"] is True,
                "successful published process",
            )
            identities[stage] = process["process_identity"]
            identity(identities[stage])
            result = process["result"]
            frame_path, native_path = (
                root / stage / "FRAMES.jsonl",
                root / stage / "NATIVE_TRACE.jsonl",
            )
            watch(frame_path, result["frames_sha256"])
            watch(native_path, result["native_trace_sha256"])
            records = [json.loads(line) for line in frame_path.read_text().splitlines()]
            calls = [json.loads(line) for line in native_path.read_text().splitlines()]
            states, allowance, clock, totals[stage] = replay_half(
                stage,
                records,
                calls,
                inputs["frames"][start:end],
                protocol,
                states,
                allowance,
                clock,
            )
            for key in (
                "native_calls",
                "cell_updates",
                "output_coordinates",
                "native_ns",
            ):
                require(
                    process["costs"][key] == totals[stage][key],
                    "actual native cost reconciliation",
                )
            require(
                process["costs"]["completed_ticks"] == 32
                and process["costs"]["exact_reference_cell_steps"] == 448
                and process["costs"]["rejections"] == 0,
                "complete original validation counters",
            )
            for key in (
                "maximum_radius_squared_q48",
                "maximum_paired_gap_squared_q48",
                "final_paired_gap_squared_q48",
            ):
                require(result[key] == totals[stage][key], "reported trajectory metric")
            require(
                fraction(result["final_paired_allowance"]) == allowance,
                "process final allowance",
            )
            snapshot = json_read(root / state_file)
            require(
                snapshot["schema"] == "hepta.native-tissue-state.v1"
                and snapshot["states"] == states
                and snapshot["next_step"] == end
                and snapshot["topology_epoch"] == (0 if end == 32 else 1)
                and snapshot["state_basis"] == "native2d-q24-v1"
                and snapshot["clock_ticks"] == clock
                and fraction(snapshot["paired_allowance"]) == allowance,
                "entire restored state and time agree with initial-state reconstruction",
            )
            require(
                snapshot["process_identity"] == identities[stage]
                and snapshot["source_pin"] == SOURCE_PIN
                and snapshot["publication"] == PUBLICATION
                and snapshot["library_sha256"] == LIBRARY_PIN
                and snapshot["build_result_sha256"]
                == result["build_result_sha256"]
                == BUILD_PIN
                and snapshot["input_sha256"]
                == result["input_sha256"]
                == PINS["INPUTS.json"]
                and snapshot["protocol_sha256"] == sha(protocol_path)
                and result["snapshot_sha256"] == PINS[state_file],
                "complete snapshot lineage",
            )
        require(
            identity(identities["warm"]) != identity(identities["cold"]),
            "two kernel process lifetimes",
        )
        report.update(
            status="PASS",
            checked_native_calls=128,
            checked_cell_updates=896,
            checked_output_coordinates=1792,
            paired_bound_checks=64,
            exact_initial_to_final_reconstruction=True,
            stages=totals,
            original_native_ns=sum(x["native_ns"] for x in totals.values()),
            process_identities=identities,
            final_clock_ticks=clock,
            final_paired_gap_squared_q48=totals["cold"]["final_paired_gap_squared_q48"],
        )
    except BaseException:
        report["error"] = traceback.format_exc()
    finally:
        unchanged = all(
            Path(path).is_file() and sha(Path(path)) == value
            for path, value in watched.items()
        )
        if not unchanged:
            report.update(
                status="FAIL", postcheck_error="retained source or evidence changed"
            )
        report.update(
            source_pin=SOURCE_PIN,
            publication=PUBLICATION,
            watched_files=watched,
            retained_bytes_unchanged=unchanged,
            new_native_calls=0,
            new_scientific_samples=0,
            production_imports=0,
            argv=sys.argv,
            wall_seconds=time.perf_counter() - started,
            process_cpu_seconds=time.process_time() - cpu,
            maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            checker_sources={
                p.name: sha(p)
                for p in (
                    Path(__file__),
                    Path(__file__).with_name("independent_tissue.py"),
                )
            },
            limits=[
                "Offline replay of one existing functional fixture, not new independent samples.",
                "Raw guard bytes are absent from this original runtime journal; only its retained guard-check flag is available.",
                "A zero observed terminal gap does not prove strict contraction of every quantized trajectory.",
            ],
        )
        (output / "INDEPENDENT_REVIEW.json").write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n"
        )
        print(
            json.dumps(
                {
                    key: report[key]
                    for key in ("status", "retained_bytes_unchanged", "wall_seconds")
                }
            )
        )
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
