"""Read-only audit of saved discounted-tail results; no planner imports/calls."""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter, defaultdict
import gzip, hashlib, io, json, tarfile

ROOT = Path(__file__).resolve().parent
COLLECTED = ROOT / "collected"
RETAINED = ROOT / "retained"
SCIENCE = ROOT.parent / "cell-latest/research/cell_system_audit_20261223/discounted_tail_v1"

def require(condition, message):
    if not condition:
        raise ValueError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def load(path):
    return json.loads(path.read_bytes())

archive = (COLLECTED / "CLOUD_OUTPUTS.tar.gz").read_bytes()
require(len(archive) == 211397 and sha(archive) ==
        "e72700cdbef342b0d863cf62f02a9487e19dc86efd7deb7c9e9b51c7c11fda79", "original archive")
cloud_manifest = load(COLLECTED / "CLOUD_MANIFEST.json")
members = {}
with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tf:
    for item in tf:
        require(item.isfile() and not Path(item.name).is_absolute()
                and ".." not in Path(item.name).parts and item.name not in members, "tar member")
        raw = tf.extractfile(item).read()
        identity = {"bytes": len(raw), "sha256": sha(raw)}
        require(identity == cloud_manifest["files"][item.name], "cloud file " + item.name)
        require(raw == (RETAINED / item.name).read_bytes(), "retained copy " + item.name)
        members[item.name] = identity
require(set(members) == set(cloud_manifest["files"]), "complete archive inventory")

qualification = RETAINED / "capture/qualification"
result = load(qualification / "RESULT.json")
cloud = load(COLLECTED / "CLOUD_EXECUTION.json")
require(result["status"] == cloud["status"] == "PASS" and cloud["returncode"] == 0, "execution status")
require(cloud["request_id"] == "cell-fcf2-discounted-tail-20261223-v1", "original execution label")
require(result["completed_counts"] == cloud["completed_counts"], "recorded counts")
for pair in (("SOURCE_AT_START.json", "SOURCE_AT_END.json"),
             ("REFERENCES_AT_START.json", "REFERENCES_AT_END.json")):
    require((qualification / pair[0]).read_bytes() == (qualification / pair[1]).read_bytes(),
            "frozen before/after identity")
for name, item in load(qualification / "SOURCE_AT_START.json").items():
    raw = (SCIENCE / name).read_bytes()
    require({"bytes": len(raw), "sha256": sha(raw)} == item, "local frozen source " + name)
for name, item in load(qualification / "REFERENCES_AT_START.json").items():
    raw = (SCIENCE.parent / name).read_bytes()
    require({"bytes": len(raw), "sha256": sha(raw)} == item, "local frozen reference " + name)
require((SCIENCE / "SOURCE_MANIFEST_V1.json").read_bytes() ==
        (qualification / "SOURCE_MANIFEST_AT_START.json").read_bytes(), "frozen manifest")

with gzip.open(qualification / "CASE_RECORDS.jsonl.gz", "rt") as stream:
    rows = [json.loads(line) for line in stream]
expected = {"oracle": 48, "prefix": 2160, "epsilon": 432, "zero": 36,
            "storage": 12, "boundary": 1, "telescope": 48, "rejection": 15}
counts = Counter(row["kind"] for row in rows)
require(dict(counts) == expected and len(rows) == 2752, "raw row counts")
oracles = {}
for row in rows:
    if row["kind"] != "oracle":
        continue
    key = (row["fixture"], row["cost"], row["discount"])
    require(key not in oracles, "unique oracle")
    value = row["result"]
    require(value["states"] == (2, 3, 2, 4)[row["fixture"]], "oracle finite state count")
    require(value["stationary_policies"] == 3 ** value["states"], "oracle policy count")
    costs = tuple(map(F, value["costs"]))
    require(len(costs) == 3 and value["action"] == min(range(3), key=lambda i: costs[i]),
            "saved oracle action")
    oracles[key] = costs
require(sum(row["result"]["stationary_policies"] for row in rows if row["kind"] == "oracle")
        == 1512, "saved stationary policies")

