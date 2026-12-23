"""Read retained artifacts only; never import or execute scientific helpers."""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter, defaultdict
import gzip
import hashlib
import json

HERE = Path(__file__).resolve().parent
BASE = HERE / "collected"
RAW = BASE / "raw"
SCIENCE = RAW / "payload/project/research/cell_system_audit_20261223"
QUAL = RAW / "capture/qualification"

def read(path):
    return json.loads(path.read_text())

def check(path, spec):
    b = path.read_bytes()
    assert len(b) == spec["bytes"], path
    assert hashlib.sha256(b).hexdigest() == spec["sha256"], path

manifest = read(BASE / "CLOUD_MANIFEST.json")
check(BASE / "CLOUD_OUTPUTS.tar.gz", manifest["archive"])
for path, spec in manifest["files"].items():
    check(RAW / path, spec)
assert set(manifest["files"]) == {str(p.relative_to(RAW)) for p in RAW.rglob("*") if p.is_file()}
frozen = read(HERE / "SOURCE_MANIFEST_V2.json")
assert read(QUAL / "SOURCE_MANIFEST_AT_START.json") == frozen["source_files"]
assert read(QUAL / "SOURCE_AT_END.json") == frozen["source_files"]
assert read(QUAL / "REFERENCES_AT_START.json") == frozen["reference_files"]
assert read(QUAL / "REFERENCES_AT_END.json") == frozen["reference_files"]
for path, spec in frozen["source_files"].items():
    check(SCIENCE / "hold_policy_tail_v1" / path, spec)
for path, spec in frozen["reference_files"].items():
    check(SCIENCE / path, spec)
assert read(QUAL / "PROTOCOL_AT_START.json") == read(SCIENCE / "hold_policy_tail_v1/PROTOCOL.json")
result = read(QUAL / "RESULT.json")
cloud = read(BASE / "CLOUD_EXECUTION.json")
assert cloud["status"] == result["status"] == "PASS"
assert cloud["completed_counts"] == result["counts"]
assert cloud["returncode"] == 0 and cloud["source_and_references_unchanged"]
check(QUAL / "CASE_RECORDS.jsonl.gz", result["records"])
rows = [json.loads(line) for line in gzip.open(QUAL / "CASE_RECORDS.jsonl.gz", "rt")]
assert [r["sequence"] for r in rows] == list(range(3261))
expected = {"adapter":2748, "hold_evaluation":312, "hold_oracle":90, "optimum_oracle":48,
            "rejection":37, "equal_budget_pair":20, "hold_variant_pair":6}
assert dict(Counter(r["kind"] for r in rows)) == expected
hold_oracles, optimum = {}, {}
for row in rows:
    if row["kind"] in ("hold_oracle", "optimum_oracle"):
        key = (row["fixture"], F(row["discount"]), F(row["cost"]))
        data = row["result"]
        target = hold_oracles if row["kind"] == "hold_oracle" else optimum
        if key in target:
            assert data == target[key]
        target[key] = data

checks, statuses, equal_budget = Counter(), Counter(), Counter()
by_gamma, regrets = defaultdict(Counter), []
strict_upper_improvements = 0
def check_hold(actual, oracle, mass, discount):
    assert list(map(F, actual["costs"])) == [F(v)*mass for v in oracle["costs"]]
    values = {str(r["tag"]): list(map(F, r["values"])) for r in actual["occupancy"]}
    # Literal reachable-state references omit declared unreachable tags. The
    # moment result must retain those tags with exactly seven zero scalars.
    assert set(oracle["occupancy"]) <= set(values)
    for tag, v in values.items():
        assert v == [F(x)*mass for x in oracle["occupancy"].get(tag, ["0"]*7)]
        checks["retained_hold_moment_equalities"] += len(v)
    assert sum(v[0] for v in values.values()) == mass/(1-discount)
    checks["retained_hold_cost_equalities"] += 3

# The published status/work counters include the 12 returned HOLD calls in
# equal-budget pairs, whereas adapter_calls counts only the 2748 grid rows.
inspection_rows = rows + [dict(kind="adapter", fixture=row["fixture"],
                              params=row["params"], result=attempt["result"])
                         for row in rows if row["kind"] == "equal_budget_pair"
                         for attempt in row["attempts"]
                         if attempt["implementation"] == "hold" and attempt["outcome"] == "returned"]
