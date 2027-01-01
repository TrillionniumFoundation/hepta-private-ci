"""Validate exact frozen input/model bindings and aggregate three fixed actors."""
import math

from .protocol import ACTORS, ALPHA, BOUNDS_PER_LOOK, DELTA, INPUT_KEYS, LOOKS, SCENARIOS, SEED_BASE, input_sha, sha, expected_calls
from .statistics import decision, lower_bound


def validate_record(row, original, protocol, look):
    family_names=[x[0] for x in SCENARIOS]
    if row.get("family") not in family_names:raise ValueError("unknown family")
    group=family_names.index(row["family"])
    if (type(row.get("pair")) is not int or not 0 <= row["pair"] < look
            or type(row.get("seed")) is not int or row["seed"] != SEED_BASE+group*100000+row["pair"]
            or type(row.get("mirror")) is not int or row["mirror"] not in (-1,1)
            or type(row.get("label")) is not int or row["label"] not in (-1,1)
            or not isinstance(row.get("observations"),str)
            or len(row["observations"]) != SCENARIOS[group][1][-1][0]
            or set(row["observations"])-{"+","-"}):
        raise ValueError("frozen generator contract mismatch")
    if any(row.get(k) != original.get(k) for k in INPUT_KEYS):raise ValueError("record differs from frozen inputs")
    if row.get("input_sha256") != input_sha(original) or row.get("observation_sha256") != sha(original["observations"].encode()):
        raise ValueError("input digest mismatch")
    if row.get("model_ids") != protocol["model_ids"] or row.get("runtime_ids") != protocol["runtime_ids"]:
        raise ValueError("wrong actor/model/runtime binding")
    n=len(row["observations"])
    if row.get("calls") != expected_calls(n):raise ValueError("actual actor call count mismatch")
    if row.get("base_port_state_matches") is not True:raise ValueError("original base port must match independent actor")
    for key in ("scores","prequential_log_loss"):
        if set(row.get(key,{})) != set(ACTORS):raise ValueError("wrong actor set")
        if any(not math.isfinite(v) for v in row[key].values()):raise ValueError("nonfinite actor result")
    for actor in ACTORS:
        loss=row["prequential_log_loss"][actor]
        if not 0 <= loss/n <= protocol["per_observation_nll_upper"][actor]:raise ValueError("loss outside frozen probability support")


