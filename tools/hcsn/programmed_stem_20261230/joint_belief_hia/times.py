"""After scoring, repeat the same frozen arithmetic on regular subsets. Times are not thresholds."""
from pathlib import Path
import sys,statistics
sys.path.insert(0,str(Path(__file__).resolve().parent))
from measure import *
def one(ix,x,cells,models,w):
    lengths=("features","pack","reference","native28","native10","gate28","gate10","reference_all","protected28","protected10")
    raw={key:[] for key in lengths}
    def high(x,h):
        return reference(h,x,w)[0]
    def execute(arm,x,h):
        j=0 if arm==28 else 1
        return models[arm].run(package(x,h))[:,48+j*2:50+j*2]
    h=features(cells,x)
    base=package(x,h)
    pre={k:models[k].run(base)[:,48+2*j:50+2*j] for j,k in enumerate(TYPES)}
    def selected(arm,x,h):
        return decide(execute(arm,x,h),arm,x.shape[1],x,h,w)[1]
    frozen=high(x,h)
    counts={}
    expected={}
    for k in TYPES:
        _,target,route=decide(pre[k],k,x.shape[1],x,h,w)
        need(np.array_equal(target>0,frozen>0))
        counts[str(k)]=int(route.sum())
        expected[str(k)]=target
    for rep in range(8):
        for key in lengths[rep:]+lengths[:rep]:
            tag=key[-2:]
            arm=int(tag) if tag in ("28","10") else None
            start=time.perf_counter_ns()
            if key=="features":out=features(cells,x)
            elif key=="pack":out=package(x,h)
            elif key=="reference":out=high(x,h)
            elif key=="reference_all":out=high(x,features(cells,x))
            elif key.startswith("native"):
                j=0 if arm==28 else 1
                out=models[arm].run(base)[:,48+2*j:50+2*j]
            elif key.startswith("gate"):out=decide(pre[arm],arm,x.shape[1],x,h,w)[1]
            else:out=selected(arm,x,features(cells,x))
            ns=time.perf_counter_ns()-start
            if key=="features":need(np.array_equal(h,out))
            elif key=="pack":need(np.array_equal(base,out))
            elif key.startswith("reference"):need(np.array_equal(frozen,out))
            elif key.startswith("native"):need(np.array_equal(pre[arm],out))
            else:need(np.array_equal(expected[tag],out))
            if rep:raw[key].append(ns)
    return dict(rows=len(x),symbols=digest(x.tobytes()),ns=raw,redirect=counts,
        median_per_row_us={name:round(statistics.median(v)/len(x)/1e3,3) for name,v in raw.items()})
def run():
    w,_,_,source=collect()
    cells=load()
    idx=np.array([[i,i+1] for i in range(0,16384,32)]).ravel()
    results=json.loads((D/"RESULTS.json").read_bytes())
    times=[]
    with tempfile.TemporaryDirectory(dir=B) as tmp:
        units={a:Native(tmp,source,(a,)) for a in TYPES}
        for a in TYPES:need(units[a].receipt==results["compiled"][str(a)])
        for i,_,x in panels():
            row=one(i,x[idx],cells,units,w)
            print(i,row["median_per_row_us"],row["redirect"],flush=True)
            times.append(row)
    overall={k:round(sum(statistics.median(t["ns"][k]) for t in times)/6144/1e3,3) for k in times[0]["ns"]}
    print(overall,flush=True)
    if sys.argv[1:]==["--write"]:
        with (D/"TIMES.json").open("xb") as f:f.write(encode(dict(rows=times,mean_medians_us=overall)))
if __name__=="__main__":run()
