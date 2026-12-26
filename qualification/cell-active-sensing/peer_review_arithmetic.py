"""Independent latent-state enumeration against the frozen formal ELF artifacts."""

import argparse
import ctypes
from fractions import Fraction as F
import gzip
import hashlib
import itertools
import json
import os
from pathlib import Path
import subprocess
import time

Q = 2**24
REJECT = -(2**63)
SOURCE_COMMIT = "4c787224a132021b9cfc37b9e62cea517f36ef39"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fraction(pair):
    return F(int(pair[0]), int(pair[1]))


def independent_decision(weights, error, cost):
    """Sum utility masses for every latent state, sensor result and action."""
    prior = [F(0), F(0)]
    conditional = [[F(0), F(0)], [F(0), F(0)]]
    for goal, mode in itertools.product((0, 1), repeat=2):
        probability = weights[2*goal+mode]
        for action in (0, 1):
            reward = int((goal == mode) == bool(action))
            prior[action] += probability*reward
            for signal in (0, 1):
                likelihood = 1-error if signal == mode else error
                conditional[signal][action] += probability*likelihood*reward
    return sum(max(row) for row in conditional)-max(prior)-cost


def product_weights(q, p):
    return ((1-q)*(1-p), (1-q)*p, q*(1-p), q*p)