def aggregate(records, protocol, look, expected_inputs):
    if (type(look) is not int or look not in LOOKS or protocol["looks"] != list(LOOKS)
            or protocol["seed_base"] != SEED_BASE or protocol["bounds_per_look"] != BOUNDS_PER_LOOK
            or protocol["alpha_total"] != ALPHA or protocol["delta_per_bound"] != DELTA
            or protocol["scenarios"] != [[f,[list(p) for p in phases],list(s)] for f,phases,s in SCENARIOS]):
        raise ValueError("prespecified protocol mismatch")
    if len(records) != 2*look*len(SCENARIOS) or len(expected_inputs) != len(records):
        raise ValueError("complete cumulative look required")
    grouped={name:{} for name,_,_ in SCENARIOS}
    for row in records:
        key=(row["family"],row["pair"],row["mirror"])
        if key not in expected_inputs:raise ValueError("undeclared input identity")
        validate_record(row,expected_inputs[key],protocol,look)
        pair=grouped[row["family"]].setdefault(row["pair"],{})
        if row["mirror"] in pair:raise ValueError("duplicate mirror record")
        pair[row["mirror"]]=row
    counts,losses,metrics,finite,statistical={},{},{},{},{}
    overall,new_accuracy,new_nll=[],[],[]
    for index,(name,_,_) in enumerate(SCENARIOS):
        pairs=grouped[name]
        if set(pairs) != set(range(look)):raise ValueError("incomplete pair set")
        count={a:0 for a in ACTORS}
        loss={a:[] for a in ACTORS}
        family_differences=[]
        comparator="hcsn_fast" if index < 6 else "base"
        threshold=.05 if index < 6 and name.startswith("static") else -.02
        for pair in pairs.values():
            if set(pair) != {-1,1}:raise ValueError("incomplete dependent mirror pair")
            a,b=pair[1],pair[-1]
            if (a["label"] != -b["label"] or a["seed"] != b["seed"]
                    or b["observations"] != a["observations"].translate(str.maketrans("+-","-+"))):
                raise ValueError("mirror dependency mismatch")
            compared,base_difference,nll_difference=0.,0.,0.
            for row in pair.values():
                correct={actor:int((1 if row["scores"][actor] > 0 else -1) == row["label"]) for actor in ACTORS}
                for actor in ACTORS:
                    count[actor] += correct[actor]
                    loss[actor].append(row["prequential_log_loss"][actor]/len(row["observations"]))
                compared += (correct["renewal"]-correct[comparator])/2
                base_difference += (correct["renewal"]-correct["base"])/2
                nll_difference += (row["prequential_log_loss"]["base"]-row["prequential_log_loss"]["renewal"])/(2*len(row["observations"]))
            family_differences.append(compared)
            overall.append(base_difference)
            if index >= 6:
                new_accuracy.append(base_difference)
                new_nll.append(nll_difference)
        bound=lower_bound(family_differences,-1.,1.,DELTA)
        key="family:"+name
        metrics[key]=dict(bound,comparator=comparator,threshold=threshold,strict=False)
        finite[key]=bound["mean"] >= threshold
        statistical[key]=bound["lower"] >= threshold
        counts[name]=count
        losses[name]={actor:math.fsum(values)/len(values) for actor,values in loss.items()}
    triples=(("overall_accuracy",overall,-1.,1.,True),
        ("new_four_accuracy",new_accuracy,-1.,1.,False),
        ("new_four_nll",new_nll,-protocol["per_observation_nll_upper"]["renewal"],
            protocol["per_observation_nll_upper"]["base"],True))
    for key,values,lo,hi,strict in triples:
        bound=lower_bound(values,lo,hi,DELTA)
        metrics[key]=dict(bound,comparator="base",threshold=0.,strict=strict)
        finite[key]=bound["mean"] > 0 if strict else bound["mean"] >= 0
        statistical[key]=bound["lower"] > 0 if strict else bound["lower"] >= 0
    result=decision(finite,statistical,look,list(LOOKS))
    result.update(schema="hepta.renewal-confirmatory-look.v1",status="completed",
        pairs_per_family=look,records=len(records),independent_pairs=look*len(SCENARIOS),
        counts_by_family=counts,mean_per_observation_nll_by_family=losses,
        bounds=metrics,finite_checks=finite,statistical_checks=statistical,
        alpha_total=ALPHA,bounds_per_look=BOUNDS_PER_LOOK,delta_per_bound=DELTA,
        simultaneous_all_looks_coverage=True,promotion_eligible=result["all_statistical_gates"],
        production_adoption=False,gradient_steps=0,optimizer_steps=0,gpu_training=False,
        numeric_forward_calls=sum(r["calls"]["base_forward"]+r["calls"]["renewal_forward"] for r in records),
        numeric_forecast_calls=sum(r["calls"]["base_forecast"]+r["calls"]["renewal_forecast"] for r in records),
        numeric_component_forward_calls=sum(r["calls"]["base_forward"]+r["calls"]["renewal_embedded_base_forward"]+r["calls"]["renewal_component_forward"] for r in records),
        numeric_component_forecast_calls=sum(r["calls"]["base_forecast"]+r["calls"]["renewal_embedded_base_forecast"]+r["calls"]["renewal_component_forecast"] for r in records),
        direct_fast_core_calls=sum(r["calls"]["hcsn_fast_forward"] for r in records),
        full_clock_organ_calls=0)
    return result
