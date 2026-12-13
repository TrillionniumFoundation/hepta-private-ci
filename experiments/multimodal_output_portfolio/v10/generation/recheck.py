"""Validate the deployable weights against the full decision digest, profile the CPU stages."""
from request import restore,infer,ROOT,native,TemporaryDirectory,Path,np,time,json,hashlib
from sensors import TE,observation,encode
from acoustic import extract
from final_media import requests
import sys


def run(path):
    info={}
    cfg=restore(ROOT/"controller.npz")
    train=json.loads((ROOT/"acoustic_results.json").read_text())
    with TemporaryDirectory() as d:
        dot,pick=native(path,Path(d),info)
        m=dict(dots=0,switches=0,near_tie=0,max_abs=0.)
        engine=(dot,pick,m)
        for label,base,reps in (("example",40000000,1),("test",81000000,32),("shift",91000000,32)):
            h=hashlib.sha256()
            expected=requests()
            times=[]
            errs=[0,0]
            for i,y in enumerate(np.tile(TE,(reps,1))):
                raw=observation(y,base+i,label=="shift")
                records=[None,None]
                for j in [i%2,1-i%2]:
                    records[j]=infer(raw,cfg,engine if j else None)
                a,b=records
                for key in ("inferred","reads"):
                    assert a[key]==b[key]
                    if label=="example":
                        assert a[key]==expected[i][key]
                h.update(bytes(b["reads"])+bytes(b["inferred"]))
                errs[0]+=int(a["inferred"]!=list(y))
                errs[1]+=int(infer(raw,cfg,None,True)["inferred"]!=list(y))
                def elapsed(func):
                    t0=time.perf_counter_ns()
                    func()
                    return time.perf_counter_ns()-t0
                funcs=[lambda:encode(raw,1,True),lambda:extract(raw)]
                extra=[0,0]
                for j in [i%2,1-i%2]:
                    extra[j]=elapsed(funcs[j])
                times.append([a["controller_ns"],b["controller_ns"],*extra])
            if label!="example":
                assert h.hexdigest()==train[label]["sha256"]
                for j,k in enumerate(["ndu_feedback","ndu_initial"]):
                    assert 1-errs[j]/len(times)==train[label]["methods"][k]["exact"]
            info[label]=dict(n=len(times),sha256=h.hexdigest(),errors=errs,
                  us=(np.percentile(np.array(times)/1000,[50,95],axis=0)).tolist())
    info["dot6"].update(m)
    return info


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2))