def admitted(values, joint):
    if any(type(v) is not int or not -(2**63) <= v < 2**63 for v in values):
        raise ValueError("test attempted an unrepresentable C ABI input")
    if joint:
        return (all(0 <= v <= Q for v in values[:4]) and sum(values[:4]) == Q
                and 0 <= values[4] <= Q//2 and 0 <= values[5] <= Q)
    return (0 <= values[0] <= Q and 0 <= values[1] <= Q
            and 0 <= values[2] <= Q//2 and 0 <= values[3] <= Q)


def expected(values, joint):
    if not admitted(values, joint):
        return REJECT
    w = ([F(x, Q) for x in values[:4]] if joint else
         product_weights(F(values[0], Q), F(values[1], Q)))
    e, c = F(values[-2], Q), F(values[-1], Q)
    gross = independent_decision(w, e, F(0))
    return round(gross*Q)-values[-1]


def main(args):
    wall, cpu = time.perf_counter(), time.process_time()
    args.output.mkdir(parents=True, exist_ok=False)
    report = {"schema": "hepta.cell.independent-voi-peer-review.v1",
              "source_commit": SOURCE_COMMIT, "status": "STARTED",
              "checker_sha256": sha(Path(__file__).read_bytes()),
              "task_confirmation": False, "new_learning": False, "rsi": False}
    libraries, functions, source_reports = {}, {}, {}
    for joint, folder, filename, symbol in (
        (False, args.product, "voi.so", "cell_probe_value"),
        (True, args.joint, "joint_voi.so", "cell_joint_probe_value"),
    ):
        original = json.loads((folder/"REPORT.json").read_text())
        assert original["stage"] == "formal" and original["source_commit"] == SOURCE_COMMIT
        assert sha((folder/filename).read_bytes()) == original["native_identity"]["artifact_sha256"]
        for name, wanted in original["source_files"].items():
            relative = "qualification/cell-active-sensing/"+name
            frozen = subprocess.check_output(["git", "show", SOURCE_COMMIT+":"+relative],
                cwd=args.repo, env={**os.environ, "GIT_NO_LAZY_FETCH": "1"})
            assert sha(frozen) == wanted
            assert (folder/name).read_bytes() == frozen
            assert (args.repo/relative).read_bytes() == frozen
        libraries[joint] = ctypes.CDLL(str((folder/filename).resolve()))
        function = getattr(libraries[joint], symbol)
        function.argtypes = [ctypes.c_int64]*(6 if joint else 4)
        function.restype = ctypes.c_int64
        functions[joint] = function
        source_reports[joint] = original
    counters = {"product_formal": 0, "joint_formal": 0, "product_new_grid": 0,
                "joint_new_grid": 0, "odd_cost_half_ties": 0, "association_bounds": 0}
    records = []

    def check(values, joint, label):
        target = expected(values, joint)
        actual = int(functions[joint](*values))
        assert actual == target, (label, values, actual, target)
        records.append({"label": label, "joint": joint, "values": list(values),
                        "native": actual, "independent_expected": target})
        counters[label] += 1
        return actual

    for joint, folder in ((False, args.product), (True, args.joint)):
        corpus = gzip.decompress((folder/"CASES.jsonl.gz").read_bytes())
        assert sha(corpus) == source_reports[joint]["cases_sha256"]
        rows = [json.loads(row) for row in corpus.splitlines()]
        assert len(rows) == source_reports[joint]["records"]
        for row in rows:
            label = "joint_formal" if joint else "product_formal"
            if "values" in row:
                actual = check(row["values"], joint, label)
                assert row["native"] == [actual, actual]
            elif "represented" in row:
                actual = check(row["represented"], joint, label)
                assert actual == row["native"]
                if joint:
                    w = list(map(fraction, row["weights"]))
                    e, c = fraction(row["noise"]), fraction(row["cost"])
                else:
                    q, p, e, c = map(fraction, row["original"])
                    w = product_weights(q, p)
                exact = independent_decision(w, e, c)
                assert exact == fraction(row["exact_net"])
                bound = F(11 if joint else 5, 2*Q)
                assert abs(F(actual, Q)-exact) <= bound
            else:
                assert joint and row["label"] == "association-bound"
                q, p, e, c = [fraction(row[k]) for k in ("q", "p", "noise", "cost")]
                lo, hi = max(F(0), q+p-1), min(q, p)
                agreement_half = (q+p)/2-F(1, 4)
                candidates = [lo, hi, min(hi, max(lo, agreement_half))]
                values = [independent_decision((1-q-p+t, p-t, q-t, t), e, c)
                          for t in candidates]
                assert (min(values), max(values)) == (fraction(row["lower"]), fraction(row["upper"]))
                counters["association_bounds"] += 1
    costs = (0, Q//32, 3*Q//32, 5*Q//16, Q)
    for q, p, e, c in itertools.product(range(17), range(17), range(9), costs):
        check((q*Q//16, p*Q//16, e*Q//16, c), False, "product_new_grid")
    for a in range(17):
        for b in range(17-a):
            for c in range(17-a-b):
                weights = [a, b, c, 16-a-b-c]
                for e, cost in itertools.product((0, 1, 3, 7, 8), costs):
                    check(tuple(v*Q//16 for v in weights)+(e*Q//16, cost), True, "joint_new_grid")
    for offset in (1, 3, 5):
        check((Q//2+offset, Q//2, Q//4, 1), False, "odd_cost_half_ties")
    special = (Q//2+1, Q//2, Q//4, 1)
    signed_rounding = round(independent_decision(
        product_weights(F(special[0], Q), F(1, 2)), F(1, 4), F(1, Q))*Q)
    assert expected(special, False) == -1 and signed_rounding == 0
    output_corpus = ("\n".join(json.dumps(x, separators=(",", ":")) for x in records)+"\n").encode()
    (args.output/"CASES.jsonl.gz").write_bytes(gzip.compress(output_corpus, mtime=0))
    report.update(status="PASS_INDEPENDENT_LATENT_STATE_ENUMERATION", counters=counters,
        native_calls=len(records), arithmetic_mismatches=0, records_sha256=sha(output_corpus),
        original_product_report_sha256=sha((args.product/"REPORT.json").read_bytes()),
        original_joint_report_sha256=sha((args.joint/"REPORT.json").read_bytes()),
        product_artifact_sha256=source_reports[False]["native_identity"]["artifact_sha256"],
        joint_artifact_sha256=source_reports[True]["native_identity"]["artifact_sha256"],
        odd_cost_half_tie={"contract": -1, "round_signed_net": 0},
        wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu)
    (args.output/"REPORT.json").write_text(json.dumps(report, sort_keys=True, indent=2)+"\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "product", "joint", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    main(parser.parse_args())
