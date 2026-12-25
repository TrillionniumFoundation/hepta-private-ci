"""Independent recovery of frozen input and packet digests, labels and scalar PRICE scores.

The protected NPZ caches are required only in --private mode. Never emits a
quote, hidden coordinate, individual target or individual logit.
"""
import argparse
import base64
from bisect import bisect_left, bisect_right
import csv
from datetime import datetime, timezone
from hashlib import sha256
import itertools
import json
import math
from pathlib import Path
import sys

import price_transfer as ft
from price_transfer import np, require

CLOCKS = {11: "YWXZ", 14: "YWXZA"}
SCHEDULE = {"Y":(6,15,524000), "W":(13,14,127000), "X":(13,14,557000),
            "Z":(6,12,173000), "A":(6,15,450000)}
HOUR = 3600000
HERE = Path(__file__).resolve().parent
# Evidence pin recorded after receipt, not part of the initial choice of arms.
RECEIPT_SHA = "50231aa2b6198c9ed85c0d7bdfcedaa3b3d7847a1ffc20a07f8b7deb76d0bbc4"
SOURCES = {
    "price_transfer.py": "e41009fd1fff41027d5f46827417e821142abd4f74ba1ce4607cd7380fecc047",
    "check_bi5.py": "e7b83a338bc9b59673c88f22bb0271b006ecab7c9c26678ac9f81dda509f642e",
    "PRICE_LOCK.md": "29003d43c28efa6054c26ecb73a261f5a826db24f38eede71ce571b990203e92",
    "hours.json": "1ce2aaad8937b41976e473177ae914b2a90b2517614cc22aeedadc36e05c363b",
}


def pack(obj):
    return json.dumps(obj, separators=(",",":"), allow_nan=False).encode()


def encoded(data):
    return base64.b64encode(data).decode("ascii")


def verified_inputs(ref, ticks):
    for name, pin in SOURCES.items():
        require(ft.digest(HERE/name)==pin, "changed local protocol or source")
    for name, pin in ft.PINS.items():
        require(ft.digest(ref/name)==pin, "historical evidence")
    cdir = (ref/"WSP12/hold").resolve()
    sys.path.insert(0, str(cdir))
    import public_tick_contract as contract
    require(Path(contract.__file__).resolve()==cdir/"public_tick_contract.py", "contract")
    hours = json.loads((HERE/"hours.json").read_bytes())
    receipts = {h["path"]:h for h in hours}
    require(len(receipts)==len(hours)==22, "hours")
    for day in CLOCKS:
        day_hash = sha256()
        for h in range(5,16):
            key = f"2026/11/{day}/{h:02}h_ticks.bi5"
            record = receipts[key]
            ts = datetime.fromisoformat(record["observed"])
            require(ts.tzinfo is not None and ts > datetime(2026,12,day,h+1,tzinfo=timezone.utc),
                    "acquisition must postdate the archived hour")
            data = (ticks/key).read_bytes()
            require(len(data)==record["bytes"] and sha256(data).hexdigest()==record["sha256"],
                    "hour changed")
            day_hash.update(sha256(data).digest())
        require(day_hash.hexdigest()==ft.DAY_HASH[day], "day mismatch")
    return contract


