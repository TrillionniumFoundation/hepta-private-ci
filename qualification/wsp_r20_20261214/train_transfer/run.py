"""Post-unsealing comparison on an already used UTC day. No policy search on that day."""
from fit_old import jc, fn, check, np, Path, R20, ORDER, OLD, reproduce, json, hashlib, sys
from types import SimpleNamespace
from dataclasses import replace
import csv
import bi5_r13 as b
import replay

CLOCKS = "YWXZA"
DAY_SHA = "64b555ce3c7b26604fcf6518ee2aaf3e4d0cd2a010f67845d928f38dd297a625"
OLD_SHA = "64238ba1fb9af6183df4af18aded1b0a1569be520d143ffd1f97b2ccb9d924f2"
KEYS = ("cash","day_lo","day_hi","hour_lo","holes","calls","puts")


def feature_blocks(x, model):
    """The retained historical columns, without supplying even dummy price scores."""
    check(model.variant == "drop_price")
    a = (x.time[x.idx] % jc.DAY / jc.DAY) * (2*np.pi)
    j = (x.idx % 4)*np.pi*.5
    e = np.c_[x.code//2, x.post[:,0], np.log(x.post[:,2].clip(1e-12)), x.cost, np.log1p(x.age),
              np.cos(a),np.sin(a),np.cos(2*a),np.sin(2*a),np.cos(j),np.sin(j)]
    mean, std, rms = model.norm
    e = ((e-mean[3:])/std[3:]).clip(-4,4)
    o = ((2*(x.code%2)-1.)/rms[-1]).clip(-4,4)[:,None]
    i,j = np.triu_indices(e.shape[1])
    even = np.c_[np.ones(len(e)),e,e[:,i]*e[:,j]/np.sqrt(18.),o*o/np.sqrt(18.)]
    odd = np.c_[o,o*e/np.sqrt(18.)]
    check((even.shape[1],odd.shape[1]) == (79,12), "encoder")
    return even, odd


def score_table(x,model):
    even,odd=feature_blocks(x,model)
    table = np.zeros((len(x.time),258,2))
    for col,(features,weights) in enumerate(((even,model.mean),(odd,model.side))):
        if isinstance(weights, tuple):
            table[x.idx,:,col] = np.tanh(features@weights[0]) @ weights[1]
        else:
            table[x.idx,:,col] = features@weights
    return table


def reflected(model):
    # Change the actual odd output matrix in an isolated copy; keep the hidden map fixed.
    if isinstance(model.side,tuple):
        return replace(model,side=(model.side[0],-model.side[1]))
    return replace(model,side=-model.side)


def play(x, table, pair):
    """One pass through four slots. Prior credit can be read only at a later eligible slot."""
    n = len(x.time)
    check(len(np.unique(x.dates)) == 1, "one date")
    act = np.zeros((12,n),dtype=np.int8)
    if pair is None:
        return act
    live = np.zeros(n,bool)
    live[x.idx] = True
    for scenario, (lag,fee) in enumerate(replay.SC):
        for start in range(0,n,4):
            first = None
            for j in range(start,start+4):
                if not live[j]:
                    continue
                if first is None:
                    common, odd = table[j,128]
                    gate = pair[0]
                else:
                    check(x.time[j] > x.time[first]+311000, "immature credit")
                    g,c = x.pay[first,lag]
                    credit = act[scenario,first]*g-c-fee
                    if not np.isfinite(credit):
                        break
                    edge = (4 if credit >= 0 else -4)-credit
                    knot = edge/jc.G**(j-first)
                    branch = table[j,:129] if credit >= 0 else table[j,129:]
                    common, odd = [np.interp(knot,jc.GRID,w) for w in branch.T]
                    gate = pair[1]
                if not odd or common+abs(odd)+gate <= 0:
                    continue
                act[scenario,j] = int(np.sign(odd))
                if first is not None:
                    break
                first = j
    check(not np.any(act[:,~live]) and abs(act).reshape(12,-1,4).sum(2).max() <= 2, "support")
    return act


