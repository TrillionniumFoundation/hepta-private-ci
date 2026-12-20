"""Execute one half of the predeclared circuit with the actual HIA library."""

import json
import time
from fractions import Fraction

from loop_process import read_process_identity, require_distinct_process
from native_runtime import NativeTemporal
from reference import one_step
from tissue_io import copy_build, pinned, require, sha, write
from tissue_model import (
    S,
    coupled_parameters,
    decode_fraction,
    encode_fraction,
    fixture_inputs,
    gap_squared,
    initial_states,
    next_allowance,
    radius_squared,
)


def verify_warm_records(root, warm, snapshot, protocol, manifest, frame_data):
    require(
        warm["schema"] == "hepta.native-tissue-process.v1"
        and warm["stage"] == "warm"
        and warm["publication"] == manifest["publication"]
        and warm["frozen_source_unchanged"] is True
        and warm["library_unchanged"] is True,
        "sealed warm process lineage",
    )
    require(
        snapshot["schema"] == "hepta.native-tissue-state.v1"
        and snapshot["publication"] == manifest["publication"],
        "snapshot schema",
    )
    expected = dict(
        completed_ticks=32,
        native_calls=64,
        cell_updates=448,
        output_coordinates=896,
        exact_reference_cell_steps=448,
        rejections=0,
    )
    require(
        all(
            type(warm["costs"].get(key)) is int and warm["costs"][key] == value
            for key, value in expected.items()
        ),
        "complete warm execution counts",
    )
    records = {}
    for name, key in (
        ("FRAMES.jsonl", "frames_sha256"),
        ("NATIVE_TRACE.jsonl", "native_trace_sha256"),
    ):
        path = root / "warm" / name
        require(
            sha(path) == warm["result"][key], "sealed warm journal identity: " + name
        )
        records[name] = [json.loads(line) for line in path.read_text().splitlines()]
    frames, calls = records["FRAMES.jsonl"], records["NATIVE_TRACE.jsonl"]
    require(len(frames) == 32 and len(calls) == 128, "retained warm record counts")
    previous, allowance, clock = initial_states(protocol), Fraction(2), 0
    for index, (record, frame) in enumerate(
        zip(frames, frame_data["frames"][:32], strict=True)
    ):
        require(
            record["frame"] == frame and record["before"] == previous,
            "warm frame sequence and state continuity",
        )
        allowance = next_allowance(allowance, frame["ticks"])
        clock += frame["ticks"]
        require(
            record["clock_ticks"] == clock
            and decode_fraction(record["paired_allowance"]) == allowance,
            "warm cumulative clock and allowance",
        )
        for offset, name in enumerate(("positive", "negative")):
            number = 2 * index + offset + 1
            before, after = calls[2 * number - 2 : 2 * number]
            require(
                before["event"] == "before"
                and after["event"] == "after"
                and before["call"] == number
                and after["call"] == number
                and before["label"] == f"warm:{index}:{name}"
                and before["rejection"] is False
                and after["status"] == 56
                and after["guards_intact"] is True,
                "complete warm native batch records",
            )
        previous = record["after"]
    require(
        snapshot["states"] == previous
        and snapshot["clock_ticks"] == clock
        and decode_fraction(snapshot["paired_allowance"]) == allowance,
        "snapshot equals the final sealed warm frame",
    )
    require(
        warm["result"]["input_sha256"] == snapshot["input_sha256"],
        "warm result binds retained inputs",
    )
    build_pin = sha(root / "build" / "BUILD_RESULT.json")
    require(
        snapshot["build_result_sha256"] == build_pin
        and warm["result"]["build_result_sha256"] == build_pin,
        "retained native build receipt identity",
    )