def contract_inputs(ref, ticks, legacy, day, classify):
    # All clocks independently scanned under the original R12 sampling rules.
    rows, classes, hashes, groups = [], {}, {}, []
    epoch = int(datetime(2026,12,day,tzinfo=timezone.utc).timestamp()*1000)
    sample = np.load(ref/"R13/control/sample.npz",allow_pickle=False)
    for h in range(5,16):
        raw = (ticks/f"2026/11/{day}/{h:02}h_ticks.bi5").read_bytes()
        hashes[f"{day}-{h:02}"] = sha256(raw).hexdigest()
        events, _ = legacy.decode_hour(raw,epoch+h*HOUR)
        groups.extend(legacy.group_timestamps(events))
    times = [g.event_ms for g in groups]
    for name in CLOCKS[day]:
        lo,hi,offset = SCHEDULE[name]
        anchors = []
        labels = []
        entries = []
        marks = []
        for s in range(4*(hi-lo+1)):
            q = epoch+lo*HOUR+offset+s*900000
            marks.append(q)
            i = bisect_left(times,q-900000)
            try:
                trail = legacy.select_history(groups[i:bisect_right(times,q)],q)
            except legacy.ContractError:
                continue
            require(trail[-1].event_ms <= q, "lookahead")
            entries.append([s,q,[[g.event_ms-q,g.bid_int,g.ask_int] for g in trail]])
            anchors.append(trail[-1].event_ms)
            if classify:
                try:
                    target = legacy.label_outcome(groups[i:bisect_right(times,q+360000)],trail)
                    labels.append(target["primary_operational_class"])
                except legacy.ContractError:
                    labels.append(-1)
        record = dict(day=day,clock=name,rows=entries)
        ids = np.array([r[0] for r in entries])
        truth = None
        if day == 11:
            t = sample[name+"_t"]
            ix = sample[name+"_ix"]
            keep = np.isin(t,marks)
            sel = keep[ix]
            require(np.array_equal(t[keep],marks) and
                    np.array_equal((keep.cumsum()-1)[ix[sel]],ids) and
                    np.array_equal(t[ix[sel]]-sample[name+"_age"][sel],anchors), "old clock")
            truth = sample[name+"_z"][sel]
            record["ref"] = encoded(truth.astype("<f4").tobytes())
        classes[name] = (ids,np.asarray(anchors),np.asarray(labels,dtype=int),truth)
        rows.append(record)
    return classes, rows, hashes


def request(ref, groups, hashes):
    source = ref.parent/"Hepta_WSP_Pocket4_20261210/run/question.json"
    require(ft.digest(source)=="dcc85d554919976c8f5340f5c5e759f67400987fbf542fe7afc4d3037d70fbb1",
            "question identity")
    document = dict(schema="wsp20.price.1", support=ft.SUPPORT.tolist(),
                    sample=ft.PINS["R13/control/sample.npz"], question=json.loads(source.read_bytes()),
                    groups=groups,files=hashes)
    require(sha256(pack(document)).hexdigest()==ft.REQUEST_SHA, "independent request hash")
    require(sum(len(g["rows"]) for g in groups)==204, "request support")


def cache_packet(cache, receipt, day, name, data):
    ix, anchors, _, truth = data
    m = receipt["groups"][str(day)+name]
    n = len(ix)
    require(m["n"]==n and np.array_equal(cache["support"],ft.SUPPORT), "sensor coverage")
    arrays = {}
    for key,dtype,shape in (("ix","<i8",(n,)), ("anchor_ms","<i8",(n,)), ("z","<f4",(n,7)),
                            ("base","<f8",(n,7)), ("HA","<f8",(n,7)), ("H","<f4",(n,7,8))):
        arr = cache[name+"_"+key]
        require(arr.shape==shape and arr.dtype==np.dtype(dtype) and np.isfinite(arr).all(),
                "shape or dtype")
        arrays[key] = arr
    require(np.array_equal(arrays["ix"],ix) and np.array_equal(arrays["anchor_ms"],anchors),
            "anchor identity")
    if day==11:
        err = float(abs(arrays["z"]-truth).max())
        require(err<1e-4 and err==m["reference_max_abs"], "old raw score drift")
    else:
        require(m["reference_max_abs"] is None, "future reference not allowed")
    packet = dict(day=day,clock=name,request=ft.REQUEST_SHA,reference_max_abs=m["reference_max_abs"],
                  readout_max_abs=m["readout_max_abs"],batch_sha256=m["batch_sha256"],
                  arrays={k:encoded(v.tobytes()) for k,v in arrays.items()})
    require(sha256(pack(packet)).hexdigest()==m["packet"], "transport packet digest")
    return arrays


def manual_outputs(arrays, c, edits):
    # Scalar summation of the original and eight delta readouts. Both controls
    # are computed from the same unrounded source as the main qualification.
    base, proj, hidden = (arrays[k] for k in ("base","HA","H"))
    outputs = {"source": base+float(c.B)*proj,
               "early177":np.tile([math.log(p) for p in c.hist],(len(base),1))}
    outputs["external_quarter"] = outputs["source"]/4
    outputs["external_eighth"] = outputs["source"]/8
    for arm,(delta,scale) in edits.items():
        logits = np.empty_like(base)
        for index in np.ndindex(base.shape):
            terms = [float(base[index]), float(scale)*float(proj[index])]
            terms.extend(float(scale)*float(h)*float(u) for h,u in zip(hidden[index],delta,strict=True))
            logits[index] = math.fsum(terms)
        outputs[arm] = logits
    return outputs