def scores(x, a, cached, by_condition):
    key = a.tobytes()
    if key not in cached:
        r = np.array([replay.score(act,x.pay,lag,fee) for act,(lag,fee) in zip(a,replay.SC)])
        hours = jc.totals(x,a.T.reshape(1,-1,4,12))[0].sum(0)
        np.testing.assert_allclose(r[:,[0,3,4]],hours[:,[0,1,3]],atol=1e-11,rtol=0)
        frozen = np.array([replay.score(a[5],x.pay,l,f) for l,f in replay.SC])
        by_condition[key] = (r,frozen)
        def passes(q, i):
            return int(np.sum((q[:,4]==0)&(q[:,0]>0)&(q[:,i]>0)))
        row = dict(zip(KEYS,r[5].tolist()))
        for name in ("holes","calls","puts"):
            row[name] = int(row[name])
        # Use the same summation order on both ends of a complete interval.
        row.update(hour_hi=hours[5,2] if row["holes"] else row["hour_lo"],
                   worst_cash=r[:,0].min(), worst_day=r[:,1].min(),
                   worst_hour=r[:,3].min(), max_holes=int(r[:,4].max()), pass_hour=passes(r,3),
                   pass_day=passes(r,1), fixed_hour=passes(frozen,3), fixed_day=passes(frozen,1),
                   feedback_changes=int(np.count_nonzero(a!=a[5])))
        cached[key] = row
    return cached[key]


def compare_clock(name,x,nets,offsets,previous):
    actions = {}
    tables = {}
    stress = {}
    by_condition = {}
    move_count = 0
    for model_name, model in nets.items():
        plain = score_table(x,model)
        tables[model_name] = plain
        if model_name in ORDER:
            np.testing.assert_allclose(plain,fn.evaluate_features(x,model),atol=1e-13,rtol=0)
        for side in ("full","flip"):
            table = plain if side=="full" else score_table(x,reflected(model))
            check(np.array_equal(table[:,:,0],plain[:,:,0]), "preserve even stream")
            check(np.array_equal(table[:,:,1],plain[:,:,1]*(-1 if side=="flip" else 1)), "reflect")
            # Independent archived path evaluator with the precomputed, unmoved score table.
            probe = SimpleNamespace(grid=jc.GRID,score=lambda z:plain.reshape(-1,4,258,2))
            for gate, pair in (("C",offsets[model_name][side]),("shared",fn.TRANSFER)):
                a = play(x,table,pair)
                check(np.array_equal(a, jc.decide(x,probe,pair,side).reshape(-1,12).T),
                      "archival action mismatch")
                move_count += a.size
                actions[(model_name,side,gate)] = a
    ref = actions["direct","flip","shared"]
    actions["wait","none","none"] = np.zeros_like(ref)
    for key,arm in ((("direct","flip","shared"),"transfer"),(("direct","full","shared"),"unflipped"),
                    (("direct","flip","C"),"grid_flip"),(("direct","full","C"),"primary")):
        ref_old = previous["arms"][arm]
        calculated = actions[key]
        old = fn.forward(x,tables["direct"],arm).reshape(-1,12).T
        check(np.array_equal(old,calculated), "old test arm")
        row = scores(x,calculated,stress,by_condition)
        np.testing.assert_allclose([row[k] for k in KEYS],ref_old["nominal"],rtol=0,atol=1e-11)
        check([row["pass_hour"],row["pass_day"],row["fixed_hour"]] ==
              [ref_old["passed"],ref_old["daily_passed"],ref_old["frozen_passed"]], "old count")
    rows = []
    detail = []
    stats = {}
    n = len(x.time)
    for (method,side,gate),a in actions.items():
        baseline = actions["direct",side,gate] if method!="wait" else ref
        extra = dict(changed_vs_transfer=int(np.count_nonzero(a!=ref)),
                     changed_vs_transfer_nominal=int(np.count_nonzero(a[5]!=ref[5])),
                     changed_vs_direct=int(np.count_nonzero(a!=baseline)) if method!="wait" else None,
                     active_slots=int(np.count_nonzero(a)))
        row = dict(clock=name,model=method,sign=side,gate=gate,
                   **scores(x,a,stress,by_condition),**extra)
        rows.append(row)
        for mode,scored in zip(("feedback","fixed"),by_condition[a.tobytes()],strict=True):
            for (lag,fee),values in zip(replay.SC,scored,strict=True):
                detail.append(dict(clock=name,model=method,sign=side,gate=gate,scenario=mode,
                                   lag_ms=b.LAGS[lag],fee=fee,**dict(zip(KEYS,values))))
    # These targets are used only after producing every decision and payment above.
    y = jc.outcome(x)
    m,d = jc.target(y,jc.GRID)
    fresh = .5*(y[:,0]-y[:,1])
    for method,table in tables.items():
        pred = table[x.idx]
        stats[method] = dict(max_table_delta=float(abs(table-tables["direct"]).max()),
                             fresh_zero_mse=float(np.mean(fresh**2)),
                             fresh_signed_mse=float(np.mean((pred[:,128,1]-fresh)**2)),
                             fresh_flipped_mse=float(np.mean((-pred[:,128,1]-fresh)**2)),
                             all_credit_mse=float(np.mean((pred[:,:,0]-m)**2+(pred[:,:,1]-d)**2)),
                             all_credit_flipped_mse=float(np.mean((pred[:,:,0]-m)**2+(-pred[:,:,1]-d)**2)),
                             matched_comparisons=4*12*n,
                             changed_vs_direct=int(sum(r["changed_vs_direct"] for r in rows
                                                       if r["model"]==method)))
        if method in ORDER:
            check(stats[method]["changed_vs_direct"] == 0, "linear action mismatch")
    return rows,detail,dict(slots=n,states=len(x.idx),paths=len(stress),
                      checked_actions=move_count, vs_direct=stats)