for row in inspection_rows:
    kind = row["kind"]
    if kind == "hold_evaluation":
        p, r = row["params"], row["result"]
        w, g = F(p["root_mass"]), F(p["discount"])
        check_hold(r, hold_oracles[(row["fixture"], g, F(p["cost"]))], w, g)
        assert dict(r["counters"])["work_units"] <= p["max_work"]
    elif kind == "hold_variant_pair":
        a, b = row["original"], row["transformed"]
        assert a["costs"] == b["costs"] and a["occupancy"] == b["occupancy"]
    elif kind == "adapter":
        p, r = row["params"], row["result"]
        w, g = F(p["root_mass"]), F(p["discount"])
        o = optimum[(row["fixture"], g, F(p["cost"]))]
        check_hold(r["hold"], o["hold"], w, g)
        lo, up = list(map(F, r["lower"])), list(map(F, r["upper"]))
        gu, hu = list(map(F, r["generic"]["upper"])), list(map(F, r["hold"]["costs"]))
        actual = [F(x)*w for x in o["costs"]]
        assert r["lower"] == r["generic"]["lower"]
        assert up == [min(a,b) for a,b in zip(gu,hu)]
        assert all(a <= v <= b for a,v,b in zip(lo,actual,up))
        strict_upper_improvements += sum(a<b for a,b in zip(up,gu))
        checks["retained_action_interval_containments"] += 3
        c = dict(r["counters"])
        assert c["total_work_units"] == c["generic_work_units"]+c["hold_work_units"]+c["post_work_units"]
        assert c["total_work_units"] <= p["max_work"]
        assert c["generic_budget"] == p["max_work"]-64-c["hold_work_units"]
        assert c["post_work_units"] in (0,18,21)
        statuses[r["status"]] += 1
        by_gamma[str(g)][r["status"]] += 1
        if not w:
            assert r["status"] == "formal_zero" and not r["positive_mass"]
            assert lo == up == [0,0,0]
            assert r["normalized_regret_upper"] is None and r["repeated_regret_upper"] is None
            continue
        candidate = min(range(3), key=lambda i:(up[i],i))
        gap = max(F(0),up[candidate]-min(lo))
        assert r["candidate"] == candidate and F(r["candidate_gap_upper"]) == gap
        exact = all(up[candidate]<lo[j] if j<candidate else up[candidate]<=lo[j]
                    for j in range(3) if j != candidate)
        # Dominance can establish a zero regret before the selected interval's
        # own width closes. Epsilon zero requests exact ordered action only.
        regret_bound = F(0) if exact else gap/w
        assert F(r["normalized_regret_upper"]) == regret_bound
        assert F(r["repeated_regret_upper"]) == regret_bound/(1-g)
        expected_status = "exact_action" if exact else "epsilon_action" if F(p["epsilon"])>0 and gap<=F(p["epsilon"])*w else "unresolved"
        assert r["status"] == expected_status
        if r["action"] is not None:
            assert r["action"] == candidate
            regret = (actual[candidate]-min(actual))/w
            assert regret <= gap/w
            if exact:
                assert candidate == o["action"]
            regrets.append(regret)
        else:
            assert expected_status == "unresolved"
    elif kind == "equal_budget_pair":
        assert len(row["attempts"]) == 2
        for attempt in row["attempts"]:
            equal_budget[(attempt["implementation"],attempt["outcome"])] += 1
            assert attempt["outcome"] in ("returned","BudgetExceeded")
            if attempt["outcome"] == "BudgetExceeded":
                assert attempt["exception_type"] == "BudgetExceeded" and "result" not in attempt
    elif kind == "rejection":
        assert row["exception_type"] in ("ValueError","BudgetExceeded") and "result" not in row

assert statuses == Counter({"exact_action":1194,"epsilon_action":51,"unresolved":1371,"formal_zero":144})
assert sum(r["result"]["stationary_policies"] for r in rows if r["kind"]=="optimum_oracle") == 1512
assert result["progress"]["active"] is None
for key in ("native_calls","new_D_E_reads","new_training","owner_calls","optimize"):
    assert result[key] == 0
completed = read(HERE/"COMPUTE_COMPLETED.json")["collect"]
assert completed["ok"] and completed["result"]["state"] == "COLLECTED"
assert completed["result"]["receipts"]["release"]["phase"] == "released"
summary = {"schema":"hepta.hold-policy-tail.root-collection-check.v1","status":"PASS",
           "scope":"retained bytes and exact rational comparisons; no solver imports or re-execution",
           "manifest_files":len(manifest["files"]),"rows":len(rows),"kind_counts":expected,
           "derived_checks":dict(checks),"adapter_statuses":dict(statuses),
           "adapter_status_scope":"2748 grid calls plus 12 returned equal-budget HOLD calls",
           "adapter_grid_statuses":dict(Counter(r["result"]["status"] for r in rows if r["kind"]=="adapter")),
           "by_discount":{k:dict(v) for k,v in by_gamma.items()},
           "strictly_tightened_action_upper_bounds":strict_upper_improvements,
           "returned_positive_cases":len(regrets),"max_actual_returned_regret":str(max(regrets)),
           "equal_budget_outcomes":[{"implementation":k[0],"outcome":k[1],"count":v} for k,v in equal_budget.items()],
           "source_and_references_identical":True,"cloud_released":True,"new_native_calls":0,
           "new_reference_or_candidate_runs":0,
           "scientific_result_sha256":hashlib.sha256((QUAL/"RESULT.json").read_bytes()).hexdigest()}
(HERE/"ROOT_COLLECTION_CHECK.json").write_text(json.dumps(summary,indent=2)+"\n")
print(json.dumps(summary,indent=2))