def scalar(y, logits, reference):
    known = np.flatnonzero(y>=0)
    pairs = []
    for i,j in itertools.combinations(known,2):
        a,b = y[i],y[j]
        if a!=b:
            loss = math.log1p(math.exp(logits[i,b]+logits[j,a]-logits[i,a]-logits[j,b]))
            pairs.append(loss)
    nll = math.fsum(math.log(math.fsum(math.exp(v-logits[i,y[i]]) for v in logits[i]))
                    for i in known)/len(known)
    selected = logits.argmax(1)
    top = reference.argmax(1)
    hits = int(sum(selected[i]==y[i] for i in known))
    return dict(known=len(known),pairs=len(pairs),hits=hits,top1=hits/len(known),nll=nll,
                pair_loss=math.fsum(pairs)/len(pairs) if pairs else None,
                flips_all=int(sum(selected!=top)),flips_known=int(sum(selected[known]!=top[known])),
                lost_hits=int(sum((top==y)&(selected!=top))))


def compare(reported, measured):
    worst = 0.
    for k,v in measured.items():
        if v is None:
            require(reported[k]=="",k)
        elif isinstance(v,int):
            require(int(reported[k])==v,k)
        else:
            error = abs(float(reported[k])-v)
            require(error<1e-12,k)
            worst=max(worst,error)
    return worst


def sensitivity(y, outputs):
    """Post hoc missing-label check only. No refit, reordering or qualification use."""
    missing = np.flatnonzero(y<0)
    if len(missing)>4:
        return {"missing":len(missing), "enumerated":False}
    totals = {k:[] for k in outputs}
    i,j = np.triu_indices(len(y),1)
    for labels in itertools.product(range(7),repeat=len(missing)):
        target = y.copy()
        target[missing] = labels
        keep = target[i]!=target[j]
        u,v = i[keep],j[keep]
        a,b = target[u],target[v]
        require(len(u)>0, "pair sample")
        for name,z in outputs.items():
            m = z[u,a]-z[u,b]-z[v,a]+z[v,b]
            loss = np.logaddexp(0.,-m).mean()
            ce = np.mean(np.log(np.exp(z).sum(1))-z[np.arange(len(y)),target])
            totals[name].append([ce,loss])
    result = {}
    for edit in ("keep8","free7"):
        result[edit]={}
        for ref in ("source","early177","external_quarter","external_eighth",
                    edit+"_adam_pair",edit+"_adam_energy",edit+"_adam_ce"):
            diff = np.asarray(totals[edit])-np.asarray(totals[ref])
            result[edit][ref] = {"nll":[float(diff[:,0].min()),float(diff[:,0].max())],
                                "pair_loss":[float(diff[:,1].min()),float(diff[:,1].max())]}
    return dict(missing=len(missing),enumerated=True,completions=7**len(missing),
                edit_minus_reference=result)


