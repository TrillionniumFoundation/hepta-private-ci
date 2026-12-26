"""Controlled numerical population. Outcome selection runs in a different process."""
from pathlib import Path

from room_data import check,encode
from site_native import Q,keep
from bikes_native import model,pin


def geometry(deps,features):
    return [deps.exact.exact_phi_from_retained_weights(row["x"],row["weights"]) for row in features]


def credit(deps,method,rows,observed,features,y):
    values = [dict(id=str(r["row"]),score_q24=o["scores"][0],target=label,phi_q24=f["phi"])
              for r,o,f,label in zip(rows,observed,features,y,strict=True)]
    rotated = method=="shuffled_credit"
    if rotated:
        shifted = deps.exact.shifted_credit(values)
    records = []
    for j,(r,f) in enumerate(zip(values,features,strict=True)):
        origin = features[(j+1)%16] if rotated else f
        if method=="last_row":
            phi = deps.exact.last_row_credit_from_retained_weights(f["x"],f["weights"])
        elif rotated:
            phi = shifted[j]["phi_q24"]
            check(shifted[j]["residual_source_id"]==r["id"] and
                  shifted[j]["credit_source_id"]==values[(j+1)%16]["id"] and
                  phi==origin["phi"],"credit permutation")
        else:
            check(method=="hia_local","credit arm")
            phi = f["phi"]
        records.append(dict(phi=phi,score=r["score_q24"],label=r["target"]*Q,
                            source_id=f["source_id"],eligibility_id=origin["eligibility_id"]))
    return records


def train(h,arm,seed,generation,previous,rows,y,settings,deps,folder):
    check(len(rows)==len(y)==256 and set(y)<={0,1},"training view")
    base = previous["theta"]
    if arm=="frozen":
        return previous,dict(steps=0)
    def new(key,theta):
        return model(arm,seed,f"g{generation}-{key}",theta)
    prefix = f"train{generation}"
    if arm=="box_lsq":
        features = h.features(rows,previous,None,[prefix,pin(previous),pin(rows)])
        phi = geometry(deps,features)
        solver = deps.box.fit_box(deps,phi,y,base)
        keep(folder/"bvls.json",encode(solver))
        theta = solver["theta_q24"]
        if theta is None:
            check(solver["status"]=="FAILED_NO_CANDIDATE","BVLS failure")
            return None,dict(steps=1,status=solver["status"],reason=solver.get("reason"))
        return new("box",theta),dict(steps=1,status=solver["status"])

    reverse = deps.reverse.ReverseMode(deps) if arm=="reverse_mode" else None
    exact = deps.exact
    current = previous
    history = []
    gradient_max = 0.
    epochs = 2 if arm=="two_sided" else 4
    for epoch,order in enumerate(settings["permutations"][:epochs]):
        check(sorted(order)==list(range(256)),"permutation")
        for batch in range(16):
            step = len(history)
            tag = f"{prefix}-{step:02d}"
            ids = order[16*batch:16*batch+16]
            x = [rows[i] for i in ids]
            labels = [y[i] for i in ids]
            a = current["theta"]
            if arm=="two_sided":
                d = settings["two_sided_directions"][epoch][batch]
                points = exact.two_sided_points(a,d)
                models = [new(f"s{step}-{sign}",v) for sign,v in zip(("plus","minus"),points,strict=True)]
                _,observed = h.physical(tag,x,models)
                losses = [exact.half_squared_objective([v["scores"][j] for v in observed],
                                                        labels,z,base) for j,z in enumerate(points)]
                theta = exact.two_sided_update(a,d,*losses)
            else:
                _,observed = h.physical(tag,x,[current])
                features = h.features(x,current,observed,h.batches[-1])
                if reverse is not None:
                    phi = geometry(deps,features)
                    ret = reverse.step(phi,labels,a,base,[v["scores"][0] for v in observed])
                    keep(folder/(tag+"-autograd.json"),encode(ret))
                    theta = ret["theta_after_q24"]
                    actual = list(map(float.fromhex,ret["gradient_float64_hex"]))
                    ref = deps.baseline.independent_float_gradient(
                        deps.baseline.fraction_float64_rows(phi),labels,
                        [v/Q for v in a],[v/Q for v in base])["gradient"]
                    gradient_max = max(gradient_max,max(abs(t-s) for t,s in zip(actual,ref,strict=True)))
                    check(gradient_max<1.e-12,"reverse derivative")
                else:
                    records = credit(deps,arm,x,observed,features,labels)
                    theta = h.plasticity(f"{arm}-{seed}-{tag}",current,previous,records)
            candidate = new(f"step{step+1}",theta)
            event = dict(step=step,head=pin(current),batch=ids,reader=h.batches[-1],candidate=candidate,
                         returned=len(h.calls))
            keep(folder/(tag+".json"),encode(event))
            history.append(event)
            current = candidate
    count = 16*epochs
    check(len(history)==count and (reverse is None or
          reverse.gradient_attempts==reverse.gradient_returns==count),"method completion")
    return current,dict(steps=count,trajectory=pin(history),gradient_max=gradient_max)
