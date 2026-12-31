"""Exact saved-scalar review only: no numerical model execution."""
import hashlib, json, math, sys, time, uuid
from datetime import datetime, timezone
from fractions import Fraction as F
from pathlib import Path

def upper(v):
    x, y = F(v["exact"]), v["upper"]
    assert math.isfinite(y) and F(y) >= x
    return x

def main():
    start, cpu = time.perf_counter(), time.process_time()
    sys.set_int_max_str_digits(0)
    base = Path(__file__).parent
    raw = (base/"SCIENCE_RESULTS.json").read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    assert sha == "48c3b531b77393a270edbf1df0acd2310c78406b69dbea4a0b6690d0ff7e88d8"
    d = json.loads(raw)
    summary_raw = (base/"CHECKPOINTS_36.json").read_bytes()
    summary = json.loads(summary_raw)
    assert d["source_commit"] == "d2c678e6e66b398bc44331cd86955f18296f04b5"
    assert d["status"] == "completed" and d["acceptance"] is True
    assert len(d["models"]) == 6 and len(d["cases"]) == 12
    for k in ("financial_calls","old_refractory_calls","monte_carlo_paths","new_optimization_calls"):
        assert d[k] == 0
    rows, traces, display_records, split_fail, total_win = [], 0, 0, 0, 0
    maxima = {"coarse":F(0),"fine":F(0)}
    diagnostics = {}
    for name,c in sorted(d["cases"].items()):
        model_name, initial = name.rsplit("_",1)
        m = d["models"][model_name]
        grid, dt = m["grid"], F(m["dt"])
        coarse = grid == "coarse"
        assert grid in ("coarse","fine") and c["initial"] == initial
        assert m["dimension"] == (41 if coarse else 77)
        assert dt == F(1,20 if coarse else 40)
        nmax, tolerance = (24 if coarse else 48), F(1,50 if coarse else 100)
        assert c["status"] == "completed" and c["accepted"]
        assert c["steps_completed"] == m["N"] == len(c["trace"]) == nmax
        assert m["matrix_integer_denominator"] == 2**48
        ep, er = F(m["epsilon_p_fraction"]), F(m["epsilon_r_fraction"])
        assert 0 <= ep <= F(m["epsilon_p_upper"]) and 0 <= er <= F(m["epsilon_r_upper"])
        previous, by_n = F(0), {}
        for n,t in enumerate(c["trace"],1):
            assert t["n"] == n and t["status"] == "completed"
            exact, fc, bc = F(t["exact_count"]), F(t["float_count"]), F(t["backward_count"])
            assert previous <= exact <= n
            previous = exact
            for v in t.values():
                if isinstance(v,dict) and "exact" in v and "upper" in v:
                    upper(v); display_records += 1
            ae, be = abs(fc-exact), abs(bc-exact)
            assert ae == upper(t["actual_count_error"])
            assert be == upper(t["backward_error"])
            assert abs(fc-bc) == upper(t["forward_backward_difference"])
            assert ae <= upper(t["analytic_count_error_bound"])
            assert be <= upper(t["backward_error_bound"])
            assert upper(t["mass_error"]) <= upper(t["actual_state_l1_error"]) <= upper(t["analytic_state_error_bound"])
            assert upper(t["forward_backward_difference_bound"]) == ae+upper(t["backward_error_bound"])
            assert abs(fc-bc) <= upper(t["forward_backward_difference_bound"])
            by_n[n] = t
            traces += 1
        assert len(c["checkpoints"]) == 3
        for p,tm in zip(c["checkpoints"],("1/5","3/5","6/5")):
            n, fc = p["n"], F(p["floating_count"])
            assert F(p["time"]) == n*dt == F(tm) and F(p["tolerance"]) == tolerance
            assert p["floating_count"] == by_n[n]["float_count"]
            assert p["stored_chain_exact_count"] == by_n[n]["exact_count"]
            exact = F(p["stored_chain_exact_count"])
            lo,hi = map(F,p["reference_interval"])
            dl,dh = map(F,p["total_defect_interval"])
            assert lo <= hi and dl <= dh
            names = ("cell_bound","tail_bound","matrix_reward_bound","actual_arithmetic_error",
                     "split_bound","total_defect_bound","selected_bound","reference_error_upper")
            b = {k:upper(p[k]) for k in names}
            display_records += len(names)
            assert all(v>=0 for v in b.values())
            assert b["actual_arithmetic_error"] == abs(fc-exact)
            assert b["matrix_reward_bound"] == n*er+F(n*(n-1),2)*ep
            assert b["split_bound"] == sum(b[k] for k in names[:4])
            assert b["total_defect_bound"] == max(abs(dl),abs(dh))+b["actual_arithmetic_error"]
            assert b["selected_bound"] == min(b["split_bound"],b["total_defect_bound"])
            assert b["reference_error_upper"] == max(abs(fc-lo),abs(fc-hi))
            enclosed, passed = b["reference_error_upper"] <= b["selected_bound"], b["selected_bound"] <= tolerance
            assert p["reference_enclosed"] is enclosed and p["strict_bound_pass"] is passed
            assert p["accepted"] is (enclosed and passed) and p["accepted"]
            split_fail += b["split_bound"] > tolerance
            total_win += b["total_defect_bound"] < b["split_bound"]
            maxima[grid] = max(maxima[grid],b["selected_bound"])
            diagnostics[(model_name.split("_")[0],initial,tm,grid)] = b["selected_bound"]
            row = {"case":name,"time":p["time"],"floating_count":p["floating_count"]}
            for display, saved in (("selected_bound_upper","selected_bound"),("split_bound_upper","split_bound"),
                ("cell_bound_upper","cell_bound"),("tail_bound_upper","tail_bound"),
                ("coefficient_bound_upper","matrix_reward_bound"),("arithmetic_upper","actual_arithmetic_error")):
                row[display] = p[saved]["upper"]
            rows.append(row)
    key = lambda r:(r["case"],F(r["time"]))
    assert sorted(rows,key=key) == sorted(summary["rows"],key=key)
    assert summary["all_original_gates_pass"] is True
    assert len(rows) == 36 and traces == 432 and split_fail == total_win == 36
    larger = []
    for mu in ("mu0","mu1","mu2"):
        for initial in ("fresh","mixed"):
            for tm in ("1/5","3/5","6/5"):
                a,b = (diagnostics[(mu,initial,tm,g)] for g in ("coarse","fine"))
                if b > a:
                    larger.append({"mu_key":mu,"initial":initial,"time":tm,"coarse":float(a),"fine":float(b)})
    result = {
        "schema":"hepta.hcsn.state-projection.root-stored-arithmetic.v1",
        "execution_id":str(uuid.uuid4()),"utc":datetime.now(timezone.utc).isoformat(),
        "source_commit":d["source_commit"],"input_science_sha256":sha,
        "input_summary_sha256":hashlib.sha256(summary_raw).hexdigest(),
        "review_source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "accepted":True,
        "checks":{"fixed_source_and_input_identity":True,"432_trace_scalar_identities":True,
                  "outward_scalar_displays":True,"36_exact_error_decompositions":True,
                  "36_original_gate_recomputations":True,"separate_summary_exact_match":True},
        "traces_reviewed":traces,"checkpoints_reviewed":len(rows),"exact_upper_records_reviewed":display_records,
        "split_bound_gate_failures":split_fail,"total_nodal_bound_selected":total_win,
        "max_selected_bound_exact":{k:str(v) for k,v in maxima.items()},
        "max_selected_bound_display":{k:float(v) for k,v in maxima.items()},
        "fine_bound_larger_than_coarse":larger,"new_gaussian_calls":0,"new_matrix_or_reference_builds":0,
        "new_markov_steps":0,"new_filter_calls":0,"new_optimization_calls":0,
        "independent_scope":"Saved scalar exact arithmetic only. No matrix, untruncated-reference, vector-state, or Gaussian-enclosure reconstruction.",
        "wall_seconds":time.perf_counter()-start,"cpu_seconds":time.process_time()-cpu}
    (base/"ROOT_STORED_ARITHMETIC_REVIEW.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result))
if __name__ == "__main__":
    main()
