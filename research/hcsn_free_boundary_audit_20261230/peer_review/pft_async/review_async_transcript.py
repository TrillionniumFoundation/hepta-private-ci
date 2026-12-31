"""Independently verify saved asynchronous HCSN arithmetic, without a graph call."""
from fractions import Fraction as F
from pathlib import Path
import datetime
import hashlib
import json
import sys
import time

BASE = Path(__file__).resolve().parent
SOURCE_COMMIT = "2da669945b4c58f18825242166d84dc0fb23ea94"
EXPECTED = {
    "CORE_TRAJECTORY.json": "c06cab8bd9b0c4be1bdaa74f984ead2a74cce267e57deb212498c8b328837d4c",
    "DESIGN.json": "1c80b68c78dfb54f61999145d2a0f0b5628d274101d30935ad8e0c5f316e8ff7",
    "TARGETS_ORIGINAL.json": "eea5e5c13e87d747af4d698e2242011da357cd2526b4afdca002fbd4bf34e405",
}
def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode()
def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()
def fraction(pair):
    if not (type(pair) is list and len(pair) == 2 and all(type(x) is str for x in pair)):
        raise ValueError("noncanonical rational shape")
    value = F(int(pair[0]), int(pair[1]))
    if [str(value.numerator), str(value.denominator)] != pair:
        raise ValueError("noncanonical rational")
    return value
def vector(value):
    return tuple(fraction(x) for x in value)
def intervals(value):
    result = tuple(tuple(fraction(x) for x in pair) for pair in value)
    if any(len(pair) != 2 or pair[0] > pair[1] for pair in result):
        raise ValueError("invalid interval")
    return result
def residual(row, target, values):
    # Signed interval linear image, evaluated afresh from all seven observations.
    low = high = F(0)
    for a, y, (left, right) in zip(row, target, values):
        p, q = a * (y - left), a * (y - right)
        low += min(p, q)
        high += max(p, q)
    return low, high
def maximum(pairs):
    return max(abs(value) for pair in pairs for value in pair)
def display(value):
    return {"fraction": [str(value.numerator), str(value.denominator)],
            "float_for_display": float(value)}
def check(ok, label):
    if not ok:
        raise ValueError(label)

