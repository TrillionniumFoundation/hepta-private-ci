"""One bounded replay of the preselected failed-panel witnesses; no weight edits."""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
import math
from pathlib import Path
import time

import numpy as np


WEIGHTS_SHA = "b4439dd4cbd682358ca20cc799e58259cf57402f86ce5ec093e192a81559fb9e"
BASE_SHA = "6b7c3b48c0550632a8d1b38d3d8afe1d2f3735bd4df00814cb8310ea9631bab7"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def save(path, value):
    with path.open("x", encoding="utf-8") as out:
        json.dump(value, out, sort_keys=True, indent=2, allow_nan=False)
        out.write("\n")


def readout(model, state, base_loss, mixture_loss):
    b = np.exp(state.base.log_joint)
    r = np.exp(state.log_renewal)
    gate = np.exp(state.log_gate)
    bv = model.base.readout.astype(np.float64) @ b.ravel()
    rv = model.readout.astype(np.float64) @ r
    bs, rs = float(bv[0]-bv[1]), float(rv[0]-rv[1])
    value = gate[0]*bv + gate[1]*rv
    rr = r.reshape(8,8,2)
    base_hypotheses = []
    for k in range(12):
        mass = float(np.sum(b[k]))
        base_hypotheses.append(dict(index=k,
            p=float(model.base.emission[k,1,0]), h=float(model.base.transition[k,0,1]),
            posterior_mass=mass, conditional_plus=float(b[k,0]/mass),
            signed_mass=float(b[k,0]-b[k,1])))
    implied_r_loss = mixture_loss-float(state.log_gate[1])+math.log(float(model.branch_prior[1]))
    implied_b_loss = mixture_loss-float(state.log_gate[0])+math.log(float(model.branch_prior[0]))
    assert abs(implied_b_loss-base_loss) < 1e-10
    return dict(cursor=state.cursor, gate=gate.tolist(),
        branch_scores=dict(base=bs, renewal_branch=rs),
        weighted_signed_mass=dict(base=float(gate[0]*bs), renewal_branch=float(gate[1]*rs)),
        score=float(value[0]-value[1]),
        base_hypotheses=base_hypotheses,
        renewal_reliability_posterior=rr.sum(axis=(1,2)).tolist(),
        renewal_clock_posterior=rr.sum(axis=(0,2)).tolist(),
        renewal_expected_p=float(sum(((17+2*j)/32)*rr[j].sum() for j in range(8))),
        renewal_expected_reset_probability=float(np.dot(model.clock.astype(np.float64),r)),
        renewal_expected_next_sign_flip_probability=float(np.dot(model.clock.astype(np.float64),r)/2),
        cumulative_nll=dict(base=base_loss, renewal=mixture_loss, renewal_branch=implied_r_loss),
        log_evidence_advantage_R_over_B=float(state.log_gate[1]-state.log_gate[0]),
        complete_log_state=dict(base=state.base.log_joint.tolist(),
            renewal=state.log_renewal.tolist(), gate=state.log_gate.tolist()))


