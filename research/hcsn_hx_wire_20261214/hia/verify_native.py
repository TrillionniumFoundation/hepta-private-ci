"""Recheck the retained HIA native case outputs against independent arithmetic."""
from hashlib import sha256
import json

from gate import Q, RADIX, ROOT, core, encode, reference, workload


def read(name):
    return json.loads((ROOT / name).read_bytes())


def verify():
    receipts = read("operator_receipts.json")
    ops = {op["tag"]: op for op in receipts["operations"]}
    for name, tag, expected in (("passage_pair.core.json", "source", core()),
                                ("workload.json", "workload", workload())):
        data = (ROOT / name).read_bytes()
        if data != encode(expected) or sha256(data).hexdigest() != ops[tag]["sha256"]:
            raise ValueError(f"unexpected {tag} identity")
    for filename, tag in (("objective.json", "objective"), ("cost_policy.json", "cost")):
        if sha256((ROOT / filename).read_bytes()).hexdigest() != ops[tag]["sha256"]:
            raise ValueError(f"unexpected {tag} content")
    for tag, claim in (("admission", "core_admission"), ("encoding", "encoding_check")):
        if not any(c["claim"] == claim and c["status"] == "proved" for c in ops[tag]["checks"]):
            raise ValueError(f"missing {claim}")
    ev = ops["evaluate"]
    if not all(ev[k] for k in ("planned_workload_complete", "report_complete",
                               "termination_confirmed")) or ev["adopted"]:
        raise ValueError("unexpected evaluation status")
    data = (ROOT / "measurement.json").read_bytes()
    if sha256(data).hexdigest() != receipts["native_runs_extract_sha256"]:
        raise ValueError("measurement content hash mismatch")
    raw = json.loads(data)
    if raw["source_measurement_sha256"] != ev["measurements_sha256"]:
        raise ValueError("unexpected measurement provenance")
    provenance = receipts["measurement_at_collection"]
    if (provenance["sha256_recomputed"] != raw["source_measurement_sha256"]
            or sum(provenance["page_sizes"]) != provenance["bytes"]
            or not all(provenance[k] for k in ("native_runs_match", "workload_and_context_match",
                                               "all_arguments_match", "same_artifact"))):
        raise ValueError("inconsistent collection summary")
    cases = workload()["cases"]
    summary = {}
    for side in ("baseline", "candidate"):
        report = raw["native_runs"][side]["normal"]["report"]
        rows = report["observations"]
        if (not report["complete"] or report["planned_cases"] != len(cases)
                or report["completed_cases"] != len(cases) or len(rows) != len(cases)
                or report["artifact_sha256"] != ops["emit"]["native_artifact_sha256"]):
            raise ValueError(f"unexpected {side} measurement")
        for i, (case, row) in enumerate(zip(cases, rows, strict=True)):
            z = case["arguments"][0]
            if (row["status"] != "returned" or row["mismatch"]
                    or row["values"] != [reference(z)]):
                raise ValueError(f"unexpected {side} return {i}")
            v, d = divmod(row["values"][0], RADIX)
            q = min(Q, max(0, z))
            if abs(v * Q - (Q**2 - (Q-q)**2))*2 >= Q or d != 2*(Q-q):
                raise ValueError(f"bad decoded {side} pair {i}")
        summary[side] = len(rows)
    return dict(exact_native_cases=summary, unique_inputs=len(cases),
                native_artifact=ops["emit"]["native_artifact_sha256"],
                measurement_sha256=ev["measurements_sha256"])


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
