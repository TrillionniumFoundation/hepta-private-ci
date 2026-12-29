"""Offline consistency of compact metrics. Does not run or load a model."""
from decimal import Decimal as D, localcontext, ROUND_CEILING, ROUND_FLOOR
from hashlib import sha256
from pathlib import Path
import json
import math

P=Path(__file__).resolve().parent
ID="49becff9d976743eae1087be2d881ec387abe1fd6e64c74bbb8322eb76bd5511"


def ck(ok, label):
    if not ok:
        raise ValueError(label)


def digest(raw):
    return sha256(raw).hexdigest()


def dec(v):
    return D(str(v))


def show(v):
    return str(v.quantize(D("0.000000000001")))


def event_bytes(item):
    return (json.dumps(item)+"\n").encode()


def confirm_config(d, arm, j):
    name, low, high=d["profiles"][j]
    cfg=d["recipe"]
    identity=dict(schema="hepta.natural-text-time-profile.v1",profile=name,seed=arm["seed"],
        hcsn_config=dict(width=cfg["width"],layers=cfg["layers"],input_dim=32,heads={},vocab_size=256,
            dt_min=low,dt_max=high,rms_eps=1e-6,initial_boundary=0.5,initial_ready=0.5,
            scan_mode="parallel",residual_scale=None,bias=True),
        upstream_sha256={k:d["sources"][k] for k in ("config.py","model.py")},
        spectrum_boundary_horizons=d["horizons"] if j==2 else None,
        spectrum_layer_circular_shift=d["shift"] if j==2 else None,
        body_kernel_modified=False,every_parameter_trainable=True)
    pin=digest(json.dumps(identity,sort_keys=True,separators=(",",":")).encode())
    ck(pin==arm["config_identity"],"configuration identity")
    ranges=[]
    for k,row in enumerate(arm["times"]):
        ck(k==row["layer"] and low<=row["minimum"]<=row["maximum"]<=high,"initial range")
        values=dict(layer=k,minimum=row["minimum"],maximum=row["maximum"],
                    time_weight_squared_l2=row["time_weight_squared_l2"])
        if j==2:
            ck(row["time_weight_squared_l2"]==0,"spectrum initialization")
            values["spectrum_duration_max_abs_error"]=row["spectrum_duration_max_abs_error"]
        ranges.append(values)
    payload=dict(identity=identity,configuration_sha256=pin,
        initial_zero_input_duration_ranges=ranges,checkpoint_sha256=arm["checkpoint"])
    raw=(json.dumps(payload,indent=2)+"\n").encode()
    tag="results/"+name+"_mean_2931"
    ck(digest(raw)==arm["config"] and [len(raw),digest(raw)]==d["files"][tag+"_config.json"][:2],
       "config-file identity")
    log=event_bytes(dict(configuration_bound_reload=True,lag_count=6,configuration_sha256=pin))
    ck([len(log),digest(log)]==d["files"][tag+"_probe.stdout.log"][:2],"probe stdout")
    return d["files"][tag+"_probe.stderr.log"][:2]


def chunk_interval(means, n, chunks, length, tails, tolerance):
    # The difference between padded and actual totals is the weighted tail loss.
    byte, chunk=means
    ratios=[D(t)/(length-t) for t in tails]
    full=n-sum(tails)
    gap=length*chunks*chunk-n*byte
    spread=tolerance*(length*chunks+n)
    ck(gap>=spread,"nonnegative tail")
    low=(n*(byte-tolerance)-max(ratios)*(gap+spread))/full
    high=(n*(byte+tolerance)-min(ratios)*(gap-spread))/full
    return [low.quantize(D("0.000000001"),rounding=ROUND_FLOOR),
            high.quantize(D("0.000000001"),rounding=ROUND_CEILING)]