def run(path,dayfolder,out,details=None):
    nets,p,summary,timings = reproduce(path)
    for net in nets.values():
        for group in ("B","C","F"):
            x = p[group]
            np.testing.assert_allclose(score_table(x,net),net.score(x).reshape(-1,258,2),rtol=0,atol=1e-12)
    # Only after historical reproduction do we open the new day.
    data,audit = b.build(dayfolder)
    signature = b"".join(bytes.fromhex(audit["hours"][str(h)]["sha256"]) for h in range(5,16))
    check(hashlib.sha256(signature).hexdigest() == DAY_SHA, "new date archive")
    origin = R20/"chronology/dec14.json"
    check(jc.sha(origin) == OLD_SHA, "original comparison")
    previous = json.loads(origin.read_text())
    summary["new_date"] = audit["utc"]
    summary["day_digest"] = DAY_SHA
    summary["clocks"] = {}
    report,detail=[],[]
    for clock in CLOCKS:
        x = fn.unpack(data[clock])
        check(x.time.min() > p["F"].time.max()+311000 and x.price.size==0,"exposure")
        rows,breakdown,result = compare_clock(clock,x,nets,summary["offsets"],previous["clocks"][clock])
        summary["clocks"][clock] = result
        report.extend(rows)
        detail.extend(breakdown)
    check(len(report)==145 and len(detail)==3480,"incomplete comparison")
    import io
    buf=io.StringIO(newline="")
    w=csv.DictWriter(buf,list(detail[0]))
    w.writeheader()
    w.writerows(detail)
    raw=buf.getvalue().encode()
    summary["scenario_rows"]=len(detail)
    summary["scenario_csv_sha256"]=hashlib.sha256(raw).hexdigest()
    if details is not None:
        details.write_bytes(raw)
    out.mkdir(parents=True,exist_ok=True)
    with (out/"day.csv").open("w",newline="") as fp:
        writer=csv.DictWriter(fp,list(report[0]))
        writer.writeheader()
        writer.writerows(report)
    for filename,obj in (("check.json",summary),("timing.json",timings)):
        (out/filename).write_text(json.dumps(obj,allow_nan=False,indent=2)+"\n")
    print("Aggregate rows",len(report),"scenario rows",len(detail))


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("assertions required by upstream code")
    run(*(Path(q) for q in sys.argv[1:]))
