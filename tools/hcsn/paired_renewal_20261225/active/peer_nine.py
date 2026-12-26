"""Independently recompute M19 exact policy metrics and compare 52 native observations."""

from fractions import Fraction as F
from pathlib import Path
from hashlib import sha256, sha1
from collections import Counter
from peer_eight import PREFIX, get
import json

MAIN = "1ff179725961c5d5ddff85e402868ece00ecab0e"
T = "e6_saved_train_multitick_v1/"
H = "e6_train_terminal_hidden_diagnostic_v1/"
A = "native_norm159_v1/"


def verify():
    m = json.loads(get(MAIN, PREFIX + "MILESTONE_19_PUBLICATION.json"))
    assert not m["checkpoint_or_individual_TRAIN_arrays_included"]
    idx = {}
    for r in m["files"]:
        p = r["path"]
        assert p not in idx
        data = get(MAIN, PREFIX + p)
        assert r["bytes"] == len(data) and sha256(data).hexdigest() == r["sha256"]
        assert (
            sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
            == r["git_blob"]
        )
        idx[p] = data
    assert len(idx) == 101
    return idx


def utility(d):
    r = json.loads(d[T + "data_q1/POOLED_REPORT.json"])
    m = json.loads(d[T + "figures/METRICS_EXACT.json"])
    assert (
        r["abstract_world_indexed_policy_only"]
        and not r["parameter_realizability_verified"]
        and not r["production_eligible"]
    )

    def exact(x):
        return {k: F(v) for k, v in x.items()}

    a, b = map(exact, [r["baseline"], r["composite"]])
    for x, index in [(a, "E6"), (b, "All 7")]:
        assert x["tail_mass_strict"] <= F(1, 20) <= x["tail_mass_weak"]
        assert x["risk"] == x["eta"] + 20 * x["hinge"]
        assert all(x[k] == F(v) for k, v in m[index].items())
    for row in m.values():
        x = exact(row)
        assert x["J"] == x["mean"] - x["risk"] / 4 - x["calls"] / 100
    change = exact(r["actual_changes"])
    assert all(b[k] - a[k] == v for k, v in change.items())
    v = exact(r["vector_change"])
    assert v["calls"] == change["calls"] and v["mean"] == change["mean"]
    lower = v["mean"] - 5 * v["hinge"] - v["calls"] / 100
    assert (
        a["eta"] == F(r["fixed_eta"])
        and lower == F(r["J_lower"])
        and 0 < lower <= change["J"]
    )
    ticks = [F(m[f"t{i}"]["J"]) - a["J"] for i in range(7)]
    return dict(
        initial=float(a["J"]),
        final=float(b["J"]),
        gain={k: float(v) for k, v in change.items()},
        fixed_eta=float(lower),
        ticks=list(map(float, ticks)),
        naive=float(sum(ticks)),
        interaction=float(change["J"] - sum(ticks)),
    )


def diagnose(d):
    h = json.loads(d[H + "PUBLIC_RESULT.json"])["result"]
    x = h["diagnostic"]
    assert h["counts"]["worlds_completed"] == 128 and not any(
        h[k]
        for k in [
            "model_forwards",
            "TEST_reads",
            "fit_or_solver_calls",
            "parameter_writes",
        ]
    )
    assert (
        not x["shared147_solution_verified"]
        and not x["machine_head_verified"]
        and not x["newly_reached_support_checked"]
    )
    rows = x["ticks"]
    assert [v["tick"] for v in rows] == list(range(7))
    for row in rows:
        assert (
            row["Q_parent_terminal_targets"] + row["terminal_parent_switch_targets"]
            == row["terminal_winner_matches"] + row["terminal_winner_mismatches"]
        )
        assert (
            row["changed_rows"]
            == row["Q_targets"]
            + row["terminal_winner_matches"]
            + row["terminal_winner_mismatches"]
        )

    def field(k):
        return [r[k] for r in rows]

    assert sum(field("Q_targets")) == x["Q_target_rows"] == 91
    assert sum(field("changed_rows")) == x["changed_rows"] == 377
    assert sum(field("positive_rows")) == x["positive_rows"] == 1386
    assert sum(field("Q_halfspaces")) == 364
    mismatch = field("terminal_winner_mismatches")
    return dict(
        changed=x["changed_rows"],
        continuation=x["Q_target_rows"],
        terminal=x["terminal_target_rows"],
        conflicts=mismatch,
        sum_conflicts=sum(mismatch),
        halfspaces=sum(field("Q_halfspaces")),
        strict=sum(field("strict_halfspaces")),
        largest_edge_infimum=float(max(map(F, field("per_edge_max_infimum_norm2")))),
    )


def native(d):
    n = json.loads(d[A + "qualification_q1/RESULT.json"])
    assert (
        n["passed"]
        and not n["model_forwards"]
        and not n["backward"]
        and not n["live_model_mutated"]
    )
    assert n["native_top_level_calls"] == n["Core_top_level_cases"] == 52
    totals = {}
    identities = []
    for label, group in n["actual_batch_receipts"]["native_runs"].items():
        batch = group["normal"]
        info = batch["report"]
        assert (
            info["complete"] and info["completed_cases"] == info["measured_calls"] == 26
        )
        rows = []
        for j, (snapshot, q) in enumerate(
            zip(batch["buffer_snapshots"], info["observations"], strict=True)
        ):
            assert snapshot["case"] == j and snapshot["buffers"] == q["buffers"]
            assert (
                q["status"] == "returned"
                and not q["mismatch"]
                and len(q["values"]) == 1
            )
            rows.append((q["values"][0], q["buffers"]))
        statuses = Counter(str(x[0]) for x in rows)
        assert statuses == n["oracle_status_counts"]
        totals[label] = sum(int(x["elapsed_ns"]) for x in info["observations"])
        identities.append((info["artifact_sha256"], rows))
    assert len(identities) == 2 and identities[0] == identities[1]
    return dict(
        artifact=identities[0][0], same_input_cases=26, states=statuses, ns=totals
    )


if __name__ == "__main__":
    files = verify()
    print(
        json.dumps(
            dict(
                source=sha256(Path(__file__).read_bytes()).hexdigest(),
                main=MAIN,
                items=len(files),
                total=sum(map(len, files.values())),
                values=utility(files),
                head=diagnose(files),
                native=native(files),
            ),
            separators=(",", ":"),
            allow_nan=False,
        )
    )
