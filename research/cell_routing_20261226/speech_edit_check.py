"""Check edit/test identities, geometry, controls and the analytic inverse envelope."""
from math import exp, isclose, sqrt
import json

from speech_check import HERE, need, read, summary, REPLAY, RESULT

PLAN = "e9406a9394d159348fd92e0f624f1ac400729374"
RECORD = "b9ba76fffdb4ab94e3d1e095df5463c5022b78a7f8e90ec871be051aeabff306"


def constants():
    eps, d = 1e-6, .525
    h = sqrt(128/(5+32*eps))
    lower = (.75/8*exp(-h/4))*(.25*d*d*exp(-1.5*d))
    lipschitz = 8*sqrt(1+32*eps)*32/(32-h*h)**1.5
    return dict(radius=h, min_slope=lower, inverse_rms_lipschitz=lipschitz,
                interval_coordinate_bound=lipschitz*sqrt(2)*h/2**36)


def verify():
    summary()
    s = read("speech_edit.json", RECORD)
    baseline = read("speech_trial.json", RESULT)
    need(s["base"] == REPLAY and s["previous"] == RESULT and s["plan"] == PLAN and
         not s["settlement"] and not s["real_user"] and s["samples"] == 180493, "scope")
    for k, v in s["sources"].items():
        read(k, v, True)
    rows = []
    for r, p in zip(s["rows"], baseline["rows"][:4], strict=True):
        need((r["seed"], r["order"], r["pair"]) == (p["seed"], p["order"], p["test"]["pair"]), "base")
        grid = r["grid"]
        need([x["steps"] for x in grid] == [50, 100] and
             r["chosen"] == min(grid, key=lambda x: x["validation"])["steps"], "selection")
        for item in grid:
            u = item["merge"]
            need(len(u["shard_counts"]) == 8 and min(u["shard_counts"]) > 0 and
                 sum(u["shard_counts"]) == p["budget"][str(item["steps"])]["full_frames"], "coverage")
            need(item["change"]["changed"] == 2212 and u["entries_per_shard"] == 2145 and
                 u["second_gap"] > 0 and 0 <= u["mean_diff"] < 1e-14, "merge")
            need(min(u["fit_ns"], item["state_ns"], item["change"]["elapsed_ns"],
                     item["solve"]["solve_ns"]) > 0, "clock")
        g = r["geometry"]
        need(64*g["complete"]+g["tail"] == s["samples"] and g["complete"] == 2791, "frames")
        need(g["clipped"] == g["direct_clipped"] == 0 and
             g["pythagoras"] < 1e-12 and g["floor_sse"] > g["excess_sse"] >= 0 and
             isclose(g["full_sse"], g["floor_sse"]+g["excess_sse"], rel_tol=1e-13), "geometry")
        need(isclose((g["full_sse"]+g["tail_sse"])/s["samples"], r["test"], rel_tol=1e-13), "mse")
        # The direct oracle is scored after a float32 round trip. Use the measured norm
        # to bound the change of squared distance, even on partial frames.
        ideal = g["floor_sse"]+g["direct_tail_sse"]
        q = g["direct_rounded_sse"]
        need(abs(r["direct"]*s["samples"]-ideal) <= 2*sqrt(ideal*q)+q+1e-12, "round trip")
        need(p["selected"]["pca"][0] == r["chosen"] and
             abs(p["test"]["pca"]-r["direct"]) <= 1e-11, "same prefix")
        solve = r["recovery"]
        need(solve["outside"] == solve["radial"] == 0 and
             solve["max_residual"] <= 2e-10 and r["max_abs_deletion"] < 1e-7, "inverse")
        cond = (max(a["merge"]["projection_diff"] for a in grid) <= 1e-9 and
                abs(r["test"]-r["direct"]) <= 1e-7 and
                r["test"] < min([r["controls"][k] for k in ("zero", "untreated", "swapped")]+[r["pair"]]))
        need(cond == r["passed"], "decision")
        rows.append(dict(seed=r["seed"], passed=cond, direct_delta=r["test"]-r["direct"],
                         reduction_over_pair=1-r["test"]/r["pair"],
                         complete_excess_per_sample=g["excess_sse"]/(64*g["complete"]),
                         test_ns=r["test_state_ns"]+solve["solve_ns"]+r["decode_ns"],
                         fit_twice_ns=sum(v["merge"]["fit_ns"]+v["change"]["elapsed_ns"] for v in grid)))
    need(s["passed"] == all(r["passed"] for r in rows), "all")
    return dict(plan=PLAN, result=RECORD, ideal_bounds=constants(), cases=rows, deployment=False)


if __name__ == "__main__":
    print(json.dumps(verify(), sort_keys=True, allow_nan=False, separators=(",", ":")))
