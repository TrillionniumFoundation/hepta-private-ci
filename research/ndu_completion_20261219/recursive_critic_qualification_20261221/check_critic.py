"""Fixed finite critic qualification. Authoring this file does not authorize execution."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
SOURCES = ("exact_math.py", "node_ledger.py", "other_cases.py", "check_critic.py",
           "INPUT_BINDINGS.json", "EXECUTION_PROTOCOL.md")
PLAN_SHA = "4bc51e4491bd992c679fb33905c7e7cc3f3a201063ff4d2a3101f5e2d27d2899"
REFERENCE_SHA = "cc70d23bcc9b64b73c345d439b0033abe397e30cc4c985ca77aac5acf7030c75"


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def identity(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def put(path, value):
    with path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def source_inventory():
    return {p.name: {"regular_file": p.is_file(), "symlink": p.is_symlink()}
            for p in sorted(HERE.iterdir())}


def observe(freeze, bindings):
    paths = {"source/" + n: HERE / n for n in SOURCES}
    paths["SOURCE_FREEZE.json"] = HERE / "SOURCE_FREEZE.json"
    paths.update({"input/" + p: HERE / p for p in bindings["files"]})
    paths["runtime/executable"] = Path(freeze["runtime"]["executable"]["path"]).resolve()
    paths.update({"runtime/" + p: Path(p) for p in freeze["runtime"]["files"]})
    result = {"source_inventory": source_inventory()}
    for name, path in paths.items():
        try:
            result[name] = identity(path)
        except Exception as exc:
            result[name] = {"unavailable": type(exc).__name__}
    return result


def verify(args, freeze, bindings, observed):
    need(freeze["schema"] == "hepta.ndu.recursive-critic-qualification.freeze.v1", "freeze_schema")
    need(set(freeze["sources"]) == set(SOURCES), "exact_source_inventory")
    expected_names = set(SOURCES) | {"SOURCE_FREEZE.json"}
    inventory = observed["source_inventory"]
    need(set(inventory) == expected_names, "exact_source_directory")
    need(all(v == {"regular_file": True, "symlink": False} for v in inventory.values()),
         "regular_nonlink_sources")
    need(not Path(__file__).is_symlink(), "nonlink_executed_source")
    need(sys.flags.isolated == 1, "isolated_mode")
    need(bindings["schema"] == "hepta.ndu.recursive-critic-qualification.inputs.v1", "bindings_schema")
    need(sys.implementation.name == "cpython" and tuple(sys.version_info[:3]) == (3, 14, 4),
         "fixed_cpython_3_14_4")
    need(sys.dont_write_bytecode and not sys.flags.optimize, "bytecode_off_assertions_on")
    need(Path(sys.executable).resolve() == Path(freeze["runtime"]["executable"]["path"]).resolve(),
         "actual_interpreter")
    need(freeze["runtime"]["version"] == "3.14.4" and bool(freeze["runtime"]["files"]), "runtime_closure")
    need(observed["SOURCE_FREEZE.json"]["sha256"] == args.freeze_sha256, "freeze_digest")
    for name, expected in freeze["sources"].items():
        need(observed["source/" + name] == expected, "source_identity:" + name)
    for name, expected in bindings["files"].items():
        need(observed["input/" + name] == expected, "input_identity:" + name)
    expected_python = {k: freeze["runtime"]["executable"][k] for k in ("bytes", "sha256")}
    need(observed["runtime/executable"] == expected_python, "python_identity")
    for path, expected in freeze["runtime"]["files"].items():
        need(observed["runtime/" + path] == expected, "runtime_identity:" + path)
    need(bindings["files"][bindings["plan"]]["sha256"] == PLAN_SHA, "fixed_plan")
    need(bindings["files"][bindings["reference"]]["sha256"] == REFERENCE_SHA, "fixed_reference")
    need(len(args.publication) == 40 and all(c in "0123456789abcdef" for c in args.publication),
         "publication_format")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--publication", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    source_parent = HERE.parent.resolve()
    need(output != source_parent and output not in source_parent.parents
         and source_parent not in output.parents, "output_source_overlap")
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    counts = dict(cases_started=0, cases_completed=0, named_checks=0, node_records=0,
                  direction_records=0, counterexample_records=0, update_records=0,
                  reference_started=0, reference_completed=0)
    groups, failures, io_failures = {}, [], []
    update_tally = dict(accepted_strict_positive=0, accepted_zero_step=0, rejected=0,
                        actual_negative_gain=0, positive_gain_rejected=0)
    before = after = freeze = bindings = None
    stream = (output / "records.jsonl").open("x", encoding="utf-8")

    def emit(record):
        try:
            stream.write(json.dumps(record, sort_keys=True, allow_nan=False) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        except Exception as exc:
            io_failures.append({"type": type(exc).__name__, "detail": str(exc)})
            raise

    try:
        freeze = json.loads((HERE / "SOURCE_FREEZE.json").read_text())
        bindings = json.loads((HERE / "INPUT_BINDINGS.json").read_text())
        before = observe(freeze, bindings)
        verify(args, freeze, bindings, before)
        plan = json.loads((HERE / bindings["plan"]).read_text())
        need(plan["totals"]["cases"] == 62 and plan["totals"]["named_math_assertions"] == 366,
             "plan_totals")
        need(all(name not in sys.modules for name in ("exact_math", "node_ledger", "other_cases")),
             "no_reused_science_modules")
        sys.path.insert(0, str(HERE))
        from exact_math import F, encode
        from node_ledger import ledger_case
        from other_cases import counterexample_cases, matrix_cases, update_cases
        spec = importlib.util.spec_from_file_location("frozen_critic_reference", HERE / bindings["reference"])
        reference = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(reference)
        emit({"kind": "begin", "scope": "finite Fraction arithmetic only", "identity": before})

        def checks(case, items):
            for item in items:
                counts["named_checks"] += 1
                emit(encode({"kind": "named_check", "case": case, **item}))
                need(item["passed"], "named_check:" + case + ":" + item["name"])

        for profile in ("affine", "entropic", "implicit"):
            for theta in (F(1, 4), F(1, 2), F(3, 4)):
                for delta in (F(1, 16), F(1, 8)):
                    case = "T_" + profile + "_" + str(theta) + "_" + str(delta)
                    counts["cases_started"] += 1
                    result = ledger_case(profile, theta, delta)
                    counts["reference_started"] += 1
                    old = reference.reference(profile, theta, F(1, 2))
                    counts["reference_completed"] += 1
                    equal = (result["root_witness"] == old["root_witness"]
                             and result["root_gradient"] == old["gradient"][0])
                    for node in result["nodes"]:
                        emit(encode({"kind": "node", "case": case, "profile": profile,
                                     "theta": theta, "delta": delta, **node}))
                        counts["node_records"] += 1
                    items = [{"name": "independent_root_reference", "passed": equal,
                              "evidence": {"old": old, "new_witness": result["root_witness"],
                                           "new_gradient": result["root_gradient"]}}]
                    items += [{"name": n, "passed": ok, "evidence": result["uniform"]}
                              for n, ok in result["checks"].items()]
                    checks(case, items)
                    counts["cases_completed"] += 1
        groups["T"] = counts["cases_completed"]
        for group, factory in (("H", matrix_cases), ("N", counterexample_cases), ("U", update_cases)):
            completed = 0
            for case in factory():
                counts["cases_started"] += 1
                for row in case["records"]:
                    emit(encode(row))
                    counts[row["kind"] + "_records"] += 1
                checks(case["id"], case["checks"])
                if group == "U":
                    data = case["data"]
                    update_tally["accepted_strict_positive"] += int(data["accepted"] and data["C11"] > 0)
                    update_tally["accepted_zero_step"] += int(data["accepted"] and data["step"] == 0)
                    update_tally["rejected"] += int(not data["accepted"])
                    update_tally["actual_negative_gain"] += int(data["actual_negative"])
                    update_tally["positive_gain_rejected"] += int(data["positive_but_rejected"])
                counts["cases_completed"] += 1
                completed += 1
            groups[group] = completed
        expected = dict(cases_started=62, cases_completed=62, named_checks=366, node_records=126,
                        direction_records=48, counterexample_records=4, update_records=31,
                        reference_started=18, reference_completed=18)
        need(counts == expected and groups == {"T": 18, "H": 9, "N": 4, "U": 31}, "observed_counts")
        need(update_tally == plan["groups"]["U"]["analytical_expected"], "all_negative_and_rejected_cases")
        emit({"kind": "structural_totals", "counts": counts, "groups": groups, "updates": update_tally})
    except BaseException as exc:
        failures.append({"type": type(exc).__name__, "detail": str(exc)})
    finally:
        if freeze is not None and bindings is not None:
            try:
                after = observe(freeze, bindings)
                if before is None or before != after:
                    failures.append({"type": "IdentityChanged", "detail": "source/input/runtime before_after"})
            except Exception as exc:
                failures.append({"type": type(exc).__name__, "detail": "after_identity:" + str(exc)})
        try:
            emit({"kind": "finished", "failures": failures, "counts": counts,
                  "identity_after": after, "io_failures": list(io_failures)})
        except Exception:
            pass
        try:
            stream.close()
        except Exception as exc:
            io_failures.append({"type": type(exc).__name__, "detail": str(exc)})
    passed = not failures and not io_failures
    result = {"schema": "hepta.ndu.recursive-critic-qualification.v1", "passed": passed,
              "intended_exit_code": 0 if passed else 1, "publication": args.publication,
              "source_freeze_sha256": args.freeze_sha256, "counts": counts, "groups": groups,
              "update_tally": update_tally,
              "failures": failures, "io_failures": io_failures, "identity_before": before,
              "identity_after": after, "main_wall_seconds": time.monotonic() - started,
              "model_calls": 0, "training_updates": 0, "native_calls": 0,
              "torch_calls": 0, "numpy_calls": 0, "new_data_rows": 0,
              "scope": "Deterministic finite fixtures; not learned critic coverage or an OS exit receipt."}
    put(output / "RESULT.json", result)
    members = {p.name: identity(p) for p in sorted(output.iterdir()) if p.is_file()}
    put(output / "MANIFEST.json", {"schema": "hepta.recursive-critic-output.v1", "files": members})
    print(json.dumps({"passed": passed, "counts": counts}, sort_keys=True), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
