"""Test whether later information changes the value of the final paid choice."""
import media as m
from media import np, json, sys, Path
from media_wire import replay


def design(x, pred, t, first):
    # No unbought decoder. Only base four, chosen first, cheap input summaries.
    prev = pred[0].copy()
    prev[first-1] = pred[1][first-1]
    im = x[t][:,4:104]
    au = x[t][:,104:144]
    def rms(z):
        return np.sqrt((z*z).mean(1))
    features = [au.mean(1), au.std(1), im.mean(1), im.std(1),
                rms(im-prev[2]), rms(im-prev[3][:,:100]),
                rms(au-prev[1].reshape(-1,24,40).mean(1)),
                rms(im-x[0][:,4:104]), rms(au-x[0][:,104:144]),
                rms(prev[first-1]-pred[0][first-1]),
                prev[0].max(1), pred[0][0].max(1)]
    z = np.column_stack(features)
    return np.c_[z,z*z]


def policies(a,x,p,values):
    fit, dev, test = [np.flatnonzero(s) for s in (a<48,(a>=48)&(a<64),a>=64)]
    all_ids = np.arange(len(a))
    def balanced(v):
        return np.mean([v[a==j].mean(0) for j in np.unique(a[dev])],0)
    eligible = [i for i,(u,v) in enumerate(m.PLANS) if u and v]
    fixed = eligible[int(balanced(values)[eligible].argmin())]
    first, second = m.PLANS[fixed]
    same = np.array([i for i in eligible if m.PLANS[i][0]==first])
    targets = values[:,same]-values[:,fixed,None]
    chosen = dict(fixed=np.full(len(a),fixed), stop=np.zeros(len(a),int))
    chosen["hindsight"] = same[targets.argmin(1)]
    tables = {}
    for t, key in [(1,"early"),(2,"late")]:
        visible = design(x,p,t,first)
        diff = m.ridge(visible,targets,fit,all_ids,.12)
        chosen[key] = same[diff.argmin(1)]
        tables[key] = diff
    # Strong precommitment comparator, select the entire pair at t0.
    z0 = m.features(x,p,0)
    initial = m.ridge(z0,values[:,eligible]-values[:,fixed,None],fit,all_ids,.15)
    chosen["initial"] = np.asarray(eligible)[initial.argmin(1)]
    return chosen, tables, test, first, second


def compare(a, values, choices, test):
    people = np.unique(a[test])
    avg = {k:np.array([values[a==actor,v[a==actor]].mean() for actor in people])
           for k,v in choices.items()}
    ce = {k:float(np.log(z.mean())/m.ETA) for k,z in avg.items()}
    boot = np.random.default_rng(619737).integers(len(people),size=(9999,len(people)))
    checks = {}
    for other in ("fixed","early","initial","stop"):
        base = avg[other]
        x = avg["late"]
        dist = np.log(x[boot].mean(1)/base[boot].mean(1))/m.ETA
        checks[other] = dict(delta=ce["late"]-ce[other], interval=np.quantile(dist,[.025,.975]).tolist(),
                             wins=int((x<base).sum()),
                             different=int(np.sum(choices["late"][test]!=choices[other][test])))
    return dict(actors=len(people), n=len(test), ce=ce, late_minus=checks,
                schedules={k:np.bincount(v[test],minlength=21).tolist() for k,v in choices.items()})


def verify_receipts(p, test, first, tables, choices, native):
    # Protocol audit only. t2 is revealed before committing the second readout.
    n = len(p[0][0])
    init = np.zeros((n,5))
    init[:,first] = -1.
    later = np.zeros((n,4,5))
    later[:,first-1,1:] = tables["late"]
    later[:,first-1,0] = tables["late"].max(1)+1.
    return replay(test,p,choices["late"],init,later,native)


def run(base, extra, native):
    # The reference holdout is never added to training, model selection or fitting.
    result = {}
    for split in ("reference","two_phrases"):
        if split == "reference":
            data, rows = m.load_cache(base)
        else:
            data, rows = m.load_cache(base,extra)
        for event in (True,False):
            a,x,p,y,w = m.banks(data,event)
            values,_,_ = m.costs(p,y,w)
            decisions, tables, test, first, second = policies(a,x,p,values)
            report = compare(a,values,decisions,test)
            report["fixed"] = [first,second]
            report["rows"] = rows
            if native:
                report["replay"] = verify_receipts(p,test,first,tables,decisions,native)
            result[split+("_event" if event else "_plain")] = report
    return result


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3] if len(sys.argv)>3 else None),
                     allow_nan=False))
