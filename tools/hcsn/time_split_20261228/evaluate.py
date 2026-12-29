"""Time-separated calibration replay using the original repository Cell contract."""
import argparse
from dataclasses import replace
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import numpy as np

from ..evidence_consumer_20261228 import runtime_contract as c
from ..renewal_evidence_20261228.evaluate import ROOT
from .check_prefix import check

HERE = Path(__file__).resolve().parents[3]/"research/hcsn_evidence_20261228/time_split"
METHODS = ("dense", "slower", "faster", "compact", "ema", "matched", "beta", "last", "half")
CONTRACT = "32403bd49042a41ec8b14a1ca5fa81c00ec71dd45fa19daece1d41ffd19abd53"
CLOCKS = "7d682bb9c63a53cf5e67a3480d8c28975defdb0f6e015d76e656de47c9f61ff2"
Q = c.Q24


def H(value):
    return sha256(json.dumps(value, allow_nan=False, sort_keys=True, separators=(",",":")).encode()).hexdigest()


def read_panel(measured, prefix, size):
    run = json.loads((prefix / (size + ".json")).read_bytes())
    source = (ROOT/"panel.json").read_bytes()
    clocks = (HERE/"updated.json").read_bytes()
    pins = json.loads((ROOT/"prediction_check.json").read_bytes())
    check(sha256(clocks).hexdigest() == CLOCKS, "unexpected update times")
    check(sha256(Path(c.__file__).read_bytes()).hexdigest() == CONTRACT, "changed consumer")
    check(sha256(source).hexdigest() == pins["panel_sha256"], "wrong panel")
    raw = (measured / size / "predictions.npz").read_bytes()
    check(sha256(raw).hexdigest() == pins["models"][size]["predictions_sha256"]
          == run["predictions_sha256"], "changed predictions")
    panel, times = json.loads(source), json.loads(clocks)
    rows = []
    with np.load(BytesIO(raw), allow_pickle=False) as z:
        x = z["x"]
        forecasts = {name:z[name] for name in METHODS}
        for i, (s, t) in enumerate(zip(panel, times, strict=True)):
            y = [int(v) for v in s["y"]]
            check(len(t) == len(y) == len(s["run_ids"]) and np.all(np.diff(t) > 0), "timeline")
            signed = np.zeros((128,4))
            signed[:len(y),i%4] = 2*np.array(y)-1
            allowed = np.zeros_like(signed)
            allowed[:,i%4] = 1
            observed = np.c_[signed, abs(signed), np.zeros_like(signed), allowed]
            check(np.array_equal(x[i], np.c_[observed, np.sqrt(1-observed**2)]), "future/extra field")
            for j in range(8, len(y)):
                p = {k:float(v[i,j-1,i%4]) for k,v in forecasts.items()}
                check(all(0 <= v <= 1 for v in p.values()), "non-probability")
                rows.append(dict(s=i, j=j, run=s["run_ids"][j-1], now=t[j-1], next=t[j],
                                 y=y[j], p=p))
    check(len(rows)==590 and len(set(r["run"] for r in rows))==590, "coverage")
    return run, rows


def partitions(rows, pooled):
    if pooled:
        threshold = sorted(r["next"] for r in rows)[295]
        groups = [([r for r in rows if r["next"] < threshold],
                   [r for r in rows if r["now"] > threshold])]
    else:
        groups = []
        for i in range(6):
            segment = [r for r in rows if r["s"] == i]
            n = len(segment)//2
            groups.append((segment[:n], segment[n+1:]))
    for cal, test in groups:
        check(max(r["next"] for r in cal) < min(r["now"] for r in test),
              "calibration and prediction clocks overlap")
    return groups


def bucket(p):
    return min(int(4*p), 3)


def estimate(cal, method):
    rows = []
    for b in range(4):
        errors = [(r["p"][method]-r["y"])**2 for r in cal if bucket(r["p"][method]) == b]
        rows.append([len(errors), (sum(errors)/len(errors))**.5 if errors else None])
    return rows


