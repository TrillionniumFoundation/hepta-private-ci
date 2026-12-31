"""Read retained replay states and static F32 weights; no actors or new samples."""
import argparse
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
from pathlib import Path

import numpy as np


PLAN_SHA = "b6baba7689663cd051704b99c1439c797d82f6ef93c01cb618588082535f58e7"
WEIGHTS_SHA = "b4439dd4cbd682358ca20cc799e58259cf57402f86ce5ec093e192a81559fb9e"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def run(replay, selection, weights, output):
    result_raw = (replay / "RESULT.json").read_bytes()
    result = json.loads(result_raw)
    assert result["status"] == "completed" and result["plan_sha256"] == PLAN_SHA
    assert sha((selection / "PLAN.json").read_bytes()) == PLAN_SHA
    assert sha((replay / "TRACE.jsonl.gz").read_bytes()) == result["trace_sha256"]
    with gzip.open(replay / "TRACE.jsonl.gz", "rt") as stream:
        traces = [json.loads(line) for line in stream]
    assert len(traces) == 644
    series = {}
    for row in traces:
        key = (row["family"],row["pair"],row["mirror"])
        series.setdefault(key,[]).append(row)
    cases = []
    for terminal in result["selected_cases"]:
        key = (terminal["family"],terminal["pair"],terminal["mirror"])
        states = series[key]
        assert [s["cursor"] for s in states] == list(range(terminal["cursor"]+1))
        assert states[-1]["complete_log_state"] == terminal["complete_log_state"]
        b = terminal["base_hypotheses"]
        row = {k:terminal[k] for k in ("family","pair","mirror","label","cursor",
            "input_sha256","branch_scores","gate","weighted_signed_mass","score",
            "retained_scores","cumulative_nll","base_correct","renewal_branch_correct",
            "candidate_correct","opposition_crossing_R_weight",
            "renewal_expected_p","renewal_expected_reset_probability")}
        row["base_expected_p"] = sum(v["p"]*v["posterior_mass"] for v in b)
        row["base_expected_h"] = sum(v["h"]*v["posterior_mass"] for v in b)
        row["renewal_clock_mass_r_at_most_1_over_32"] = sum(terminal["renewal_clock_posterior"][5:])
        row["nll_gain_vs_base"] = terminal["cumulative_nll"]["base"]-terminal["cumulative_nll"]["renewal"]
        row["last_16_observations"] = terminal["observations"][-16:]
        row["observed_plus_minus_sum_last16"] = sum(1 if x=="+" else -1 for x in row["last_16_observations"])
        row["phase_nll"] = []
        boundaries = (0,128,256) if terminal["family"]=="regime_static_to_markov" else (0,terminal["cursor"])
        for left,right in zip(boundaries,boundaries[1:]):
            losses = {a:states[right]["cumulative_nll"][a]-states[left]["cumulative_nll"][a]
                for a in ("base","renewal","renewal_branch")}
            row["phase_nll"].append(dict(start_cursor=left,stop_cursor=right,
                cumulative_nll_difference=losses,gain_vs_base=losses["base"]-losses["renewal"],
                gate_R_before=states[left]["gate"][1],gate_R_after=states[right]["gate"][1]))
        cases.append(row)
    raw = weights.read_bytes()
    assert sha(raw) == WEIGHTS_SHA
    with np.load(io.BytesIO(raw),allow_pickle=False) as z:
        reset = tuple(F(float(x)) for x in z["reset"])
        clock = tuple(F(float(x)) for x in z["clock"])
        transition = tuple(tuple(F(float(x)) for x in row) for row in z["transition"])
    normalization = sum(p/r for p,r in zip(reset,clock))
    stationary = tuple((p/r)/normalization for p,r in zip(reset,clock))
    assert normalization == F(255,8) and sum(stationary)==1
    assert all(sum(entry*mass for entry,mass in zip(row,stationary))==mass
        for row,mass in zip(transition,stationary))
    clock_mass = tuple(sum(stationary[j*16+m*2+s] for j in range(8) for s in range(2))
        for m in range(8))
    assert clock_mass == tuple(F(2**m,255) for m in range(8))
    expected_clock = sum(r*p for r,p in zip(clock,stationary))
    assert expected_clock == F(8,255)
    prior_clock = sum(r*p for r,p in zip(clock,reset))
    assert prior_clock == F(255,1024)
    counts = json.loads((selection / "CONTINGENCIES.json").read_bytes())
    all_counts = counts["families"]
    new_names = [name for name in all_counts if name.startswith("regime_")]
    all_net = sum(v["comparisons"]["base"]["net_correct"] for v in all_counts.values())
    new_net = sum(all_counts[name]["comparisons"]["base"]["net_correct"] for name in new_names)
    assert all_net == -10 and new_net == -10
    summary = dict(schema="hepta.renewal-posthoc-mechanism-summary.v1",
        plan_sha256=PLAN_SHA,replay_result_sha256=sha(result_raw),trace_sha256=result["trace_sha256"],
        original_weights_sha256=WEIGHTS_SHA,selected_cases=cases,
        overall_net_correct_vs_base=all_net,overall_records=2560,
        new_four_net_correct_vs_base=new_net,new_four_records=1024,
        stationary_weight_analysis=dict(method="exact Fraction multiplication of frozen full transition matrix",
            normalization_sum_reset_over_clock=str(normalization),
            clock_mass=[str(x) for x in clock_mass],
            stationary_expected_reset_probability=str(expected_clock),
            stationary_expected_next_sign_flip_probability=str(expected_clock/2),
            genesis_expected_reset_probability=str(prior_clock),
            entries_verified=128*128,
            scope="unconditional hidden-chain stationary distribution, not the filtered posterior"),
        all_model_forward_calls=0,all_new_scientific_samples=0,native_calls=0,
        derives_only_from_retained_replay_and_frozen_weights=True,
        source_sha256=sha(Path(__file__).read_bytes()))
    with output.open("x",encoding="utf-8") as stream:
        json.dump(summary,stream,sort_keys=True,indent=2,allow_nan=False)
        stream.write("\n")
    print(json.dumps(summary,sort_keys=True,indent=2))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--replay",type=Path,required=True)
    parser.add_argument("--selection",type=Path,required=True)
    parser.add_argument("--weights",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    run(args.replay,args.selection,args.weights,args.output)
