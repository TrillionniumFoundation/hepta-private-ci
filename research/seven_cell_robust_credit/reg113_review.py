"""Review the two real dispatches, cold checkpoints, public lookup and process handoffs."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
from itertools import product
import sys,json,shutil

HERE=Path(__file__).resolve().parent
ORIGINAL={
    "forecast_cold.py": "486533b7e567bccab10d03dbe62b1a1fdec0e6b54b1f682d001eeec59f4d5747",
    "read_data.py": "42ac19215e3e89f96ee499a66f10e7ec666b88761ef21943258e6208feffd001",
    "read_run.py": "f3cee3ea80a5e3a35a9f7aedc079fb4334546225b47420bdedaada673d984618",
    "read_audit.py": "d61acb7142bef3ea61d3508162844e7679d815f20284329eff7e1fb533de8ecc",
    "read_score.py": "378b123c4072cf4762c54da4e244b78efa2b16c28f396b0d51606bdffa2acc45",
    "handoff_run.py": "ca34ef8b8d6190db3e829486b9acdf9fd9b77dbf4bc0b8fc0ef6486bcf234b37",
    "handoff_audit.py": "e4204d55d078f52d19a87822b5b811a219b317e246644ea7c49889a9fceb95b9",
    "room_data.py": "036f54da51056db91dd4b0c1cdd509dfd76e0fe9c16f5921d1c829a7da8b7c3a",
    "site_data.py": "cc75b0873ffb5a4fb27e0b405dd1d93c7609418f526a668b5680407c76530ce6",
    "decay_native.py": "d6accf6715adb28f684646995e9a3a9a358211f66056114c8dcde82be5175acb",
    "forecast_audit.py": "1382dcd2f6502d6c62cb98cf387fcd10abfb4b2d07ffd8ff521f89939b5d6eba",
    "read_v2_log.json": "0ec2c521409d26c995c751f226d888a71056ba3c15248a31d4920e7f542566cb"
}
Q=1<<24


def check(p):
    if not p:
        raise ValueError("evidence")


def read(k):
    return json.loads((HERE/("reg113_"+k+".json")).read_bytes())


def verify(current,old):
    check(len(current)==len(old)==24)
    for a,b in zip(current,old,strict=True):
        check(all(a[k]==b[k] for k in ("rows","calls","scalar","memory")))


def envelope(rows,key):
    # Positive values are excess reads or loss for the deployed choice.
    options=[]
    loss=reads=0
    for a,x,y,u,v,c,b,k in rows:
        p=4*v
        q,d=(4*u,c) if key=="frozen" else (x,int(2*x>=Q))
        def point(t):
            return int(b!=t)-int(d!=t),(p-Q*t)**2-(q-Q*t)**2
        if y is None:
            options.append([point(0),point(1)])
        else:
            r,l=point(y)
            reads+=r
            loss+=l
    check(len(options)==2)
    fill=[(reads+sum(t[0] for t in comb),loss+sum(t[1] for t in comb)) for comb in product(*options)]
    skipped=240-len(rows)
    check(skipped==4)
    def bounds(j,unit):
        v=[t[j] for t in fill]
        return [min(v)-skipped*unit,max(v)+skipped*unit]
    complete=bounds(1,Q*Q)
    return dict(observed_excess=[reads,loss],fill=fill,reads_240=bounds(0,1),excess_q48_240=complete,
                brier_240=[x/(240*Q*Q) for x in complete])


def dispatch(mem,pair):
    check(mem["status"]==pair["status"]=="PASS")
    check(mem["actual_f0_calls"]==18 and pair["actual_f0_calls"]==20)
    check(mem["consumer_f0_calls"]==pair["consumer_f0_calls"]==0)
    for i,c in enumerate(mem["cases"]):
        check(c["values_q24"]==[[Q//2,Q],[0,Q//2]][i])
        check(c["native_calls"]==c["confirmed_f0_calls"]==c["transport_attempts"]==9)
        check(c["consumer_native_calls"]==c["unknown_f0_attempts"]==c["known_not_started"]==0)
        check(c["refused_selected_evaluations"]==[[],["wrong_candidate","old_context","provider_failure"]][i])
        p,r=c["first"],c["duplicate"]
        check(p.keys()==r.keys() and [k for k in p if p[k]!=r[k]]==["evaluation_digest"])
        check(p["selected"]==p["evaluator_observed"][0]["selected"]==["action.read","action.read.alternate"][i])
    check(len(mem["cases"])==2)
    procs=pair["processes"]
    check(len(procs)==len(set(v["pid"] for v in procs))==12)
    check(all(v["success"] and v["exit_code"]==0 and v["signal"] is None for v in procs))
    check({(v["case"],v["role"]) for v in procs}==set(product([c["case"] for c in pair["cases"]],
                                                               ("producer","consumer","duplicate"))))
    picks=[[c[k] for k in ("case","sparse_observation","mem_value_q24","selected")] for c in pair["cases"]]
    check(picks==[["sparse_low",1,8388608,"action.read.alternate"],["sparse_high",3,8388608,"action.read"],["mem_low",2,4194304,"action.read.alternate"],["mem_high",2,12582912,"action.read"]])
    return picks


def main(root,tmp):
    for name,pin in ORIGINAL.items():
        payload=(root/name).read_bytes()
        check(sha256(payload).hexdigest()==pin)
        (tmp/name).write_bytes(payload)
    sys.path.insert(0,str(HERE))
    from reg113_pack import adapt
    adapt(tmp)
    sys.path.insert(0,str(tmp))
    from room_data import encode,digest
    from forecast_cold import review
    from handoff_audit import summary
    from pair_read_score import score
    collect=read("collect")
    for name,path in (("cold","evidence/forecastA.json"),("mem","memA/RESULT.json"),
                      ("pair","pairA/RESULT.json"),("build","buildA.json")):
        b=(HERE/("reg113_"+name+".json")).read_bytes()
        check([len(b),digest(b)]==collect["files"][path])
    check(digest((HERE/"reg113_build.json").read_bytes())=="83d9bee0040581ca8f80b805758a75e098402ba8c4103e980388b3df326eabd3")
    check(len(set(e["name"] for e in collect["runs"].values()))==5)
    prior=json.loads((tmp/"read_v2_log.json").read_bytes())
    cold,mem,pair,panel,cross=map(read,("cold","mem","pair","lookup","handoff"))
    replay=review(cold)
    cases=dispatch(mem,pair)
    verify(panel["records"],prior["records"])
    verify(cross["records"],panel["records"])
    handoff=summary(cross)
    result=score(panel)
    check(result==read("score") and not result["passed"])
    rows=[r for m in panel["records"] for r in m["rows"]]
    limits={name:envelope(rows,name) for name in ("latest","frozen")}
    check(limits["latest"]["reads_240"][0]>0 and limits["latest"]["excess_q48_240"][0]>0)
    for name,m in limits.items():
        check(m["observed_excess"]==[result["methods"]["live"][k]-result["methods"][name][k]
                                     for k in ("reads","squared_q48")])
    rejected=0
    def refuses(fn,*args):
        nonlocal rejected
        try:
            fn(*args)
        except ValueError:
            rejected+=1
        else:
            raise AssertionError("accepted altered record")
    for j in range(4):
        a=deepcopy(cold)
        a["checkpoints"][j]="00"+a["checkpoints"][j][2:]
        refuses(review,a)
    for k in range(24):
        a=deepcopy(panel)
        a["records"][k]["rows"][0][4]^=1
        refuses(score,a)
        a=deepcopy(cross)
        a["records"][k]["rows"][0][2]=1-a["records"][k]["rows"][0][2]
        refuses(summary,a)
    for k in range(1,50):
        a=deepcopy(cross)
        a["phases"][k]["pid"]=a["phases"][0]["pid"]
        refuses(summary,a)
    for k in range(12):
        a=deepcopy(pair)
        a["processes"][k]["success"]=False
        refuses(dispatch,mem,a)
    for k in range(2):
        a=deepcopy(mem)
        a["cases"][k]["duplicate"]["selected"]="wrong"
        refuses(dispatch,a,pair)
    check(rejected==115)
    return dict(cases=cases,cold=replay,handoff=handoff,attempted=len(rows),
                matched_panel=digest(encode([r["rows"] for r in panel["records"]])),
                lookup_ns=sum(b["elapsed_ns"] for b in panel["batches"]),excess=limits,
                rejected=rejected,passed=result["passed"])


if __name__=="__main__":
    root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else HERE
    with TemporaryDirectory() as folder:
        sys.stdout.buffer.write((json.dumps(main(root,Path(folder)),sort_keys=True,separators=(",",":"))+"\n").encode())