def run(ref,ticks,private,results):
    legacy=verified_inputs(ref,ticks)
    c, registry, edits=ft.freeze(ref)
    rows, hashes=[],{}
    if private is not None:
        evidence = private/"price20_receipt.json"
        raw_receipt = evidence.read_bytes()
        require(sha256(raw_receipt).hexdigest()==RECEIPT_SHA, "unexpected device receipt")
        receipt = json.loads(raw_receipt)
        source = receipt["receipt"]
        require(source["adapter"]==sha256(c.a.raw).hexdigest() and
                source["parent"]==ft.PARENT_SHA and source["base"]==ft.BASE_SHA and
                source["request"]==ft.REQUEST_SHA and source["rows"]==204 and
                source["verified_after"] is True, "frozen forward identity")
        names = [str(day)+k for day,clocks in CLOCKS.items() for k in clocks]
        require(set(receipt["groups"])==set(names) and
                source["packets"]==[receipt["groups"][k]["packet"] for k in names],
                "packet order")
        audit = json.loads((results/"price_audit.json").read_bytes())
        require(audit["registry"]==registry and audit["request_sha256"]==ft.REQUEST_SHA,
                "registry binding")
        with (results/"price_dec14.csv").open() as f:
            all_rows=list(csv.DictReader(f))
        scores = {(r["clock"],r["arm"]):r for r in all_rows}
        require(len(scores)==len(all_rows)==60,"score support")
    n,err,err_edited,err_raw,err_metrics = 0,0.,0.,0.,0.
    coverage={}
    for day,clocks in CLOCKS.items():
        # Preflight without a private cache never computes 14 December labels.
        data,items,day_hashes=contract_inputs(ref,ticks,legacy,day,day==11 or private is not None)
        rows.extend(items)
        hashes.update(day_hashes)
        if day==14:
            request(ref,rows,hashes)
        if day==11 or private is not None:
            panels, checks = ft.raw_day(ticks, day, clocks)
            if day==11:
                old=ft.source_check(ref,panels)
        if private is not None:
            path=private/f"price20_{day}.npz"
            require(ft.digest(path)==receipt["arrays"][str(day)]==
                    audit["private_cache_sha256"][f"dec{day}"], "cache pin")
            cache=np.load(path,allow_pickle=False)
        for name in clocks:
            ids,anchors,y,truth=data[name]
            n += len(ids)
            if day==11 or private is not None:
                p,t,labels=panels[name]
                require(np.array_equal(ids,p["ix"]) and np.array_equal(anchors,t) and
                        np.array_equal(y,labels),"original contract disagreement")
            if private is None:
                continue
            public=audit[f"dec{day}"][name]
            require(all(public[k]==v for k,v in checks[name].items()), "published coverage")
            arrays=cache_packet(cache,receipt,day,name,data[name])
            z=manual_outputs(arrays,c,edits)
            old_z,raw,e=ft.predict(cache,name,p,t,c,edits)
            require(abs(e-receipt["groups"][str(day)+name]["readout_max_abs"])<1e-12,
                    "reported raw error")
            err_raw=max(err_raw,e)
            err=max(err,max(float(np.max(np.abs(z[k]-old_z[k]))) for k in z))
            require(err<1e-12,"scalar reconstruction")
            coverage[str(day)+name]=dict(states=len(ids),known=int((y>=0).sum()))
            if day==11:
                require(np.array_equal(old[name],truth) and
                        float(abs(raw-truth).max())==public["source_max_abs"]<1e-4,
                        "historical labels or source")
                if name=="Y":
                    mask=c.a.day==c.a.days[-1]
                    require(np.array_equal(c.a.y[mask],y),"Y targets")
                    for arm,(delta,beta) in edits.items():
                        v=c.A.copy()
                        v[ft.SUPPORT]+=delta
                        complete=np.einsum("nij,j->ni",c.a.Hcur[mask],c.a.w-c.a.p+beta*v)+c.a.bias
                        err_edited=max(err_edited,float(abs(complete-z[arm]).max()))
                    require(err_edited<1e-4, "old 768-D readout")
            else:
                for arm,logits in z.items():
                    measured=scalar(y,logits,z["source"])
                    err_metrics=max(err_metrics,compare(scores[name,arm],measured))
                if name=="Y":
                    bounds=sensitivity(y,z)
        if private is not None:
            cache.close()
    require(n==204,"state count")
    if private is None:
        return dict(mode="request_only", verified_hours=22, request_sha256=ft.REQUEST_SHA,
                    historical_classifications=83, request_states=n)
    return dict(mode="independent_replay", receipt_sha256=ft.digest(evidence),
                request_sha256=ft.REQUEST_SHA, verified_hours=22, packet_digests=9,
                original_contract_labels=n, coverage=coverage, scalar_score_rows=len(scores),
                max_f64_vs_device_f32=err_raw, max_old_full_vs_eight=err_edited,
                max_scalar_vs_vector_logit_error=err, max_scalar_vs_report_metric_error=err_metrics,
                posthoc_Y_sensitivity=bounds)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ref",type=Path)
    parser.add_argument("ticks",type=Path)
    parser.add_argument("--private",type=Path)
    parser.add_argument("--results",type=Path,default=HERE)
    args=parser.parse_args()
    print(json.dumps(run(args.ref,args.ticks,args.private,args.results),allow_nan=False,indent=2))
