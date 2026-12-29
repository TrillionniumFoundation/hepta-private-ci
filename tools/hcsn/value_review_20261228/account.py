"""Post-hoc accounting only. No actions are re-selected from the observed utility."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from .latency import SIZES, INPUT, DEST, need

GROUPS = ("stationary","reverse","reshuffle")
ARMS = ("dense","reset","compact","ema","beta")
LABELS = ARMS+tuple(a+"_bonus" for a in ARMS)


def gather(bank, ids):
    # Zero is an explicit no-op. Only action IDs 1..4 index the outcome arrays.
    return np.take_along_axis(np.concatenate([np.zeros_like(bank[:,:,:1]),bank],axis=2),
                              ids[...,None],axis=2)[...,0]


def utility(means, reward, fee, allow, ids):
    need(means.shape==reward.shape==fee.shape==allow.shape==ids.shape+(4,), "trial layout")
    need(allow.dtype==bool and ids.dtype.kind in "iu" and ((ids>=0)&(ids<=4)).all(), "labels")
    need(((ids==0)|gather(allow,ids)).all(), "invalid activation")
    need(np.isin(reward,[0,1]).all() and ((means>=0)&(means<=1)).all()
         and ((fee>=0)&(fee<=1)).all(), "invalid measure")
    optimum = np.where(allow,means-fee,0.).max(axis=2).clip(min=0.)
    cost = gather(fee,ids)
    expected = gather(means,ids)-cost
    regret = optimum-expected
    need(np.min(regret)>=-1.e-12, "negative opportunity regret")
    return dict(regret=regret,expected=expected,realized=gather(reward,ids)-cost,
                charged=cost,success=gather(reward,ids),proposals=(ids!=0).astype(float))


def mean(x):
    return float(np.mean(x))


def report_values(values, k):
    # World is the unit of comparison. An individual event can alter future inputs.
    world = values.mean(axis=1)
    ids = np.argsort(world, kind="stable")
    if k=="regret":
        ids = ids[::-1]
    return dict(mean=mean(world),by_environment=[mean(x) for x in world.reshape(3,8)],
                adverse_three=mean(world[ids[:3]]), adverse_worlds=ids[:3].tolist())


def paired(advantage):
    n = len(advantage)
    need(n>=2, "too few worlds")
    removed = (advantage.sum()-advantage)/(n-1)
    return dict(average=mean(advantage),
                wins_ties_losses=[int((advantage>0).sum()), int((advantage==0).sum()),
                                  int((advantage<0).sum())],
                worst_world=float(advantage.min()), worst_three_average=mean(np.sort(advantage)[:3]),
                by_environment=[mean(a) for a in advantage.reshape(3,-1)] if n==24 else None,
                removing_one=[float(removed.min()),float(removed.max())],
                least_favorable_removal=int(np.argmin(removed)))


def trial(root, size):
    raw = root/size/"trial.npz"
    pin = {m["size"]:m["archive_sha256"] for m in map(json.loads,
                  (INPUT/"closed_review.jsonl").read_text().splitlines())}[size]
    need(sha256(raw.read_bytes()).hexdigest()==pin,"archive pin")
    ref = json.loads((INPUT/"closed"/(size+".json")).read_bytes())
    local = root/size/"result.json"
    if local.exists():
        need(json.loads(local.read_bytes())==ref, "result disagrees with repository")
    with np.load(raw,allow_pickle=False) as archive:
        x = [archive[k] for k in ("means","outcomes","fees","allow")]
        choices = archive["choices"]
        need(tuple(archive["arms"].tolist())==LABELS and choices.shape==(10,24,48),"arms")
    histories = {}
    summary = {}
    for arm,taken in zip(LABELS,choices):
        v = utility(*x,taken)
        recorded = ref["arms"][arm]
        need(abs(mean(v["regret"])-recorded["regret"])<1.e-12 and
             abs(mean(v["realized"])-recorded["realized"])<1.e-12 and
             int(v["proposals"].sum())==recorded["proposals"],"aggregate mismatch")
        np.testing.assert_allclose(v["regret"].mean(axis=1),recorded["per_world"],rtol=0,atol=1.e-12)
        np.testing.assert_allclose(v["regret"].reshape(3,8,48).mean(axis=(1,2)),recorded["strata"],
                                   rtol=0,atol=1.e-12)
        summary[arm] = {k:report_values(v[k],k) for k in ("regret","realized")}
        histories[arm] = v
    return dict(parent=ref["parent"],trial_sha256=pin,summary=summary),x,choices,histories


def compare(choices, history):
    dense, small = history["dense"],history["compact"]
    points = []
    for i in range(24):
        times = np.flatnonzero(choices[0,i]!=choices[2,i])
        delta = {k:mean(dense[k][i]-small[k][i]) for k in dense}
        different = [dict(t=int(t),dense=int(choices[0,i,t]),compact=int(choices[2,i,t]),
                          expected_delta=float(dense["expected"][i,t]-small["expected"][i,t]),
                          realized_delta=float(dense["realized"][i,t]-small["realized"][i,t]))
                     for t in times]
        points.append(dict(world=i,environment=GROUPS[i//8],delta=delta,different=different,
                           dense={k:mean(x[i]) for k,x in dense.items()},
                           compact={k:mean(x[i]) for k,x in small.items()}))
    effects = {}
    for k in ("expected","realized"):
        diff = (dense[k]-small[k]).mean(axis=1)
        effects[k] = paired(diff)
    np.testing.assert_allclose(dense["expected"]-small["expected"],small["regret"]-dense["regret"],
                               rtol=0,atol=1.e-12)
    return dict(effects=effects,worlds=points,
                proposals_change=int(dense["proposals"].sum()-small["proposals"].sum()),
                successes_change=int(dense["success"].sum()-small["success"].sum()),
                total_fee_delta=float((dense["charged"]-small["charged"]).sum()),
                changed_actions=int(np.sum(choices[0]!=choices[2])))


def dist(samples, k=0):
    a = np.asarray(samples)
    need(a.shape==(48,2) and (a>0).all(), "timing length or sign")
    x = a[:,k].astype(float)/1.e6
    return dict(first=float(x[0]),steady_mean=mean(x[1:]),mean=mean(x),
                steady_p05_p50_p95=np.quantile(x[1:],[.05,.5,.95],method="inverted_cdf").tolist())


def limits(benefit, seconds, transferred):
    # Axis intercepts only. Simultaneously spending both yields twice the gross benefit.
    need(seconds>0 and transferred>0, "non-positive incremental resource")
    return dict(seconds_only=benefit/seconds if benefit>0 else None,
                bytes_only=benefit/transferred if benefit>0 else None,
                nonnegative_cost_can_improve=bool(benefit>0))


def economics(log, effects, choices, raw):
    out = {}
    need(log["nanoseconds"]==["wall","process_cpu"], "timing unit")
    need(log["environment"]["affinity_count"]==1 and
         all(x["num_threads"]==1 for x in log["environment"]["pools"]), "single-core measurement")
    for profile in log["profiles"]:
        n = profile["streams"]
        need(n in (1,24) and n not in out and profile["steps"]==48, "benchmark split")
        need(sha256(choices[0,:n].tobytes()).hexdigest()==profile["ordered_action_sha256"],
             "action mismatch")
        h = sha256()
        obs = np.zeros((n,4),dtype="<f4")
        for i in range(48):
            for a in (obs,raw[2][:n,i],raw[3][:n,i]):
                h.update(a.tobytes())
            obs = np.where(choices[0,:n,i,None]==np.arange(1,5),
                           2*raw[1][:n,i]-1,0.).astype("<f4")
        need(h.hexdigest()==profile["common_observation_sha256"], "input mismatch")
        timing = {m:dict(wall_ms=dist(profile["decision_ns"][m]),
                  cpu_ms=dist(profile["decision_ns"][m],1),
                  local_staging_ms=dist(profile["staging_ns"][m]),
                  first_touch_ms=profile["warm_first_call_ns"][m][0]/1.e6,
                  wrapper_ms=profile["wrapper_init_ns"][m][0]/1.e6)
                  for m in ("dense","compact")}
        a,b = timing["dense"],timing["compact"]
        second = (a["wall_ms"]["mean"]-b["wall_ms"]["mean"])/(1000*n)
        cpu = (a["cpu_ms"]["mean"]-b["cpu_ms"]["mean"])/(1000*n)
        staged = (a["local_staging_ms"]["mean"]-b["local_staging_ms"]["mean"])/(1000*n)
        state = profile["state_bytes_per_stream"]
        added = state["dense"]-state["compact"]
        # Include observed loading, wrapper init, the warm-up pass and all 48 decisions.
        startup = (log["dense_resident_load_ns"][0]/1.e9+
                   (a["wrapper_ms"]-b["wrapper_ms"]+a["first_touch_ms"]-b["first_touch_ms"])/1000)
        budget = {}
        for k,value in effects.items():
            gross = value["average"]
            budget[k] = dict(resident=limits(gross,second,added),
                             cpu=limits(gross,cpu,added), staged=limits(gross,second+staged,added),
                             load_over_48=limits(gross,second+startup/(48*n),added),
                             worst_deletion=limits(value["removing_one"][0],second,added))
        out[n] = dict(timing=timing,state=state,added_bytes=added,added_mean_wall_seconds=second,
                      added_mean_cpu_seconds=cpu,added_local_copy_seconds=staged,
                      startup_delta_seconds=startup,pooled_cost_intercepts=budget,
                      same_input_disagreements=profile["compact_differences_same_prefix_time_world"])
    need(set(out)=={1,24},"missing timing profile")
    return out


def summary(root,logs):
    report = dict(groups=GROUPS,method="world-paired replay; observed 48-step means",sizes={})
    reference = None
    for size in SIZES:
        result,x,actions,histories = trial(root,size)
        if reference is None:
            reference = (x,actions[:5].copy())
            report["primary"] = compare(actions,histories)
        for left,right in zip(x,reference[0]):
            np.testing.assert_array_equal(left,right)
        np.testing.assert_array_equal(actions[:5],reference[1])
        log = json.loads((logs/(size+".json")).read_bytes())
        need((log["size"],log["parent"])==(size,result["parent"]), "timing parent")
        result["resident_bytes"] = log["weight_bytes"]
        result["initial_load_seconds"] = log["dense_resident_load_ns"][0]/1.e9
        result["comparison"] = economics(log,report["primary"]["effects"],actions,x)
        report["sizes"][size] = result
    return report


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("trials",type=Path)
    p.add_argument("--timing",type=Path,default=DEST/"timing")
    p.add_argument("--check",action="store_true")
    a = p.parse_args()
    doc = json.dumps(summary(a.trials,a.timing),indent=1,allow_nan=False)+"\n"
    if a.check:
        need(doc==(DEST/"review.json").read_text(),"report mismatch")
        print("Matched paired utility, tail and cost calculations")
    else:
        print(doc,end="")