def main():
    started = time.perf_counter()
    cpu = time.process_time()
    identities = {}
    data = {}
    for name in ("CORE_TRAJECTORY.json", "HCSN_PUBLIC_RESULTS.json", "DESIGN.json", "TARGETS_ORIGINAL.json"):
        raw = (BASE / name).read_bytes()
        identities[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        if name in EXPECTED:
            check(identities[name]["sha256"] == EXPECTED[name], "frozen input identity: " + name)
        data[name] = json.loads(raw)
    t = data["CORE_TRAJECTORY.json"]
    public = data["HCSN_PUBLIC_RESULTS.json"]
    design = data["DESIGN.json"]
    targets = data["TARGETS_ORIGINAL.json"]
    profile = t["profile"]
    A = tuple(tuple(F(x) for x in row) for row in design["preconditioner"])
    y = tuple(F(x) for x in next(x for x in targets["targets"] if x["name"] == "clean_d2")["target"])
    check(A == tuple(vector(row) for row in profile["matrix"]), "all 49 original coefficients")
    check(all(a != 0 for row in A for a in row) and len(A) == 7 and all(len(row) == 7 for row in A),
          "complete seven by seven matrix")
    check(y == vector(profile["target"]), "original clean_d2 target")
    q, rho, eps = F(3, 10), F(1, 100000), F(1, 10**14)
    check((fraction(profile["q"]), fraction(profile["rho"]), fraction(profile["epsilon"])) ==
          (q, rho, eps), "fixed mathematical budgets")
    check(profile["B"] == 7 and profile["tau"] == 6 and profile["grid_bits"] == 48,
          "fixed schedule bounds")
    check(digest(profile) == t["context"], "source and profile context")
    check(public["source_freeze_sha256"] ==
          "f2cdc7492e20a7627d72f1293be1a7c1ce4432ae105ac556abe95bb039dc2523",
          "source freeze")
    check(public["source_unchanged"] and public["goal_success"] and public["core_status"] == "target_reached",
          "public terminal status")
    check(public["artifacts"]["CORE_TRAJECTORY.json"] == identities["CORE_TRAJECTORY.json"],
          "public transcript binding")
    groups = ["frozen source, all 49 coefficients, target and context"]
    history = tuple(vector(row) for row in t["history"])
    check(len(history) == 27 and history[0] == (F(0),) * 7, "27 stored states")
    check(all(len(row) == 7 and all(abs(x) <= rho and (x * 2**48).denominator == 1 for x in row)
              for row in history), "every state belongs to the dyadic parameter box")
    observations = t["observations"]
    check(len(observations) == 29, "29 complete observations")
    observed = []
    total_reply_bytes = 0
    for index, ob in enumerate(observations):
        check(ob["index"] == index and ob["status"] == "completed", "observation index and terminal")
        x = vector(ob["input"])
        check(len(x) == 7 and all(abs(a) <= rho for a in x), "observation input box")
        check(ob["input_digest"] == digest(ob["input"]), "observation input digest")
        values = intervals(ob["intervals"])
        check(len(values) == 7, "seven intervals at each input")
        packet = json.loads(ob["reply_utf8"])
        check(canonical(packet).decode() == ob["reply_utf8"] and
              len(ob["reply_utf8"].encode()) == ob["reply_bytes"], "reply bytes")
        check(packet["context"] == t["context"] and packet["input_digest"] == ob["input_digest"] and
              packet["observation_index"] == index, "reply context and input identity")
        check([v["observation"] for v in packet["intervals"]] == list(range(7)) and
              intervals([v["bounds"] for v in packet["intervals"]]) == values, "reply all intervals")
        observed.append(values)
        total_reply_bytes += ob["reply_bytes"]
    groups.append("all 27 states and 29 complete interval replies")
    centered = tuple(residual(row, y, observed[0]) for row in A)
    center_bound = maximum(centered)
    check(vector(observations[0]["input"]) == history[0] and
          observations[0]["purpose"] == "center_admission", "center identity")
    check(centered == intervals(t["center_admission"]["transformed_intervals"]) and
          center_bound == fraction(t["center_admission"]["upper"]) and
          center_bound <= F(5, 10**6), "center self-map admission")
    groups.append("exact center self-map admission")
    used = {0}
    max_error = F(0)
    total_query_bytes = total_commit_bytes = 0
    for k, event in enumerate(t["events"]):
        owner = k % 7
        stamps = [max(0, k - ((k + j) % 7)) for j in range(7)]
        mixed = tuple(history[stamps[j]][j] for j in range(7))
        check(event["event"] == k and event["owner"] == owner and event["stamps"] == stamps and
              event["status"] == "committed", "event fixed schedule")
        check(vector(event["input"]) == mixed, "mixed stale coordinates")
        index = event["observation_index"]
        check(index not in used, "observation used only once")
        used.add(index)
        check(vector(observations[index]["input"]) == mixed and
              observations[index]["purpose"] == "coordinate_" + str(k), "same mixed point for all observations")
        low, high = residual(A[owner], y, observed[index])
        Ti = (mixed[owner] + low, mixed[owner] + high)
        check(intervals([event["T_interval"]])[0] == Ti, "stale identity term and complete residual")
        midpoint = (Ti[0] + Ti[1]) / 2
        stored = fraction(event["stored"])
        check(fraction(event["midpoint"]) == midpoint and
              stored == F(round(midpoint * 2**48), 2**48), "nearest even dyadic rounding")
        error = max(abs(stored - endpoint) for endpoint in Ti)
        check(error == fraction(event["total_error_upper"]) and error <= eps, "whole interval error gate")
        max_error = max(max_error, error)
        after = list(history[k])
        after[owner] = stored
        check(tuple(after) == history[k+1], "only the owned coordinate changed")
        check(event["before_digest"] == digest(t["history"][k]) and
              event["after_digest"] == digest(t["history"][k+1]), "commit state digests")
        query = json.loads(event["query_utf8"])
        check(canonical(query).decode() == event["query_utf8"] and
              len(event["query_utf8"].encode()) == event["query_bytes"], "query encoding")
        check(query["context"] == t["context"] and query["event"] == k and query["owner"] == owner,
              "query context")
        check(len(query["reads"]) == 7 and
              all(r["coordinate"] == j and r["state_index"] == stamps[j] and
                  fraction(r["value"]) == mixed[j] for j, r in enumerate(query["reads"])),
              "complete coherent stale query")
        commit = json.loads(event["commit_utf8"])
        check(canonical(commit).decode() == event["commit_utf8"] and
              len(event["commit_utf8"].encode()) == event["commit_bytes"], "commit encoding")
        check(commit["context"] == t["context"] and commit["event"] == k and commit["owner"] == owner and
              fraction(commit["stored"]) == stored and
              commit["before_digest"] == event["before_digest"] and
              commit["after_digest"] == event["after_digest"], "commit contents")
        total_query_bytes += event["query_bytes"]
        total_commit_bytes += event["commit_bytes"]
    check(len(t["events"]) == 26, "26 event updates")
    check(all({t["events"][k+j]["owner"] for j in range(7)} == set(range(7)) for k in range(20)),
          "every seven committed events cover all owners")
    groups.append("all 26 stale updates, intervals, rounding, unchanged coordinates and messages")
    prior = F(1, 140000)
    bounds = []
    check(len(t["diagnostics"]) == 2, "two fixed diagnostic epochs")
    for epoch, diag in enumerate(t["diagnostics"], start=1):
        committed = 13 * epoch
        prior = q * prior + eps
        check(diag["epoch"] == epoch and diag["committed"] == committed and
              vector(diag["state"]) == history[committed], "epoch state")
        index = diag["observation_index"]
        check(index not in used, "diagnostic observation distinct")
        used.add(index)
        check(vector(observations[index]["input"]) == history[committed] and
              observations[index]["purpose"] == "epoch_diagnostic_" + str(epoch), "diagnostic input")
        transformed = tuple(residual(row, y, observed[index]) for row in A)
        resid = maximum(transformed)
        posterior = resid / (1-q)
        raw = tuple((lo-target, hi-target) for target, (lo, hi) in zip(y, observed[index]))
        check(transformed == intervals(diag["transformed_intervals"]) and
              raw == intervals(diag["raw_observation_residuals"]) and
              fraction(diag["transformed_residual_upper"]) == resid, "complete seven residuals")
        check(fraction(diag["posterior_root_distance_upper"]) == posterior and
              fraction(diag["apriori_root_distance_upper"]) == prior and
              diag["root_tolerance_met"] == (posterior <= F(1, 10**10)), "prior and posterior error bounds")
        bounds.append({"committed": committed, "posterior": display(posterior), "prior": display(prior),
                       "passes": posterior <= F(1, 10**10)})
    check(used == set(range(29)) and not bounds[0]["passes"] and bounds[1]["passes"], "all observations and first checked success")
    check(vector(t["final_state"]) == history[-1] and t["root_tolerance_met"] and t["status"] == "target_reached",
          "final state and stop")
    check(public["final_bounds"] == {k: v for k,v in t["diagnostics"][-1].items()
                                    if k not in ("observation_index", "state")}, "public final bound agrees")
    groups.append("both exact termination diagnostics, including failed first epoch")
    initial = t["initial_distribution"]
    raw_initial = canonical({"context": t["context"], "profile": profile})
    check(initial["per_recipient_bytes"] == len(raw_initial) and initial["recipients"] == 7 and
          initial["total_bytes"] == 7 * len(raw_initial) and
          initial["sha256"] == hashlib.sha256(raw_initial).hexdigest(), "initial logical encoding")
    total = initial["total_bytes"] + total_query_bytes + total_reply_bytes + total_commit_bytes
    check(total == t["logical_encoded_bytes"] == public["logical_encoded_bytes"] == 171103,
          "logical encoded bytes including source-context distribution")
    check(t["counts"]["query_bytes"] == total_query_bytes and
          t["counts"]["reply_bytes"] == total_reply_bytes and t["counts"]["commit_bytes"] == total_commit_bytes,
          "component byte counters")
    check(t["physical_workers"] == public["physical_workers"] == 1 and
          t["logical_owners"] == public["logical_owners"] == 7 and
          not t["physical_network_measured"] and not public["physical_network_measured"],
          "physical versus logical scope")
    groups.append("logical byte accounting and single-process scope")
    output = {
        "schema": "hepta.hcsn.async.root-arithmetic-review.v1",
        "source_commit": SOURCE_COMMIT,
        "utc_completed": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "input_identities": identities,
        "passed_groups": groups, "passed_group_count": len(groups), "all_passed": True,
        "events_checked": 26, "stored_states_checked": 27, "observations_checked": 29,
        "intervals_checked": 203, "independent_physical_graph_calls": 0,
        "new_solver_calls": 0, "new_cloud_runs": 0, "numeric_library_imports": 0,
        "maximum_coordinate_error": display(max_error),
        "center_admission_upper": display(center_bound), "epoch_bounds": bounds,
        "logical_encoded_bytes": total,
        "physical_network_measured": False,
        "assumptions": [
            "Saved function intervals enclose the original graph; this review does not reevaluate them.",
            "Historical whole-box q bound and the declared mpmath displayed-bound guard are accepted conditionally.",
            "Only clean_d2 in the fixed seven-coordinate box is covered."
        ],
        "wall_seconds": time.perf_counter() - started,
        "cpu_seconds": time.process_time() - cpu,
    }
    (BASE / "ROOT_ASYNC_ARITHMETIC_REVIEW.json").write_text(json.dumps(output, indent=2) + "\n")
    print(json.dumps({k: output[k] for k in ("all_passed", "passed_group_count", "events_checked", "stored_states_checked", "observations_checked", "intervals_checked", "logical_encoded_bytes", "independent_physical_graph_calls", "new_solver_calls", "new_cloud_runs", "wall_seconds", "cpu_seconds", "source_sha256")}))
if __name__ == "__main__":
    main()
