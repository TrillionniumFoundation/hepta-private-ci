"""Exact shared-latent counterexample to replacing a conditional null by a marginal one.

Synthetic protocol control only. It does not contradict the ledger's stated
conditional-mean theorem and executes no model or native worker.
"""
import argparse
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    source = args.repo / "scripts/dev_clustered_usefulness.py"
    spec = importlib.util.spec_from_file_location("cluster_dependence_ledger", source)
    module = importlib.util.module_from_spec(spec)
    import sys
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    def measurement(member, sign):
        p, c = (1, 0) if sign == 1 else (0, 1)
        return module.Measurement(member, module.Interval(p, p), module.Interval(c, c),
                                  module.Interval(0, 0), module.Interval(0, 0))

    results = []
    with tempfile.TemporaryDirectory() as directory:
        for sign, grouped in ((1, False), (-1, False), (1, True), (-1, True)):
            label = f"sign-{sign}-grouped-{grouped}"
            ledger = module.MixtureEvidenceLedger.create(Path(directory) / (label + ".sqlite3"),
                                                         Fraction(1, 40))
            try:
                terms = module.MixtureTerms(digest("synthetic-parent"), digest("synthetic-candidate"),
                    digest("deliberately-dependent-declared-clusters"), digest("synthetic-loss-and-zero-cost"),
                    cost_weight=Fraction(0), minimum_clusters=20, maximum_clusters=20)
                trial = ledger.reserve(terms)
                members = tuple(digest(label + f"-member-{i}") for i in range(20))
                batches = (members,) if grouped else tuple((member,) for member in members)
                for i, batch in enumerate(batches):
                    cluster = digest(label + f"-cluster-{i}")
                    ledger.commit_cluster(trial, cluster, batch)
                    ledger.complete_cluster(trial, cluster,
                                            tuple(measurement(member, sign) for member in batch))
                observation = ledger.observation(trial)
                results.append(dict(shared_sign=sign,correctly_grouped=grouped,
                    displayed_members=20,observation=observation))
            finally:
                ledger.close()
    separated = [r for r in results if not r["correctly_grouped"]]
    marginal_crossing = sum((Fraction(1, 2) for r in separated
                             if r["observation"]["conditional_status"] == "crossed"), Fraction(0))
    assert marginal_crossing == Fraction(1, 2)
    assert all(r["observation"]["closed_clusters"] == 1
               and r["observation"]["conditional_status"] == "open"
               for r in results if r["correctly_grouped"])
    assert all(r["observation"]["settlement_authorized"] is False for r in results)
    report = dict(schema="chain-shared-latent-marginal-null-counterexample-v1",
        ledger_source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        design="One fair shared sign U; all 20 scores equal U. Every marginal mean is zero.",
        violated_premise="After the first score, conditional E[X_t|past]=U, not <=0 on U=+1.",
        marginal_null_crossing_probability=str(marginal_crossing),
        candidate_alpha="1/80",conditional_theorem_contradicted=False,
        global_risk_claim_established=False,model_calls=0,native_worker_calls=0,
        all_runs_are_synthetic=True,results=results)
    args.out.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k!="results"},sort_keys=True))


if __name__ == "__main__":
    main()
