"""Run the published fixed q>=0 panel once in a fresh evidence directory."""

import argparse
import contextlib
import hashlib
import io
import json
import os
import re
import sys
import time
import traceback
import unittest
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def failure(error):
    return {
        "passed": False,
        "exception_type": type(error).__name__,
        "error": str(error),
        "traceback": traceback.format_exc(),
    }


def source_snapshot():
    path = HERE / "frozen_sources_v1.json"
    manifest = json.loads(path.read_text())
    actual = {}
    for name in manifest["files"]:
        source = (RESEARCH / name).resolve()
        if not source.is_relative_to(RESEARCH):
            raise ValueError("source manifest escapes the research directory")
        actual[name] = digest(source)
    return {
        "manifest_sha256": digest(path),
        "expected": manifest["files"],
        "actual": actual,
        "matches": actual == manifest["files"],
    }


class Tee:
    def __init__(self, terminal, log):
        self.terminal, self.log = terminal, log

    def write(self, text):
        self.terminal.write(text)
        self.log.write(text)
        self.flush()
        return len(text)

    def flush(self):
        self.terminal.flush()
        self.log.flush()


def unit_check():
    from moment_risk.test_moment_risk import MomentRiskTests

    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(MomentRiskTests)
    )
    return {
        "passed": result.wasSuccessful(),
        "tests_run": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors),
        "log": stream.getvalue(),
    }


def panel(protocol, stage):
    from moment_risk.interface_checks import (
        batch_check,
        cancellation_fault_check,
        configuration_check,
        rejection_check,
        stopped_check,
    )
    from moment_risk.qualification_checks import (
        affine_check,
        contact_check,
        detach_control,
        discount_check,
        forward_check,
        gradient_check,
        phi_check,
        refinement_check,
    )

    stage("units", "six_contract_tests", unit_check)
    stage("phi", "stable_phi", lambda: phi_check(protocol))
    reference = protocol["affine_reference"]
    for ai, a in enumerate(reference["drifts"]):
        for xi, x in enumerate(reference["margins"]):
            for qi, q in enumerate(reference["discounts"]):
                stage(
                    "affine",
                    f"a{ai}_x{xi}_q{qi}",
                    lambda a=a, x=x, q=q: affine_check(protocol, x, a, q),
                )
    forward_records = {}
    for case in protocol["cases"]:
        for qi, q in enumerate(protocol["discounts"]):
            for profile in protocol["profiles"]:
                record = stage(
                    "forward",
                    f"{case['name']}_q{qi}_{profile['name']}",
                    lambda case=case, q=q, profile=profile: forward_check(
                        protocol, case, q, profile
                    ),
                )
                forward_records[(case["name"], q, profile["name"])] = record
    for case in protocol["cases"]:
        for qi, q in enumerate(protocol["discounts"]):
            stage(
                "refinement",
                f"{case['name']}_q{qi}",
                lambda case=case, q=q: refinement_check(
                    protocol, case, q, forward_records
                ),
            )
        stage(
            "discount",
            case["name"],
            lambda case=case: discount_check(protocol, case, forward_records),
        )
    gradient_records = {}
    for case in protocol["cases"]:
        for qi, q in enumerate(protocol["discounts"]):
            gradient_records[(case["name"], q)] = stage(
                "gradient",
                f"{case['name']}_q{qi}",
                lambda case=case, q=q: gradient_check(protocol, case, q),
            )
    stage(
        "detach_control",
        "flat_q0",
        lambda: detach_control(protocol, gradient_records[("flat", 0.0)]),
    )
    for case in protocol["cases"]:
        for qi, q in enumerate(protocol["discounts"]):
            for profile in protocol["profiles"]:
                if profile["name"] in ("coarse", "fine"):
                    stage(
                        "contact",
                        f"{case['name']}_q{qi}_{profile['name']}",
                        lambda case=case, q=q, profile=profile: contact_check(
                            protocol, case, q, profile
                        ),
                    )
    for qi, q in enumerate(protocol["batch_interfaces"]["discounts"]):
        stage("batch", f"q{qi}", lambda q=q: batch_check(protocol, q))
        stage("stopped", f"q{qi}", lambda q=q: stopped_check(protocol, q))
    stage("rejection", "declared_domains", rejection_check)
    stage("configuration", "immutable_profile_contract", configuration_check)
    stage(
        "fault",
        "inflated_correction_weights",
        lambda: cancellation_fault_check(protocol),
    )
    coordinate_count = sum(
        record.get("coordinate_comparisons", 0) for record in gradient_records.values()
    )
    component_count = sum(
        record.get("component_comparisons", 0) for record in gradient_records.values()
    )
    stage(
        "coverage",
        "exact_fd_counts",
        lambda: {
            "passed": coordinate_count
            == protocol["physical_fd"]["coordinate_comparisons"]
            and component_count == protocol["physical_fd"]["component_comparisons"],
            "coordinate_comparisons": coordinate_count,
            "component_comparisons": component_count,
            "expected_coordinate_comparisons": protocol["physical_fd"][
                "coordinate_comparisons"
            ],
            "expected_component_comparisons": protocol["physical_fd"][
                "component_comparisons"
            ],
        },
    )


