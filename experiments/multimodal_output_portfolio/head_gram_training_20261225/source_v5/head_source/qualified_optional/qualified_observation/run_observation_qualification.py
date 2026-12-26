"""One fixed synthetic qualification, admitted before NumPy/model imports."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback
from observation_identity import environment, sources

ENTERED = time.monotonic()


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n"); stream.flush(); os.fsync(stream.fileno())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-manifest", required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    status, failure, ledger_list, store = "FAILED", None, [], None
    try:
        if len(args.source_commit) != 40 or any(c not in "0123456789abcdef" for c in args.source_commit):
            raise ValueError("An immutable published source commit is required")
        identity = sources(Path(__file__).resolve().parent, args.source_manifest)
        runtime = environment()
        limits = {"CPU": [85, 90], "AS": [2 << 30, 2 << 30],
                  "FSIZE": [4 << 20, 4 << 20], "NOFILE": [64, 64]}
        for name, bound in limits.items():
            resource.setrlimit(getattr(resource, "RLIMIT_"+name), tuple(bound))
        write_json(args.output/"ADMISSION.json", {"source_commit": args.source_commit,
            "source": identity, "environment": runtime, "limits": limits,
            "scope": "new synthetic NumPy full400 observation VJP only; no retained datasets"})
        from observation_store import Store
        from qualification_fixture import fixture
        import observation_qualification_contracts as contracts
        import observation_qualification_math as mathematics
        import observation_qualification_semantics as semantics
        import observation_retention_qualification as retention_qualification
        store = Store(args.output/"data")
        retention_cases = retention_qualification.check(store)
        store.event("before_fixture", synthetic=True, selection_and_evaluation_reads=0)
        fixed = fixture()
        refusals = contracts.before_graph(fixed, store, ledger_list)
        graph, objective, derivatives = mathematics.run(fixed, store, ledger_list)
        semantic = semantics.run(graph, objective, store, ledger_list)
        refusals += contracts.after_graph(graph, objective, store, ledger_list)
        totals = {"entered": {}, "completed": {}}
        for ledger in ledger_list:
            for side in totals:
                for kind, count in getattr(ledger, side).items():
                    totals[side][kind] = totals[side].get(kind, 0)+count
        expected = {"encoder": 37, "prior_law": 37, "initial_state": 37, "qvi_step": 1776,
            "channel_law": 37, "head": 74, "terminal": 78, "implicit": 76,
            "implicit_reverse": 12, "terminal_reverse": 16, "qvi_reverse": 21, "initial_reverse": 7}
        store.event("returned_final_counts", actual=totals, expected=expected)
        if totals["entered"] != expected or totals["completed"] != expected or len(refusals) != 16:
            raise AssertionError("The frozen complete operation/refusal matrix differs")
        result = {"passed": True, "source_commit": args.source_commit, "source_manifest": args.source_manifest,
            "counts": totals, "complete_forward_graphs": 37, "contexts_per_graph": 2,
            "physical_tick_examples": 3552, "reverse_tick_examples": 672,
            "gradient_blocks": 8, "trainable_parameter_coordinates": 847,
            "input_coordinates": "64 visible coordinates across two 64-coordinate masked input rows",
            "derivatives": derivatives, "semantics": semantic, "refusals": refusals,
            "storage_only_contracts": retention_cases,
            "values": {"ndu": objective.ndu_value, "external_ce": objective.external_value},
            "scientific_wall_seconds": time.monotonic()-ENTERED,
            "training_updates": 0, "validation_or_selection_reads": 0, "native_or_hia_calls": 0}
        store.finish("RESULT.json", result)
        status = "PASSED"
    except BaseException as error:
        failure = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
                   "ledgers": [{"entered": x.entered, "completed": x.completed,
                                "return_retention_failures": x.return_retention_failures} for x in ledger_list]}
        write_json(args.output/"FAILURE.json", failure)
        traceback.print_exc()
    finally:
        if store is not None:
            store.close()
        write_json(args.output/"PROCESS.json", {"status": status, "failure_type": None if failure is None else failure["type"],
            "wall_seconds": time.monotonic()-ENTERED, "usage": list(resource.getrusage(resource.RUSAGE_SELF))})
        files = {str(p.relative_to(args.output)): {"bytes": p.stat().st_size,
                 "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                 for p in sorted(args.output.rglob("*")) if p.is_file()}
        write_json(args.output/"FILE_MANIFEST.json", {"files": files})
    return 0 if status == "PASSED" else 1


if __name__ == "__main__":
    sys.exit(main())
