"""One fixed qualification; complete source/environment admission before import."""
import time
ENTERED = time.monotonic()
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import traceback
from optional_identity import environment, sources


def write(path, value):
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
    status, failure, ledgers, store = "FAILED", None, [], None
    try:
        if len(args.source_commit) != 40 or any(c not in "0123456789abcdef" for c in args.source_commit):
            raise ValueError("An immutable published source commit is required")
        identity = sources(Path(__file__).resolve().parent, args.source_manifest)
        runtime = environment()
        limits = {"CPU": [85, 90], "AS": [2 << 30, 2 << 30],
                  "FSIZE": [4 << 20, 4 << 20], "NOFILE": [64, 64]}
        for name, bound in limits.items():
            resource.setrlimit(getattr(resource, "RLIMIT_"+name), tuple(bound))
        write(args.output/"ADMISSION.json", {"source_commit": args.source_commit, "source": identity,
            "environment": runtime, "limits": limits, "private_inputs": 0,
            "scope": "new optional-query synthetic graph only; no old qualification replay"})
        import optional_dependencies
        from observation_store import Store
        from optional_fixture import fixture
        import optional_qualification_contracts as contracts
        import optional_qualification_math as mathematics
        import optional_qualification_semantics as semantics
        import optional_qualification_cancellation as cancellation
        store = Store(args.output/"data")
        store.event("before_fixture", model_data_reads=0, selection_evaluation_reads=0)
        fixed = fixture()
        refusals = contracts.before(fixed, store, ledgers)
        graph, evaluated, gradients, differences = mathematics.run(fixed, store, ledgers)
        semantic = semantics.run(fixed, graph, evaluated, store, ledgers)
        cancel = cancellation.run(graph, evaluated, store, ledgers)
        refusals += contracts.after(graph, evaluated, store, ledgers)
        counts = {"entered": {}, "completed": {}}
        for ledger in ledgers:
            for side in counts:
                for kind, value in getattr(ledger, side).items():
                    counts[side][kind] = counts[side].get(kind, 0)+value
        expected = {"encoder": 30, "prior_law": 30, "initial_state": 30, "qvi_step": 1408,
            "gate": 29, "channel_law": 29, "head": 88, "terminal": 93, "implicit": 61,
            "implicit_reverse": 2, "terminal_reverse": 30, "qvi_reverse": 28, "initial_reverse": 10}
        store.event("returned_final_counts_before_assert", counts=counts, expected=expected)
        if (counts["entered"] != expected or counts["completed"] != expected
                or len(refusals) != 18 or len(differences["comparisons"]) != 28
                or len(differences["omissions"]) != 6):
            raise AssertionError("The fixed new qualification matrix differs")
        result = {"passed": True, "source_commit": args.source_commit, "source_manifest": args.source_manifest,
            "counts": counts, "new_complete_graphs": 29, "new_static_parent_prefixes": 1,
            "contexts_per_graph": 2, "forward_tick_examples": 2816, "reverse_tick_examples": 896,
            "trainable_storage_coordinates": 863, "parameter_blocks": 10,
            "differences": differences, "semantics": semantic, "cancellation": cancel,
            "refusals": refusals, "gate_values": {"ndu": evaluated.policy("gate").ndu_value,
                "external_ce": evaluated.policy("gate").external_value},
            "actual_abstract_enumeration_work": 2*(29*57+19),
            "reverse_and_offline_scorer_work_included_only_in_call_ledger": True,
            "training_updates": 0, "selection_evaluation_reads": 0, "native_hia_calls": 0,
            "old_37_graph_replays": 0, "scientific_wall_seconds": time.monotonic()-ENTERED}
        store.finish("RESULT.json", result)
        status = "PASSED"
    except BaseException as error:
        failure = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
            "ledgers": [{"entered": x.entered, "completed": x.completed,
                "return_retention_failures": x.return_retention_failures} for x in ledgers]}
        write(args.output/"FAILURE.json", failure)
        traceback.print_exc()
    finally:
        if store is not None:
            store.close()
        write(args.output/"PROCESS.json", {"status": status, "failure_type": None if failure is None else failure["type"],
            "wall_seconds": time.monotonic()-ENTERED, "usage": list(resource.getrusage(resource.RUSAGE_SELF))})
        files = {str(path.relative_to(args.output)): {"bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
            for path in sorted(args.output.rglob("*")) if path.is_file()}
        write(args.output/"FILE_MANIFEST.json", {"files": files})
    return 0 if status == "PASSED" else 1


if __name__ == "__main__":
    sys.exit(main())