def execute_panel(output, records, environment, partial):
    if not sys.dont_write_bytecode:
        raise RuntimeError("run this frozen qualification with python -B")
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[name] = "1"
    if str(RESEARCH) not in sys.path:
        sys.path.insert(0, str(RESEARCH))
    import mpmath
    import numpy
    import scipy
    import torch
    from threadpoolctl import threadpool_info, threadpool_limits

    from moment_risk.qualification_checks import clean

    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    environment.update(
        {
            "python": sys.version,
            "numpy": numpy.__version__,
            "scipy": scipy.__version__,
            "torch": torch.__version__,
            "mpmath": mpmath.__version__,
            "logical_cpus": os.cpu_count(),
            "bytecode_disabled": sys.dont_write_bytecode,
            "torch_threads": torch.get_num_threads(),
            "performance_claim": False,
        }
    )
    protocol = json.loads((HERE / "protocol_v1.json").read_text())

    def stage(section, label, function):
        index = len(records)
        stage_clock = time.perf_counter()
        try:
            result = clean(function())
        except Exception as error:  # noqa: BLE001 - retain every scientific failure
            result = failure(error)
        record = {
            "index": index,
            "section": section,
            "label": label,
            "elapsed_seconds_descriptive_only": time.perf_counter() - stage_clock,
            **result,
        }
        path = output / f"stage_{index:03d}_{section}_{label}.json"
        write(path, record)
        partial.write(
            json.dumps(
                {
                    "index": index,
                    "section": section,
                    "label": label,
                    "passed": record["passed"],
                    "file": path.name,
                    "sha256": digest(path),
                },
                allow_nan=False,
            )
            + "\n"
        )
        partial.flush()
        records.append(record)
        print(
            f"{index:03d} {section}/{label}: {'PASS' if record['passed'] else 'FAIL'}",
            flush=True,
        )
        return record

    with threadpool_limits(limits=1):
        environment["threadpools"] = threadpool_info()
        panel(protocol, stage)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    if re.fullmatch(r"[0-9a-f]{40}", args.source_commit) is None:
        parser.error("source-commit must be the published 40-character commit")
    output = args.output_dir
    # Reserve before any scientific import; existing directories/files fail here.
    output.mkdir(parents=True, exist_ok=False)
    started, clock = datetime.now(UTC).isoformat(), time.perf_counter()
    write(
        output / "started.json",
        {
            "schema": "hepta.hcsn.moment-risk.run-start.v1",
            "source_commit": args.source_commit,
            "started_utc": started,
            "output_reserved": True,
            "scientific_import_attempted": False,
            "snapshot_scope": "These flags describe this reservation instant only.",
        },
    )
    records, errors, before, after, environment = [], [], None, None, {}
    with (
        (output / "console.log").open("x", encoding="utf-8") as log,
        (output / "partial.jsonl").open("x", encoding="utf-8") as partial,
        contextlib.redirect_stdout(Tee(sys.stdout, log)),
        contextlib.redirect_stderr(Tee(sys.stderr, log)),
    ):
        try:
            before = source_snapshot()
            if not before["matches"]:
                raise RuntimeError(
                    "source files differ from the published frozen manifest"
                )
            execute_panel(output, records, environment, partial)
        except Exception as error:  # noqa: BLE001 - preserve startup and orchestration failures
            errors.append(failure(error))
            print(
                f"Panel failure retained: {type(error).__name__}: {error}", flush=True
            )
        finally:
            try:
                after = source_snapshot()
            except Exception as error:  # noqa: BLE001 - final hashing must not erase summary
                errors.append({"phase": "final_source_snapshot", **failure(error)})
        unchanged = (
            before is not None
            and after is not None
            and before == after
            and before["matches"]
        )
        passed = (
            len(records) == 212
            and all(row["passed"] for row in records)
            and not errors
            and unchanged
        )
        summary = {
            "schema": "hepta.hcsn.moment-risk.qualification.v1",
            "source_commit": args.source_commit,
            "started_utc": started,
            "ended_utc": datetime.now(UTC).isoformat(),
            "elapsed_seconds_descriptive_only": time.perf_counter() - clock,
            "expected_stages": 212,
            "stages_completed": len(records),
            "stages_passed": sum(row["passed"] for row in records),
            "passed": passed,
            "source_unchanged": unchanged,
            "source_before": before,
            "source_after": after,
            "environment": environment,
            "errors": errors,
            "records": records,
            "claims": {
                "q_zero_qualification_is_new": True,
                "old_q_positive_panel_reused": False,
                "finite_grid_exact_C1": False,
                "uniform_global_probability_guarantee": False,
                "performance_advantage": False,
            },
        }
        write(output / "summary.json", summary)
        print(
            json.dumps(
                {
                    "passed": passed,
                    "stages_completed": len(records),
                    "stages_passed": summary["stages_passed"],
                    "source_unchanged": unchanged,
                }
            ),
            flush=True,
        )
    receipt = {
        "schema": "hepta.hcsn.moment-risk.exit-receipt.v1",
        "source_commit": args.source_commit,
        "exit_code": 0 if passed else 1,
        "summary_sha256": digest(output / "summary.json"),
        "console_sha256": digest(output / "console.log"),
        "partial_sha256": digest(output / "partial.jsonl"),
        "elapsed_seconds_descriptive_only": time.perf_counter() - clock,
    }
    write(output / "receipt.json", receipt)
    return receipt["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
