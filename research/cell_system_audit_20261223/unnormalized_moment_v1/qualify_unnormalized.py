"""Exact Fraction qualification under a source-frozen, bounded protocol."""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import shutil
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REFERENCES = HERE.parent
SOURCES = ("unnormalized_moment.py", "qualification_cases.py", "qualify_unnormalized.py",
           "PROTOCOL.json", "REFERENCE_PINS.json", "THEORY_ZH.md")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def identities():
    pins = json.loads((HERE / "REFERENCE_PINS.json").read_bytes())
    references = {}
    for name, expected in pins["files"].items():
        path = REFERENCES / name
        value = dict(bytes=path.stat().st_size, sha256=sha(path))
        if value != expected:
            raise ValueError("immutable reference identity changed: " + name)
        references[name] = value
    return dict(source_files={name: dict(bytes=(HERE / name).stat().st_size, sha256=sha(HERE / name))
                              for name in SOURCES}, reference_files=references)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    report = dict(schema="hepta.unnormalized-moment.qualification.v1", status="FAIL", cases=[], reference_runs=[],
                  started_unix_ns=time.time_ns(), python=sys.version, platform=platform.platform(), argv=sys.argv,
                  training_reads=0, D_reads=0, new_D_runs=0, scientific_E_runs=0, native_calls=0,
                  production_commits=0, training_updates=0,
                  scope="Exact finite reference equivalence only; no new task efficacy, native kernel, owner, general planning or runtime speedup claim")
    try:
        frozen = identities()
        report["identities_at_start"] = frozen
        with (args.output / "IDENTITIES_AT_START.json").open("x") as stream:
            json.dump(frozen, stream, indent=2)
            stream.write("\n")
        for name in SOURCES:
            target = args.output / "source_snapshot" / name
            target.parent.mkdir(exist_ok=True)
            shutil.copyfile(HERE / name, target)
        for name in frozen["reference_files"]:
            target = args.output / "reference_snapshot" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REFERENCES / name, target)
        shutil.copyfile(HERE / "PROTOCOL.json", args.output / "PROTOCOL_AT_START.json")
        protocol = json.loads((HERE / "PROTOCOL.json").read_bytes())
        prior = json.loads((REFERENCES / "moment_future_v1/QUALIFICATION_V1.json").read_bytes())
        sys.path.insert(0, str(ROOT))
        from research.cell_system_audit_20261223.unnormalized_moment_v1.qualification_cases import run
        for directory, module in (("finite_future_v1", "finite_future"), ("moment_future_v1", "moment_future"),
                                  ("moment_future_v1", "qualify_moment"),
                                  ("unnormalized_moment_v1", "unnormalized_moment"),
                                  ("unnormalized_moment_v1", "qualification_cases")):
            loaded = sys.modules[f"research.cell_system_audit_20261223.{directory}.{module}"]
            if Path(loaded.__file__).resolve() != (REFERENCES / directory / (module + ".py")).resolve():
                raise ValueError("reference imported from an unpinned location")
        run(protocol, prior, report)
        after = identities()
        if after != frozen:
            raise ValueError("source or reference changed during qualification")
        report.update(identities_at_finish=after, source_and_references_unchanged=True)
    except BaseException:
        report.update(status="FAIL", error=traceback.format_exc())
        raise
    finally:
        report.update(finished_unix_ns=time.time_ns(), wall_ns=time.perf_counter_ns() - wall,
                      process_cpu_ns=time.process_time_ns() - cpu)
        for name, value in (("QUALIFICATION.json", report), ("SUMMARY.json", {
                key: value for key, value in report.items() if key not in
                ("cases", "reference_runs", "argv", "identities_at_start", "identities_at_finish")})):
            with (args.output / name).open("x") as stream:
                json.dump(value, stream, indent=2, allow_nan=False)
                stream.write("\n")
        print(json.dumps({key: report[key] for key in ("status", "value_cases", "root_action_cost_checks",
                         "rejection_count", "wall_ns", "error") if key in report}))


if __name__ == "__main__":
    main()
