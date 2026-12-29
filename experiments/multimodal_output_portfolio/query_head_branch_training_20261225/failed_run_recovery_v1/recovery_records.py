"""Exact saved ownership, complete journals, head snapshots and numeric-return groups."""
from collections import Counter
import json
from retained_arrays import digest, identity, layout, same
import recovery_pins as p


def anchor(originals):
    raw = originals.raw["qualified_input/data/ANCHOR.npz"]
    if identity(raw) != p.ANCHOR:
        raise ValueError("The complete qualified derived anchor differs")
    a = originals.arrays("qualified_input/data/ANCHOR.npz")
    for name, shape in p.MODEL_SHAPES.items():
        layout(a[name], shape)
    if sum(len(a[name].values) for name in p.MODEL_SHAPES) != 847:
        raise ValueError("Frozen model words")
    prior = digest("observation400.prior", (("w", a["prior_weight"]), ("b", a["prior_bias"])))
    channel = digest("observation400.channel", (("w", a["channel_weight"]), ("b", a["channel_bias"])))
    seal = digest(p.PROFILE+prior+channel,
        [(name,a[name]) for name in p.MODEL_SHAPES]+[("mean",a["mean"]),
        ("prior_w",a["prior_weight"]),("prior_b",a["prior_bias"]),
        ("channel_w",a["channel_weight"]),("channel_b",a["channel_bias"])])
    if (seal != p.ANCHOR_SEAL or a["hard_reference_ce"].values != (p.HARD_REFERENCE,)
            or originals.qualification["anchor"] != p.ANCHOR
            or originals.qualification["anchor_seal"] != p.ANCHOR_SEAL
            or originals.qualification["hard_reference_ce"] != p.HARD_REFERENCE):
        raise ValueError("Immutable anchor or original hard CE")
    return a


def head_seal(blocks, kind):
    if set(blocks) != {"weight","bias"} or kind not in ("baseline","query","static"):
        raise ValueError("Head layout/family")
    layout(blocks["weight"], (8,42));layout(blocks["bias"], (42,))
    if any(abs(x)>1 for x in blocks["weight"].values) or any(abs(x)>2 for x in blocks["bias"].values):
        raise ValueError("Saved head box")
    return digest(p.PROFILE+p.ANCHOR_SEAL+kind, (("weight",blocks["weight"]),("bias",blocks["bias"])))


def cover(originals, log):
    rows = originals.rows
    entered = {scope:Counter() for scope in p.SCOPES}
    pending = {};return_rows = [];extra_rows = []
    for row in rows:
        phase = row["phase"]
        if phase == "before_call":
            scope, kind = row["scope"], row["kind"]
            if scope in pending or row["entered_before"] != dict(entered[scope]):
                raise ValueError("Before-call ledger")
            pending[scope] = (kind,row["label"])
            entered[scope][kind] += 1
        elif phase == "returned_call":
            scope,kind = row["scope"],row["kind"]
            if pending.pop(scope,None) != (kind,row["label"]):
                raise ValueError("Return has no exact prior call")
            if row["entered"] != dict(entered[scope]) or row["completed"] != row["entered"]:
                raise ValueError("Completed local ledger")
            saved = row["original"]
            if saved["scope"] != scope or saved["kind"] != kind or saved["label"] != row["label"] or not saved["bytes_retained"]:
                raise ValueError("Return ownership")
            raw = originals.raw["science/data/"+saved["path"]]
            if identity(raw) != {key:saved[key] for key in ("bytes","sha256")}:
                raise ValueError("Return words")
            originals.returned(row)
            return_rows.append(row)
        elif phase == "retained_arrays":
            raw = originals.raw["science/data/"+row["path"]]
            if identity(raw) != {key:row[key] for key in ("bytes","sha256")}:
                raise ValueError("Explicit array words")
            originals.arrays("science/data/"+row["path"])
            extra_rows.append(row)
    counts = dict(sum(entered.values(),Counter()))
    summary = {"counts":counts,"returned_snapshots":len(return_rows),"extra_snapshots":len(extra_rows),
        "pending":pending,"scopes":{k:dict(v) for k,v in entered.items()}}
    log.event("complete_saved_operator_coverage_before_assert", **summary)
    if pending or counts != p.EXPECTED or len(return_rows)!=546 or len(extra_rows)!=330:
        raise ValueError("Saved operator coverage")
    for scope,old in zip(p.SCOPES,originals.failure["ledgers"]):
        if old["entered"] != dict(entered[scope]) or old["completed"] != old["entered"] or old["return_retention_failures"]:
            raise ValueError("Failure ledger binding")
    return summary


def groups(originals):
    scopes = ("static_preparation","query_training","static_training")
    pending = {s:{"head":{},"terminal":{},"implicit":{},"references":[]} for s in scopes}
    result = {s:[] for s in scopes}
    for row in originals.rows:
        if row["phase"] == "returned_call" and row["scope"] in scopes and row["kind"] in ("head","terminal","implicit"):
            group = pending[row["scope"]];kind,label=row["kind"],row["label"]
            if label in group[kind]:
                raise ValueError("Repeated member in saved evaluation")
            group[kind][label] = originals.returned(row)
            group["references"].append(row["original"])
        elif row["phase"] == "retained_arrays":
            for scope in scopes:
                if row["path"].endswith("_"+scope+"_evaluated_values.npz"):
                    group=pending[scope];group["values"]=originals.arrays("science/data/"+row["path"])
                    group["values_original"]=row
                    n=2 if scope=="query_training" else 1
                    if (set(group["head"])!={str(i) for i in range(n)}
                            or set(group["terminal"])!=set(group["head"])
                            or set(group["implicit"])!=({"0","1"} if n==2 else set())):
                        raise ValueError("Incomplete retained evaluation")
                    for event in range(n):
                        leaf=group["terminal"][str(event)]
                        if leaf["__type__"]!="observation_terminal.TerminalTape" or not same(leaf["outputs"],group["head"][str(event)]):
                            raise ValueError("Terminal/output binding")
                    layout(group["values"]["values"],(2,))
                    result[scope].append(group)
                    pending[scope]={"head":{},"terminal":{},"implicit":{},"references":[]}
    if [len(result[s]) for s in scopes] != [1,49,49] or any(pending[s]["references"] for s in scopes):
        raise ValueError("Complete 99 retained evaluations")
    return result


def gradient_coverage(originals, scope, log):
    returns=[r for r in originals.rows if r["phase"]=="returned_call" and r.get("scope")==scope and r["kind"]=="head_reverse"]
    extras=[r for r in originals.rows if r["phase"]=="retained_arrays" and r["path"].endswith("_"+scope+"_returned_head_gradient.npz")]
    if len(returns)!=16 or len(extras)!=16:
        raise ValueError("The 16 complete head gradients are required")
    records=[]
    for call,extra in zip(returns,extras):
        returned=originals.returned(call);arrays=originals.arrays("science/data/"+extra["path"])
        if set(returned)!={"weight","bias"} or set(arrays)!={"weight","bias","terminal_utility_credit"}:
            raise ValueError("Gradient return layout")
        if not all(same(returned[k],arrays[k]) for k in returned) or call["sequence"]>=extra["sequence"]:
            raise ValueError("Copied gradient differs from actual complete return")
        layout(returned["weight"],(8,42));layout(returned["bias"],(42,))
        layout(arrays["terminal_utility_credit"],(2,2 if scope=="query_training" else 1))
        records.append({"return":call["original"],"copy":extra,"gradient_words":378})
    log.event("saved_gradient_coverage",scope=scope,records=records,new_reverse_calls=0)
    return records