def run(plan_dir, frozen, output, expected_plan_sha):
    root = Path(__file__).resolve().parents[2]
    raw = (plan_dir / "PLAN.json").read_bytes()
    assert sha(raw) == expected_plan_sha
    plan = json.loads(raw)
    for name, digest in {**plan["source_hashes"], **plan["scientific_source_hashes"]}.items():
        assert sha((root / name).read_bytes()) == digest
    selected_raw = (plan_dir / "SELECTED_RECORDS.jsonl").read_bytes()
    assert sha(selected_raw) == plan["selected_records_sha256"]
    rows = [json.loads(line) for line in selected_raw.splitlines()]
    assert len(rows) == plan["selected_record_count"] <= 4
    archive = (frozen / "renewal.npz").read_bytes()
    base_archive = (frozen / "base.npz").read_bytes()
    assert sha(archive) == WEIGHTS_SHA and sha(base_archive) == BASE_SHA
    output.mkdir(parents=True, exist_ok=False)
    save(output / "START.json", dict(plan_sha256=expected_plan_sha,
        started_utc=datetime.now(timezone.utc).isoformat(),
        selected_input_sha256=[r["input_sha256"] for r in rows],
        new_independent_scientific_samples=0, hia_calls=0, parameter_edits=0))
    from tools.hcsn.renewal_belief_20261231.model import RenewalBelief, RUNTIME_ID
    started = time.perf_counter()
    model = RenewalBelief.loads(archive)
    assert model.base_raw == base_archive
    assert model.identity == plan["model_ids"]["renewal"]
    assert RUNTIME_ID == plan["runtime_ids"]["renewal"]
    counters = dict(top_level_renewal_steps=0, top_level_renewal_forecasts=0,
        additional_base_forecasts=0, terminal_model_output_calls=0,
        saved_complete_state_frontiers=0)
    terminal = []
    with gzip.open(output / "TRACE.jsonl.gz", "xt", encoding="utf-8") as stream:
        for row in rows:
            state = model.initial()
            loss, base_loss = 0., 0.
            record_key = {k:row[k] for k in ("family","pair","mirror","input_sha256")}
            detail = readout(model,state,base_loss,loss)
            stream.write(canonical(dict(record_key,**detail)).decode()+"\n")
            counters["saved_complete_state_frontiers"] += 1
            for sign in row["observations"]:
                p = model.forecast_plus(state)
                counters["top_level_renewal_forecasts"] += 1
                pb = model.base.forecast_plus(state.base)
                counters["additional_base_forecasts"] += 1
                observation = 1 if sign == "+" else -1
                loss -= float(np.log(p) if observation == 1 else np.log1p(-p))
                base_loss -= float(np.log(pb) if observation == 1 else np.log1p(-pb))
                state, _ = model.step(observation,state)
                counters["top_level_renewal_steps"] += 1
                detail = readout(model,state,base_loss,loss)
                stream.write(canonical(dict(record_key,**detail)).decode()+"\n")
                counters["saved_complete_state_frontiers"] += 1
            values = model.outputs(state)
            counters["terminal_model_output_calls"] += 1
            score = float(values[0]-values[1])
            assert score == detail["score"] == row["scores"]["renewal"]
            assert detail["branch_scores"]["base"] == row["scores"]["base"]
            assert loss == row["prequential_log_loss"]["renewal"]
            assert base_loss == row["prequential_log_loss"]["base"]
            checkpoints = dict(base=sha(model.base.checkpoint(state.base)),
                renewal=sha(model.checkpoint(state)))
            assert checkpoints == row["terminal_checkpoint_sha256"]
            branch_predictions = {name:1 if value > 0 else -1
                for name,value in detail["branch_scores"].items()}
            gate = detail["gate"][1]
            bs, rs = detail["branch_scores"].values()
            crossing = abs(bs)/(abs(bs)+abs(rs)) if bs*rs < 0 else None
            detail.update(record_key, label=row["label"], observations=row["observations"],
                retained_scores=row["scores"], retained_nll=row["prequential_log_loss"],
                branch_predictions=branch_predictions,
                candidate_prediction=1 if score > 0 else -1,
                base_correct=branch_predictions["base"]==row["label"],
                renewal_branch_correct=branch_predictions["renewal_branch"]==row["label"],
                candidate_correct=(1 if score > 0 else -1)==row["label"],
                base_port_checkpoint_matches_retained=True,
                terminal_checkpoint_sha256=checkpoints,
                opposition_crossing_R_weight=crossing,
                actual_R_weight=gate,
                recomputed_scores_and_nll_match_retained_exactly=True)
            terminal.append(detail)
            stream.flush()
    n = sum(len(row["observations"]) for row in rows)
    assert n == plan["maximum_top_level_renewal_steps"]
    assert counters["top_level_renewal_steps"] == counters["top_level_renewal_forecasts"] == n
    assert counters["additional_base_forecasts"] == n
    assert counters["saved_complete_state_frontiers"] == n+len(rows)
    assert counters["terminal_model_output_calls"] == len(rows)
    component_counts = dict(embedded_base_steps=n,renewal_component_steps=n,
        embedded_base_forecasts=2*n,renewal_component_forecasts=n,
        accounting="resolved from successful explicit calls and pinned source method bodies")
    for name,digest in {**plan["source_hashes"],**plan["scientific_source_hashes"]}.items():
        assert sha((root/name).read_bytes()) == digest
    save(output / "RESULT.json", dict(schema="hepta.renewal-fixed-posthoc-result.v1",
        status="completed",plan_sha256=expected_plan_sha,source_unchanged=True,
        completed_utc=datetime.now(timezone.utc).isoformat(),elapsed_seconds=time.perf_counter()-started,
        candidate_model=model.identity,candidate_runtime=RUNTIME_ID,
        candidate_weights_sha256=WEIGHTS_SHA, original_base_file_preserved_sha256=BASE_SHA,
        all_selected_terminal_checkpoints_scores_nll_match=True,
        selected_cases=terminal, actual_direct_calls=counters, resolved_component_calls=component_counts,
        new_independent_scientific_samples=0,native_calls=0,baseline_replays=0,
        gradient_steps=0,parameter_searches=0,parameter_edits=0,candidate_adopted=False,
        statistical_status="posthoc witnesses only; no new quality qualification",
        trace_sha256=sha((output/"TRACE.jsonl.gz").read_bytes())))
    print(json.dumps(dict(selected_cases=len(terminal),actual_direct_calls=counters,
        resolved_component_calls=component_counts,new_scientific_samples=0,
        source_unchanged=True,all_retained_terminal_values_match=True),indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan",type=Path,required=True)
    parser.add_argument("--frozen",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--plan-sha256",required=True)
    args = parser.parse_args()
    run(args.plan,args.frozen,args.output,args.plan_sha256)