status = Counter()
status_by_gamma = defaultdict(Counter)
bounds_checked = actual_actions = exact_actions = epsilon_actions = nonzero_regrets = 0
maximum_actual = F(0)
maximum_normalized_width = F(0)
largest_example = None
prefix_groups = defaultdict(list)
mass_groups = defaultdict(list)
horizon_groups = defaultdict(list)
def group_key(row, omitted):
    p = {k: v for k, v in row["params"].items() if k not in omitted}
    return json.dumps([row["fixture"], p], sort_keys=True)

for row in rows:
    if row["kind"] not in ("prefix", "epsilon", "zero", "storage", "boundary"):
        continue
    p, value = row["params"], row["result"]
    status[value["status"]] += 1
    status_by_gamma[p["discount"]][value["status"]] += 1
    w, gamma, cost = map(F, (p["root_mass"], p["discount"], p["cost"]))
    h = p["future_steps"]
    lo, hi = tuple(map(F, value["lower"])), tuple(map(F, value["upper"]))
    counters = dict(value["counters"])
    require(counters["total_work_units"] == counters["finite_work_units"] +
            counters["adapter_work_units"] <= p["max_work"], "shared work accounting")
    require(counters["post_used_units"] <= counters["post_reserved_units"] == 40,
            "completion work reservation")
    require(counters["peak_checked_scalar_bits"] <= 4096, "checked scalar bits")
    expected_context = [p["model"], p["belief"], p["memory"], p["payload"], h,
                        p["discount"], p["cost"], p["root_mass"]]
    require(value["semantic_context"] == expected_context, "full semantic context")
    if not w:
        require(value["status"] == "formal_zero" and not value["positive_mass"]
                and value["action"] == value["candidate"] == 0
                and lo == hi == (F(0),) * 3 and value["normalized_regret_upper"] is None
                and value["repeated_regret_upper"] is None, "formal zero behavior")
        continue
    cap, minimum = F(4, 5) + cost, 2 * cost / 5
    series = sum((gamma ** j for j in range(h + 1)), F(0))
    tail_lo, tail_hi = w * gamma ** (h + 1) * minimum / (1 - gamma), w * gamma ** (h + 1) * cap / (1 - gamma)
    require(F(value["tail_lower"]) == tail_lo and F(value["tail_upper"]) == tail_hi, "saved tails")
    finite = value["finite"]
    require(lo == tuple(max(F(x), w * minimum * series) + tail_lo for x in finite["lower"])
            and hi == tuple(F(x) + tail_hi for x in finite["upper"]), "saved interval composition")
    truth = oracles[(row["fixture"], p["cost"], p["discount"])]
    require(all(lo[i] <= w * truth[i] <= hi[i] for i in range(3)), "infinite cost containment")
    bounds_checked += 3
    candidate = min(range(3), key=lambda i: hi[i])
    gap = hi[candidate] - min(lo)
    require(value["candidate"] == candidate and F(value["candidate_gap_upper"]) == gap, "candidate/gap")
    exact = all(hi[candidate] < lo[i] if i < candidate else hi[candidate] <= lo[i]
                for i in range(3) if i != candidate)
    require(value["positive_mass"], "positive mass flag")
    norm = F(value["normalized_regret_upper"])
    require(F(value["repeated_regret_upper"]) == norm / (1 - gamma), "conditional repeated bound")
    if exact:
        require(value["status"] == "exact_action" and value["action"] == candidate
                and norm == 0 and truth[candidate] == min(truth), "exact action")
        exact_actions += 1
    else:
        require(norm == gap / w, "normalized diagnostic gap")
        if value["status"] == "epsilon_action":
            require(value["action"] == candidate and F(p["epsilon"]) > 0
                    and norm <= F(p["epsilon"]), "epsilon action")
            epsilon_actions += 1
        else:
            require(value["status"] == "unresolved" and value["action"] is None, "unresolved has no action")
    if value["action"] is not None:
        actual_actions += 1
        actual = truth[value["action"]] - min(truth)
        require(F(0) <= actual <= norm, "saved selected regret")
        nonzero_regrets += actual > 0
        if actual > maximum_actual:
            maximum_actual = actual
            largest_example = row
    maximum_normalized_width = max(maximum_normalized_width, max((hi[i] - lo[i]) / w for i in range(3)))
    if row["kind"] == "prefix":
        prefix_groups[group_key(row, {"max_expansions"})].append(row)
        mass_groups[group_key(row, {"root_mass"})].append(row)
        if p["max_expansions"] == 13:
            horizon_groups[group_key(row, {"future_steps"})].append(row)

