"""Exercise both frozen gates and all candidate bindings without reading new data."""

import argparse
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(args):
    sys.path.insert(0, str(args.evaluation_source))
    spec = importlib.util.spec_from_file_location("joint_evaluation", args.evaluation_source / "evaluate_joint.py")
    evaluator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(evaluator)
    records = []
    for seed in (1103, 2207, 3301):
        case = SimpleNamespace(**vars(args), seed=seed,
            candidate_dir=args.results_root / f"r3_seed{seed}/result",
            qualification_file=args.evaluation_source / f"qualification_seed{seed}_final/CANDIDATE_PATH_QUALIFICATION.json")
        context = evaluator.load_context(case)
        _, seal, train = evaluator.load_candidates(case, context)
        gate = evaluator.publication_gate(case, context, seal)
        r2 = SimpleNamespace(publication_record=args.publication_record,
            protocol=args.r2_source / "PROTOCOL.json", method=args.r2_method, seed=seed,
            candidate_file=args.results_root / f"r2_seed{seed}/result/CANDIDATES.json")
        context.r2.verify_publication(r2, context.protocol)
        closed = copy.deepcopy(gate)
        closed["git_objects_confirmed"] = False
        with tempfile.TemporaryDirectory(prefix="ndu_gate_negative_", dir=args.output.parent) as directory:
            path = Path(directory) / "CLOSED.json"
            path.write_text(json.dumps(closed))
            case.publication_record = path
            try:
                evaluator.publication_gate(case, context, seal)
            except ValueError:
                rejected = True
            else:
                raise AssertionError("Closed publication gate unexpectedly accepted")
        records.append({"seed": seed, "original_training_rows": len(train["id"]),
            "both_gates_accepted": True, "all_candidate_bindings_verified": True,
            "closed_gate_rejected": rejected, "r2_candidate_sha256": digest(r2.candidate_file),
            "r3_candidate_files": seal["candidate_files"]})
    result = {"schema": "hepta.ndu.publication-gate-qualification.v1", "passed": True,
        "new_evaluation_data_read": False, "publication_record_sha256": digest(args.publication_record),
        "verifier_source_sha256": digest(__file__), "cases": records,
        "scope": "Local integration of frozen gates, final coefficient/qualification identities and a closed-gate negative control. Immutable Git object readback is recorded separately."}
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"passed": True, "cases": len(records), "new_data_read": False}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for flag in ("input-root", "legacy-source", "r2-source", "r2-method", "joint-source",
                 "evaluation-source", "results-root", "publication-record", "output"):
        parser.add_argument("--" + flag, type=Path, required=True)
    run(parser.parse_args())
