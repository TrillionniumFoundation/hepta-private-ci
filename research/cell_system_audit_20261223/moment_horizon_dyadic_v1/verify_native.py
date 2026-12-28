"""One fixed qualification of an already built exact dyadic native artifact.

Prefer a HeptaRuntime Colab CPU route for this driver. It does not rebuild, emit,
invoke a VM, train, observe new data, install HIA or call the real MEM owner.
"""

import argparse
from collections import Counter
import ctypes
from fractions import Fraction as F
import json
from pathlib import Path
import platform
import struct
import sys
import time
import traceback

from identity import digest, file_record, require, snapshot, source_snapshot, write_json


def guarded(data):
    before = b"\xc3" * 16 + data + b"\xd7" * 16
    allocation = (ctypes.c_ubyte * len(before)).from_buffer_copy(before)
    return allocation, ctypes.addressof(allocation) + 16, before


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--repo-root", required=True)
    parser.add_argument("--manifest-sha", required=True)
    parser.add_argument("--build-result", required=True)
    parser.add_argument("--build-result-sha", required=True)
    parser.add_argument("--library", required=True)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    here = Path(__file__).resolve().parent
    started, cpu = time.monotonic_ns(), time.process_time_ns()
    counts = Counter()
    native_ns = 0
    current_label = None
    result = {"status": "FAIL", "D": 0, "E": 0, "training": 0, "new_observations": 0,
              "real_MEM_calls": 0, "vm_calls": 0, "build_calls": 0, "automatic_retry": False,
              "source_manifest_sha256": args.manifest_sha, "build_result_sha256": args.build_result_sha}
    trace = (output / "TRACE.jsonl").open("x", encoding="utf-8")

    def log(record):
        trace.write(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")
        trace.flush()

    def oracle_record(phase, name, counters):
        counts["reference_" + phase + "s"] += 1
        log({"type": "reference_" + phase, "label": current_label, "reference": name, "counters": counters})

    try:
        require(__debug__, "qualification rejects Python optimization")
        require(sys.platform == "linux" and platform.machine().lower() in ("x86_64", "amd64")
                and sys.byteorder == "little" and all(ctypes.sizeof(kind) == 8
                    for kind in (ctypes.c_void_p, ctypes.c_size_t, ctypes.c_long)), "Linux x86-64 LP64 host")
        pins = json.loads((here / "REFERENCE_PINS.json").read_bytes())
        protocol = json.loads((here / "PROTOCOL.json").read_bytes())
        before = {"sources": source_snapshot(here, args.manifest_sha),
                  "references": snapshot(args.repo_root, pins["project_files"])}
        build_raw = Path(args.build_result).read_bytes()
        require(digest(build_raw) == args.build_result_sha, "pinned build receipt changed")
        build = json.loads(build_raw)
        require(build["status"] == "BUILD_PASS_NOT_EXECUTED"
                and build["source_manifest_sha256"] == args.manifest_sha
                and build["resource_gate"]["status"] == "PASS", "matching completed build and resource gate")
        library = file_record(args.library)
        require(all(library[key] == build["library"][key] for key in ("sha256", "bytes")), "exact built library")
        require(build["link_result"]["profile"] == protocol["build"]["profile"]
                and build["link_result"]["foreign_buffer_exports"] == [["f0", 512]], "fixed three-loan profile")
        write_json(output / "PROTOCOL_AT_START.json", protocol)
        write_json(output / "SOURCE_IDENTITIES_AT_START.json", before)
        write_json(output / "EXECUTION_INPUT.json", {"arguments": vars(args), "python": sys.version,
                   "platform": platform.platform(), "library": library,
                   "numpy_used": False, "scipy_used": False, "runtime": "host recorded by external route receipt"})
        sys.path.insert(0, str(Path(args.repo_root).resolve()))
        import cases as case_module
        import oracles as oracle_module
        import reference as reference_module
        for module in (case_module, oracle_module, reference_module):
            require(Path(module.__file__).resolve() == here / (module.__name__ + ".py"), "qualification module origin")
        for name in ("finite_future_v1.finite_future", "moment_future_v1.moment_future",
                     "unnormalized_moment_v1.unnormalized_moment", "moment_h0_native_v1.reference"):
            full_name = "research.cell_system_audit_20261223." + name
            imported = Path(sys.modules[full_name].__file__).resolve()
            require(imported == Path(args.repo_root).resolve() / (full_name.replace(".", "/") + ".py"),
                    "frozen reference module origin")
        REJECT, decode, transition = reference_module.REJECT, reference_module.decode, reference_module.transition
        h0_bytes, plans = oracle_module.h0_bytes, oracle_module.plans
        cases = tuple(case_module.all_cases())
        expected_groups = protocol["qualification"]["groups"]
        require(Counter(case.group for case in cases) == Counter(expected_groups), "predeclared fixed case groups")
        require(len(cases) == 1531 and len({case.label for case in cases}) == 1531, "fixed unique ordered cases")
        with (output / "FRAMES.jsonl").open("x", encoding="utf-8") as frames:
            for order, case in enumerate(cases):
                frames.write(json.dumps({"order": order, "label": case.label, "kind": case.kind,
                    "group": case.group, "source_hex": case.source.hex(), "output_hex": case.output.hex(),
                    "workspace_hex": case.workspace.hex(), "equivalence_key": case.equivalence_key},
                    sort_keys=True, separators=(",", ":")) + "\n")
        loaded = ctypes.CDLL(str(Path(args.library).resolve()))
        function = loaded.f0
        function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        function.restype = ctypes.c_uint64  # Both ABI status and Core u32 are observable.
        equivalent, equivalent_counts, tag_witness = {}, Counter(), {}
        for order, case in enumerate(cases):
            current_label = case.label
            expected_code = 1 << 32 if case.kind == "abi_extent" else None
            expected_output = case.output
            frame = None
            exact_costs = None
            reference_results = []
            if case.kind != "abi_extent":
                expected_code, expected_output = transition(case.source, case.output, case.workspace)
                counts["signed_integer_reference_returns"] += 1
                require(expected_code == (96 if case.kind == "legal" else REJECT), "case kind vs literal signed reference")
            if case.kind == "legal":
                frame = decode(case.source)
                words = struct.unpack("<12Q", expected_output)
                exact_costs = tuple(F(value, words[5]) for value in words[2:5])
                for name, action, costs, counters in plans(frame, oracle_record):
                    require((action, costs) == (words[1], exact_costs), "exact frozen reference mismatch: " + name)
                    counts["fraction_cost_comparisons"] += 3
                    reference_results.append({"name": name, "action": action,
                        "costs": [str(value) for value in costs], "counters": counters})
                if frame.horizon == 0:
                    require(h0_bytes(frame) == expected_output[:64], "whole old H0 output mismatch")
                    counts["old_h0_full_output_comparisons"] += 1
                if case.equivalence_key is not None:
                    key = case.equivalence_key
                    decision = (words[1], exact_costs)
                    if key in equivalent:
                        require(equivalent[key] == decision, "non-reduced Q/R changed exact action or cost")
                        counts["equivalent_representation_comparisons"] += 1
                    equivalent[key] = decision
                    equivalent_counts[key] += 1
                if case.label in ("main/1/4/1/0/2", "main/1/5/1/0/2"):
                    tag_witness[case.label] = exact_costs

            allocations = [guarded(data) for data in (case.source, case.output, case.workspace)]
            arguments = [value for (_, pointer, _), data in zip(allocations,
                         (case.source, case.output, case.workspace), strict=True) for value in (pointer, len(data))]
            counts["native_entry_attempts"] += 1
            log({"type": "native_attempt", "order": order, "label": case.label,
                 "expected_packed_code_decimal": str(expected_code),
                 "buffers_before_hex": [before_bytes.hex() for _, _, before_bytes in allocations]})
            call_started = time.perf_counter_ns()
            actual_code = int(function(*arguments))
            elapsed = time.perf_counter_ns() - call_started
            counts["native_entry_returns"] += 1
            native_ns += elapsed
            after = [bytes(allocation) for allocation, _, _ in allocations]
            log({"type": "native_return", "order": order, "label": case.label,
                 "packed_code_decimal": str(actual_code), "abi_status": actual_code >> 32,
                 "core_u32": actual_code & 0xFFFFFFFF, "native_wall_ns": elapsed,
                 "buffers_after_hex": [data.hex() for data in after]})
            require(actual_code == expected_code, "complete packed ABI/Core return differs")
            require(after[0] == allocations[0][2] and after[2] == allocations[2][2], "read-only/workspace/guards changed")
            require(after[1] == b"\xc3"*16 + expected_output + b"\xd7"*16, "complete output or guards differ")
            counts["full_three_buffer_checks"] += 1
            counts[case.kind] += 1
            if frame is not None:
                counts["positive_mass" if frame.mass else "zero_mass"] += 1
            log({"type": "case_pass", "order": order, "label": case.label, "group": case.group,
                 "host_action": None if frame is None or frame.mass == 0 else words[1],
                 "costs": None if exact_costs is None else [str(value) for value in exact_costs],
                 "references": reference_results})

        require(len(equivalent_counts) == 48 and set(equivalent_counts.values()) == {6}, "48 six-representation groups")
        require(len(tag_witness) == 2 and len(set(tag_witness.values())) == 2, "aggregate-only hidden-tag counterexample retained")
        expected = {"native_entry_attempts": 1531, "native_entry_returns": 1531,
                    "full_three_buffer_checks": 1531, "legal": 1416, "core_reject": 112, "abi_extent": 3,
                    "positive_mass": 1308, "zero_mass": 108, "reference_attempts": 4032,
                    "reference_returns": 4032, "fraction_cost_comparisons": 12096,
                    "old_h0_full_output_comparisons": 472, "signed_integer_reference_returns": 1528,
                    "equivalent_representation_comparisons": 240}
        require(dict(counts) == expected, "qualification counter contract differs")
        after = {"sources": source_snapshot(here, args.manifest_sha),
                 "references": snapshot(args.repo_root, pins["project_files"])}
        require(before == after and library == file_record(args.library), "source/reference/native library changed")
        write_json(output / "SOURCE_IDENTITIES_AT_END.json", after)
        result.update(status="PASS", library=library, groups=expected_groups, equivalent_groups=48,
                      hidden_tag_counterexample={key: [str(value) for value in costs] for key, costs in tag_witness.items()},
                      build_resource_gate=build["resource_gate"], default_HIA_deployed=False,
                      general_solver=False, infinite_horizon=False, real_owner_commit=False)
    except BaseException as error:
        result.update(error_type=type(error).__name__, error=str(error), failed_or_incomplete_case=current_label)
        (output / "ERROR.txt").write_text(traceback.format_exc())
    finally:
        trace.close()
    result.update(counts=dict(counts), native_invokes_without_confirmed_return=
                  counts["native_entry_attempts"] - counts["native_entry_returns"],
                  summed_native_call_wall_ns=native_ns, wall_ns=time.monotonic_ns() - started,
                  parent_cpu_ns=time.process_time_ns() - cpu,
                  cost_scope="native timer excludes Python oracle, loading, hashing, transport and build")
    write_json(output / "RESULT.json", result)
    print(json.dumps(result, sort_keys=True), flush=True)
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
