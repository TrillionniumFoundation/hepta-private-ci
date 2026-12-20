"""Frozen Q24-state qualification; native execution requires prior source review/freeze."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time
import traceback

from build import (
    COMPILER_SHA,
    DEPENDENCIES,
    REVISION,
    require,
    sha,
    verify_source,
    write,
)
from check_cases import (
    boundary_cases,
    counterexamples,
    invalid_cases,
    main_trajectory,
    rational_inputs,
    resets,
)
from check_support import Native, Q, verify_build, verify_g
from continuation import run_suffix, suffix_child
from paired_precision import paired_precision


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["build", "freeze", "g-build", "g-freeze", "g-generator", "output"]:
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--child-payload", type=Path)
    parser.add_argument("--child-payload-sha256")
    args = parser.parse_args()
    require(
        bool(args.child_payload) == bool(args.child_payload_sha256),
        "complete child input",
    )
    output = args.output.resolve()
    for protected in [
        Path(__file__).resolve().parent,
        args.build.resolve(),
        args.g_build.resolve(),
    ]:
        require(
            output != protected and protected not in output.parents,
            "output outside original artifacts",
        )
    args.output.mkdir(parents=True, exist_ok=False)
    return args


def main():
    args = arguments()
    started, cpu_started = time.perf_counter(), time.process_time()
    report = {
        "schema": "hepta.hia-diagonal-q24-check.v1",
        "status": "FAIL",
        "role": "fresh_process_suffix" if args.child_payload else "parent",
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "pid": os.getpid(),
        "python": sys.version,
        "python_executable": sys.executable,
        "platform": platform.platform(),
        "cases": [],
        "q24_native": None,
        "g_q12_native": None,
    }
    q24 = g = None
    try:
        cpu_limit = 20 if args.child_payload else 180
        memory_limit = (256 if args.child_payload else 512) * 1024**2
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_limit, cpu_limit))
        resource.setrlimit(resource.RLIMIT_AS, (memory_limit, memory_limit))
        report["limits"] = {
            "cpu_seconds": cpu_limit,
            "address_space_bytes": memory_limit,
        }
        require(
            platform.system() == "Linux" and platform.machine() == "x86_64", "target"
        )
        frozen = verify_source(args.freeze)
        library, library_sha, build_sha = verify_build(args, frozen)
        g_library = verify_g(args)
        report.update(
            freeze_sha256=sha(args.freeze),
            source_files=frozen["files"],
            dependencies=DEPENDENCIES,
            compiler_revision=REVISION,
            compiler_sha256=COMPILER_SHA,
            library_sha256=library_sha,
            build_result_sha256=build_sha,
        )
        q24 = Native(library, library_sha, args.output)
        if args.child_payload:
            report["cases"].append(
                suffix_child(
                    q24,
                    args.child_payload,
                    args.child_payload_sha256,
                    build_sha,
                    library_sha,
                    sha(args.freeze),
                )
            )
            require(
                q24.calls == q24.successes == 192
                and q24.coordinates == 1152
                and not q24.rejections
                and q24.modes == {"step": 192, "reset": 0},
                "complete child execution inventory",
            )
        else:
            report["cases"].extend(boundary_cases(q24))
            record, a, b, states, inputs_all = main_trajectory(q24)
            report["cases"].append(record)
            report["cases"].append(
                run_suffix(args, a, b, states, inputs_all, build_sha, library_sha)
            )
            report["cases"].extend(counterexamples(q24))
            report["cases"].append(rational_inputs(q24))
            report["cases"].append(resets(q24, a, b, states[-1]))
            invalid = list(invalid_cases())
            require(
                len(invalid) == len({row[0] for row in invalid}) == 70,
                "reject inventory",
            )
            for name, source, output, workspace in invalid:
                q24.call(name, source, output, workspace, reject=True)
            report["cases"].append({"case": "invalid_inputs", "cases": 70})
            g = Native(
                g_library, DEPENDENCIES["g_library_sha256"], args.output, Q, "G_Q12"
            )
            report["cases"].append(paired_precision(g, q24, args.output))
            require(
                q24.calls == 925
                and q24.successes == 855
                and q24.coordinates == 16080
                and len(q24.rejections) == 70
                and q24.modes == {"step": 849, "reset": 6},
                "complete parent Q24 execution inventory",
            )
            require(
                g.calls == g.successes == 256
                and g.coordinates == 1536
                and not g.rejections
                and g.modes == {"step": 256, "reset": 0},
                "only the new G paired trajectory executed",
            )
            report["native_call_inventory"] = {
                "q24_parent": 925,
                "q24_child": 192,
                "new_g_pair": 256,
                "total": 1373,
                "successful_coordinates": 18768,
                "rejections": 70,
                "original_g_suite_rerun": False,
            }
        require(verify_source(args.freeze) == frozen, "source freeze after execution")
        require(sha(library) == library_sha, "Q24 library after execution")
        require(
            sha(args.build / "BUILD_RESULT.json") == build_sha,
            "Q24 build record unchanged",
        )
        require(verify_g(args) == g_library, "G dependencies after execution")
        report["status"] = "PASS"
    except Exception:
        report["error"] = traceback.format_exc()
        raise
    finally:
        for name, native in [("q24_native", q24), ("g_q12_native", g)]:
            if native is not None:
                native.trace.close()
                report[name] = native.summary()
        report["wall_seconds"] = time.perf_counter() - started
        report["self_cpu_seconds"] = time.process_time() - cpu_started
        report["clock_scope"] = {
            "wall": "whole check including one child; not additive to nested child wall",
            "self_cpu": "current process only; child user/system separately retained",
            "native_elapsed": "each ctypes f0 span; excludes trace/packing/Fraction work",
            "paired_order": "fixed G then Q24; no equal-condition speed claim",
        }
        report["output_files"] = {
            str(path.relative_to(args.output)): sha(path)
            for path in sorted(args.output.rglob("*"))
            if path.is_file()
        }
        write(args.output / "CHECK_RESULT.json", report)
        print(
            json.dumps(
                {
                    "status": report["status"],
                    "role": report["role"],
                    "q24_native": report["q24_native"],
                    "g_q12_native": report["g_q12_native"],
                    "wall_seconds": report["wall_seconds"],
                    "self_cpu_seconds": report["self_cpu_seconds"],
                },
                sort_keys=True,
            ),
            flush=True,
        )


if __name__ == "__main__":
    main()