def main(d):
    ck(d["commit"]=="fafda0b3fd1d593c5483574316be414ce3ef801f" and len(d["files"])==21 and
       d["freeze"]=="070567ab3f1739a04f658d4eba1ab80cb564b727749f1296cfd5d0a7539dae85" and
       d["spec"]=="501fde6809157cc1255346a6e266562fd2b70c17c8063e27fe0bae897e68eb77","source linkage")
    cfg=d["recipe"]
    ck(len(d["sources"])==9 and cfg["seeds"]=="2931" and cfg["steps"]==400 and
       d["profiles"]==[["default",0.05,1.0],["range_only",0.0001,1.0],["duration_spectrum",0.0001,1.0]]
       and d["horizons"]==[4,256] and d["shift"]==17, "fixed comparison")
    goal=cfg["steps"]*cfg["batch"]*cfg["length"]
    ck(goal==204800 and all(v[1:4]==[2911,100,51200] for v in d["pilot"]),"step denominator")
    length=cfg["length"]
    end=0
    labels=[]
    targets={}
    for k,i,j,span in d["chapters"]:
        ck(k==len(labels)+1 and end<=i<j<=d["book"][0] and j-i==span,"chapter boundary")
        end=j
        labels.append(k)
        targets[k]=span-1
    ck(labels==sum((d["splits"][k] for k in ("train","validation","test")),[]),"split disjoint")
    sizes={k:sum(targets[i] for i in ids) for k,ids in d["splits"].items()}
    chunks={k:sum((targets[i]+length-1)//length for i in ids) for k,ids in d["splits"].items()}
    ck(sizes==d["split_targets"] and (chunks["validation"],chunks["test"])==(410,370),"evaluation units")
    tails=[targets[i]%length for i in d["splits"]["test"]]
    ck(tails==[33,53], "held-out tail lengths")
    p=d["probes"]
    lag=p["lag_tokens"]
    ck(lag==[0,16,32,64,128,256] and p["target_bytes_per_lag"]==16 and
       1+max(lag)+16==p["common_future_bytes"] and
       p["prefix_offset_bytes"]+p["prefix_bytes"]==p["common_future_offset_bytes"] and
       set(p["prefix_chapters"]+[p["common_future_chapter"]])<=set(d["splits"]["train"]), "probe shape")
    ck(len({tuple(x["prefix_future_ids"]) for x in d["arms"]})==1 and
       len(set(d["arms"][0]["prefix_future_ids"]))==3, "one prefix comparison")
    base=d["arms"][0]
    ck(len({a["checkpoint"] for a in d["arms"]})==len(d["arms"])==3,"three distinct reported checkpoints")
    logs=b""
    warnings=[]
    rounds=[]
    arms={}
    full=[]
    t_elapsed=iter(d["log_seconds"])
    for j,a in enumerate(d["arms"]):
        name=a["name"]
        warnings.append(confirm_config(d,a,j))
        ck(name==d["profiles"][j][0] and a["steps"]==400 and a["parameters"]==25088 and
           a["seed"]==2931 and a["trained_targets"]==goal and a["generation"]==[2943,64,0],
           "training and reload")
        ck(all(set(a[k])=={"input_embedding","recurrent_body","output_decoder"} and
           all(x>0 and math.isfinite(x) for x in a[k].values()) for k in ["gradient","change"]),
           "three positive groups")
        hist=a["history"]
        ck([row[0] for row in hist]==list(range(0,401,cfg["eval-every"])) and
           min(hist,key=lambda row:row[1])[0]==a["steps"], "validation selection")
        elapsed=0
        for t,val,n,c in hist:
            ck(n==sizes["validation"] and c==chunks["validation"], "validation count")
            if t:
                old,elapsed=elapsed,next(t_elapsed)
                ck(old<elapsed<=a["training_s"],"event times")
                logs+=event_bytes(dict(event="validation",arm=name+"_mean",seed=a["seed"],
                    step=t,nll=val,elapsed_seconds=elapsed))
        logs+=event_bytes(dict(event="time_profile_complete",profile=name,seed=a["seed"],execution_passed=True))
        ck(0<a["probe_s"]<=cfg["probe-timeout"], "probe deadline")
        rounds.append([dec(a["training_s"]),dec(a["probe_s"])])
        nll,bits,n,c,mean,risk,p90=map(dec,a["test"])
        ck(n==sizes["test"] and c==chunks["test"] and abs(bits-nll/D(2).ln())<D("1e-13")
           and risk>=mean>0 and p90>0,"test denominator, units and Jensen bound")
        ck([x[0] for x in a["lags"]]==lag,"lag coverage")
        for _,loss,states,logit,grad,initial in a["lags"]:
            ck(len(states)==2 and len(initial)==4 and min(states+[logit])>=0 and
               all(math.isfinite(x) and x>0 for x in [grad,loss]+initial),"finite probe inputs")
        zero=[t for t,_,states,logit,_,_ in a["lags"] if max(states+[logit])==0]
        ck(zero==([] if j==2 else [64,128,256]),"finite differences")
        _,suffix,state,delta,sq,_=a["lags"][-1]
        # Events outside this probe are not covered. The bound is for exact unit-temperature softmax.
        e=dec(delta).exp()
        tv=((e-1)/(e+1)).quantize(D("0.000000000000001"),rounding=ROUND_CEILING)
        interval=chunk_interval((nll,mean),int(n),int(c),length,tails,D("0.000001"))
        full.append(interval)
        arms[name]=dict(test_nll=str(nll),difference_from_default=show(nll-dec(base["test"][0])),
            relative_percent_to_default=show((nll/dec(base["test"][0])-1)*100),
            test_advantage_over_bigram=show(dec(d["bigram"])-nll),bits_per_byte=str(bits),
            test_risk=str(risk),total_nats_vs_default=show(n*(nll-dec(base["test"][0]))),
            validation=[row[1] for row in hist], validation_selected=a["steps"],
            validation_reduction_100_to_400=show(dec(hist[1][1])-dec(hist[-1][1])),
            zero_difference_lags=zero, test_full_chunk_nll_conditional=list(map(str,interval)),
            lag256=dict(state_max=max(state),logit_delta=delta,prefix_gradient_squared=sq,
                 suffix_nll=suffix,unit_temperature_tv_upper=str(tv),per_logloss_upper=str(2*dec(delta))))
    ck(next(t_elapsed,None) is None and [len(logs),digest(logs)]==d["files"]["logs/memory.stdout.log"][:2],
       "numerical event log")
    ck(all(x==warnings[0] for x in warnings) and warnings[0][0]==456,"shared warning identity")
    arm_s,probe_s=map(sum,zip(*rounds))
    partial,agg,outer,elapsed=map(dec,d["elapsed"])
    ck(arm_s+probe_s<=partial<=agg<=outer<=elapsed and outer<=d["timeout"],"timing scopes")
    ck(full[2][0]>full[0][1] and full[1][1]>=full[0][0],"scope of tail sensitivity")
    return dict(commit=d["commit"],registered_files=len(d["files"]),source_pins=len(d["sources"]),
         training_steps=3*cfg["steps"],training_targets_per_arm=goal,train_validation_test=sizes,
         full_test_targets=sizes["test"]-sum(tails),full_test_chunks=chunks["test"]-2,tail_bytes=tails,
         aggregate_tolerance_per_mean="0.000001",full_chunks_spectrum_excess_floor=str(full[2][0]-full[0][1]),
         arms=arms,validation_log_events=12,complete_events=3,prefix_pairs=1,probes=3,warning_logs=3,lag_records=18,
         timing_seconds=dict(arms=str(arm_s),probes=str(probe_s),aggregate=str(agg),
            aggregate_other=str(agg-arm_s-probe_s),outer=str(outer),outer_other=str(outer-agg)),
         pilot_seed=2911,matched_gru_at_400=False,
         independent_prefix_generalization=False,retrained_or_loaded_here=False)


if __name__=="__main__":
    raw=(P/"memory423.json").read_bytes()
    ck(digest(raw)==ID,"projection")
    with localcontext() as ctx:
        ctx.prec=55
        print(json.dumps(main(json.loads(raw)),sort_keys=True,indent=2))