def advise(table, events, key, source):
    """No target field or future timestamp is available at this boundary."""
    feature = c.FeatureBinding(H(["forecast",key]), source, 1, H("previous update"),
                               H("unit probability"), H("no rescaling"), H("chance"),
                               H("next success"), 1, H("binary label"), 1)
    head = c.HeadBinding("PRED", c.CellRole.Predictor, feature, H([key, "argmax"]),
                         H("class"), ("success","failure"), Q//2, H([key, table]))
    candidates = [c.Candidate(k, "action", True) for k in head.action_ids]
    candidates.append(c.Candidate("defer", "abstain", True))
    answers, clocks, differences = [], {}, []
    for stream, j, current_id, observed, p in events:
        clock = clocks.setdefault(stream, c.EventClock())
        event = c.EventEnvelope(c.EventScope("offline", "workflow", H("research"), f"w{stream}"),
                                feature, j, observed*10**6, observed*10**6+10**6,
                                H(current_id), H([stream,current_id,p]), feature.objective_digest)
        clock.check(event)
        n, rmse = table[bucket(p)]
        uncertainty = rmse if n >= 5 else 1.
        args = (event.binding, [p, 1.-p], max(p, 1.-p), uncertainty, candidates)
        uncalibrated = c.export_cell_head(replace(head, calibration_artifact_digest=None), *args)
        check(uncalibrated.status=="abstain" and uncalibrated.selected_candidate=="defer",
              "no calibration fail-closed")
        reply = c.export_cell_head(head, *args)
        check(reply.authority=="advisory_only", "authority")
        expected = ("success" if round(p*Q) >= round((1-p)*Q) else "failure")
        if round(uncertainty*Q) > Q//2:
            expected = "defer"
        check(reply.selected_candidate == expected, "independent policy mismatch")
        clock.commit(event)
        answers.append({"success":"1","failure":"0","defer":"-"}[reply.selected_candidate])
        differences.append(abs(reply.action_logits_q24[0]/Q - p))
    return "".join(answers), max(differences)


def summary(p, y, actions):
    included = np.array([a != "-" for a in actions])
    actual = np.array([1 if a == "1" else 0 for a in actions])
    loss = (p-y)**2
    return dict(n=len(p), accepted=int(sum(included)), deferred=int(sum(~included)),
                coverage=float(included.mean()), brier=float(loss.mean()),
                accuracy=float(np.mean((p>=.5)==y)),
                retained_brier=float(loss[included].mean()) if included.any() else None,
                accepted_errors=int(sum((actual != y) & included)),
                retained_accuracy=float(np.mean(actual[included]==y[included])) if included.any() else None,
                deferred_brier=float(loss[~included].mean()) if (~included).any() else None)


def evaluate(rows, pooled, sources):
    groups = partitions(rows, pooled)
    test = sum((v for _,v in groups), [])
    p = {k:np.array([r["p"][k] for r in test]) for k in METHODS}
    y = np.array([r["y"] for r in test])
    out, forecasts = {}, {}
    for k in METHODS:
        actions, delta, tables = "", [], []
        for cal, held in groups:
            table = estimate(cal, k)
            features = [(r["s"], r["j"], r["run"], r["now"], r["p"][k]) for r in held]
            reply, err = advise(table, features, k, sources[k])
            actions += reply
            delta.append(err)
            tables.append(table)
        forecasts[k] = actions
        metric = summary(p[k], y, actions)
        max_err = max(delta)
        check(max_err <= .5/Q, "Q24 retention")
        out[k] = dict(**metric, q24_max_error=max_err, tables=tables, decisions=actions)
    mask = np.array([a != "-" for a in forecasts["dense"]])
    for k in METHODS:
        same = mask & np.array([a != "-" for a in forecasts[k]])
        out[k].update(
            brier_on_dense_mask=float(np.mean((p[k][mask]-y[mask])**2)) if mask.any() else None,
            common_n=int(same.sum()),
            paired_dense_minus_other=float(np.mean((p["dense"][same]-y[same])**2-
                                               (p[k][same]-y[same])**2)) if same.any() else None)
    split = [dict(cal=len(a), test=len(b), last_cal=max(r["next"] for r in a),
                  first_decision=min(r["now"] for r in b),
                  by_workflow=[[sum(r["s"]==i for r in a), sum(r["s"]==i for r in b)]
                               for i in range(6)]) for a,b in groups]
    return dict(split=split, gap=len(rows)-sum(len(a)+len(b) for a,b in groups),
                test_order_digest=H([r["run"] for r in test]), methods=out)


def run(args, size):
    record, rows = read_panel(args.measured, args.prefix, size)
    frozen = H(rows)
    keys = {k:H([k, record["parent"] if k in ("dense","slower","faster") else "explicit rule"])
            for k in METHODS}
    result = dict(prefix=record, before=frozen, within_stream=evaluate(rows,False,keys),
                  global_time=evaluate(rows,True,keys), after=H(rows))
    check(frozen == result["after"], "stored forecasts changed")
    (args.out/(size+".json")).write_text(json.dumps(result,allow_nan=False,separators=(",",":"))+"\n")
    print(size, flush=True)
    for key in ("within_stream","global_time"):
        print(key, result[key]["gap"], {k:(v["accepted"], v["accepted_errors"],
               round(v["brier"],6), round(v["retained_brier"] or 0,6))
               for k,v in result[key]["methods"].items()},flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("measured", "prefix", "out"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("sizes", nargs="+")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    for model_size in args.sizes:
        run(args, model_size)