def stage(args, protocol, manifest, costs):
    root = args.root.resolve()
    if args.stage == "warm":
        root.mkdir(parents=True, exist_ok=False)
        write(root / "PROTOCOL.json", protocol)
        write(root / "INPUTS.json", fixture_inputs(protocol))
        copy_build(
            args.native_build,
            args.build_result_pin,
            root / "build",
            protocol["library_sha256"],
        )
        states, allowance = initial_states(protocol), Fraction(2)
        start, end, clock = 0, 32, 0
    else:
        warm = pinned(root / "WARM_PROCESS.json", args.warm_process_pin)
        snapshot = pinned(root / "SNAPSHOT.json", args.snapshot_pin)
        require(
            warm["status"] == "PASS" and warm["source_pin"] == args.source_pin,
            "successful same-source warm execution",
        )
        require(
            warm["result"]["snapshot_sha256"] == args.snapshot_pin,
            "warm process binds snapshot",
        )
        require(
            snapshot["process_identity"] == warm["process_identity"],
            "warm snapshot actual process identity",
        )
        require_distinct_process(snapshot["process_identity"])
        require(
            snapshot["source_pin"] == args.source_pin
            and snapshot["library_sha256"] == protocol["library_sha256"]
            and snapshot["next_step"] == 32
            and snapshot["topology_epoch"] == 0
            and snapshot["state_basis"] == "native2d-q24-v1",
            "snapshot lineage",
        )
        require(snapshot["input_sha256"] == sha(root / "INPUTS.json"), "input identity")
        require(
            snapshot["protocol_sha256"] == sha(root / "PROTOCOL.json"),
            "protocol identity",
        )
        require(
            json.loads((root / "PROTOCOL.json").read_bytes()) == protocol,
            "same frozen protocol",
        )
        states = snapshot["states"]
        allowance = decode_fraction(snapshot["paired_allowance"])
        start, end, clock = 32, 64, snapshot["clock_ticks"]
    frame_data = json.loads((root / "INPUTS.json").read_bytes())
    require(frame_data == fixture_inputs(protocol), "predeclared inputs")
    if args.stage == "cold":
        verify_warm_records(root, warm, snapshot, protocol, manifest, frame_data)
    require(set(states) == {"positive", "negative"}, "two trajectory identities")
    for rows in states.values():
        require(
            len(rows) == 7
            and all(len(row) == 2 and all(type(x) is int for x in row) for row in rows),
            "complete integer snapshot",
        )
        require(radius_squared(rows) <= (2 * S) ** 2, "initial radius")
    output = root / args.stage
    output.mkdir(exist_ok=False)
    native = NativeTemporal(root / "build", output / "NATIVE_TRACE.jsonl")
    require(
        native.library_sha256 == protocol["library_sha256"], "actual loaded library"
    )
    costs.update(
        native_calls=0,
        native_ns=0,
        cell_updates=0,
        output_coordinates=0,
        completed_ticks=0,
        exact_reference_cell_steps=0,
        reference_ns=0,
    )
    maximum_radius, maximum_gap = 0, 0
    try:
        with (output / "FRAMES.jsonl").open("x") as trace:
            for frame in frame_data["frames"][start:end]:
                before = {
                    name: [row[:] for row in rows] for name, rows in states.items()
                }
                updates, drives = {}, {}
                for name in ("positive", "negative"):
                    parameters, numerators = coupled_parameters(
                        protocol, before[name], frame
                    )
                    actual = native.step(
                        before[name],
                        frame["ticks"],
                        parameters,
                        label=f"{args.stage}:{frame['step']}:{name}",
                    )
                    ref_start = time.perf_counter_ns()
                    expected, _ = one_step(before[name], frame["ticks"], parameters)
                    costs["reference_ns"] += time.perf_counter_ns() - ref_start
                    costs["exact_reference_cell_steps"] += 7
                    require(actual == expected, "independent Fraction output mismatch")
                    radius = radius_squared(actual)
                    require(radius <= (2 * S) ** 2, "radius-two invariant")
                    maximum_radius = max(maximum_radius, radius)
                    updates[name] = actual
                    drives[name] = dict(
                        parameters=parameters, numerators=numerators, denominator=65536
                    )
                states = updates
                allowance = next_allowance(allowance, frame["ticks"])
                gap = gap_squared(states)
                require(
                    Fraction(gap, S * S) <= allowance * allowance,
                    "exact rational paired-error allowance",
                )
                maximum_gap = max(maximum_gap, gap)
                clock += frame["ticks"]
                record = dict(
                    frame=frame,
                    before=before,
                    drives=drives,
                    after=states,
                    paired_gap_squared_q48=str(gap),
                    paired_allowance=encode_fraction(allowance),
                    clock_ticks=clock,
                )
                trace.write(json.dumps(record, sort_keys=True) + "\n")
                trace.flush()
                costs["completed_ticks"] += 1
        state_record = dict(
            schema="hepta.native-tissue-state.v1",
            states=states,
            next_step=end,
            topology_epoch=0 if end == 32 else 1,
            state_basis="native2d-q24-v1",
            clock_ticks=clock,
            paired_allowance=encode_fraction(allowance),
            source_pin=args.source_pin,
            publication=manifest["publication"],
            library_sha256=native.library_sha256,
            build_result_sha256=sha(root / "build" / "BUILD_RESULT.json"),
            input_sha256=sha(root / "INPUTS.json"),
            protocol_sha256=sha(root / "PROTOCOL.json"),
            process_identity=read_process_identity(),
        )
        snapshot_path = root / (
            "SNAPSHOT.json" if args.stage == "warm" else "FINAL_STATE.json"
        )
        write(snapshot_path, state_record)
        return dict(
            snapshot_sha256=sha(snapshot_path),
            input_sha256=sha(root / "INPUTS.json"),
            build_result_sha256=sha(root / "build" / "BUILD_RESULT.json"),
            frames_sha256=sha(output / "FRAMES.jsonl"),
            native_trace_sha256=sha(output / "NATIVE_TRACE.jsonl"),
            maximum_radius_squared_q48=str(maximum_radius),
            maximum_paired_gap_squared_q48=str(maximum_gap),
            final_paired_gap_squared_q48=str(gap_squared(states)),
            final_paired_allowance=encode_fraction(allowance),
        )
    finally:
        costs.update(
            native_calls=native.calls,
            native_ns=native.native_ns,
            cell_updates=native.coordinates // 2,
            output_coordinates=native.coordinates,
            rejections=native.rejections,
        )
        native.close()