comparisons = Counter()
for group in prefix_groups.values():
    group.sort(key=lambda row: row["params"]["max_expansions"])
    for before, after in zip(group, group[1:]):
        require(all(F(a) >= F(b) for a, b in zip(after["result"]["lower"], before["result"]["lower"])), "prefix lower")
        require(all(F(a) <= F(b) for a, b in zip(after["result"]["upper"], before["result"]["upper"])), "prefix upper")
        comparisons["prefix"] += 1
for group in mass_groups.values():
    group.sort(key=lambda row: F(row["params"]["root_mass"]), reverse=True)
    for before, after in zip(group, group[1:]):
        wb, wa = F(before["params"]["root_mass"]), F(after["params"]["root_mass"])
        for field in ("lower", "upper"):
            require(tuple(F(x) / wb for x in before["result"][field]) ==
                    tuple(F(x) / wa for x in after["result"][field]), "raw mass scaling")
        require(before["result"]["status"] == after["result"]["status"], "mass status")
        comparisons["mass"] += 1
for group in horizon_groups.values():
    group.sort(key=lambda row: row["params"]["future_steps"])
    for before, after in zip(group, group[1:]):
        require(all(F(a) >= F(b) for a, b in zip(after["result"]["lower"], before["result"]["lower"])), "horizon lower")
        require(all(F(a) <= F(b) for a, b in zip(after["result"]["upper"], before["result"]["upper"])), "horizon upper")
        comparisons["horizon"] += 1
require(dict(comparisons) == {"prefix": 1728, "mass": 1440, "horizon": 288}, "comparison counts")
require(bounds_checked == 7815, "cost containment count")
for row in rows:
    if row["kind"] == "telescope":
        gamma, cost = F(row["discount"]), F(row["cost"])
        require(F(row["terminal_discount"]) == gamma ** row["length"], "terminal discount")
        require(F(row["accumulated"]) + gamma ** row["length"] * F(row["optimal"]) -
                F(row["optimal"]) == F(row["residual_sum"]), "saved telescope identity")
        require(F(row["recurring_regret"]) == (2 * cost / 5) / (1 - gamma), "saved repeated example")
    elif row["kind"] == "rejection":
        require("result" not in row and row["type"] in ("ValueError", "BudgetExceeded"), "rejection no result")

report = {"schema": "hepta.discounted-tail.collection-check.v1", "status": "PASS",
          "archive_bytes": len(archive), "archive_sha256": sha(archive), "archive_members": len(members),
          "frozen_scientific_sources": 6, "frozen_references": 8, "raw_records": len(rows),
          "raw_counts": dict(counts), "status_counts": dict(status),
          "status_by_discount": {k: dict(v) for k, v in status_by_gamma.items()},
          "cost_containments": bounds_checked, "read_only_comparisons": dict(comparisons),
          "actual_actions": actual_actions, "exact_actions": exact_actions,
          "epsilon_actions": epsilon_actions, "positive_actual_regret_actions": nonzero_regrets,
          "maximum_saved_actual_regret": str(maximum_actual),
          "maximum_saved_normalized_interval_width": str(maximum_normalized_width),
          "largest_saved_regret_example": largest_example,
          "scientific_executions": 0, "planner_imports": 0, "native_calls": 0,
          "limits": "Rechecks retained bytes/algebra. Does not repeat planner/oracle evaluation or establish real-task model validity."}
out = ROOT / "COLLECTION_CHECK_V1.json"
require(not out.exists(), "create-only collection check")
out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
print(json.dumps({k: v for k, v in report.items() if k != "largest_saved_regret_example"}, ensure_ascii=False))
