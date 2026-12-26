"""Check archived terminal and process receipts without accepting a transport timeout as success."""
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path

from rust_just_worker import PATCHED

HERE=Path(__file__).resolve().parent
SCOPED="5155745c49ce879c03ce876b0ef33adba7be265a1de9fb4a9f680b745a194d63"
LONG="d5db2e467dbe9717c5d63eaf05965561cdec755e4641964a98cedf924091d968"
ORIGINAL="5bf24e0a4814c909b96a1204009d2c777b14a0fc1ce320adc04245559ebc94ed"
PACKAGES=["codex-hepta-infer-core","codex-hepta-types","codex-hepta-neuron"]


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def verify(item,role,seconds,detail):
    require(item["complete"] and item["outer_code"]==0 and item["role"]==role,"transport")
    w=item["worker"]
    require(w["payload"]==(LONG if seconds==360 else SCOPED) and w["test_timeout_s"]==seconds,"mode")
    require(w["used_just"]==bool(role) and w["packages"]==PACKAGES,"entry")
    require(w["unchanged"] and w["updated"]==w["after_format"]==PATCHED,"files")
    require(all(w[k]["code"]==0 for k in ["fmt","lint",*("prepare"+str(i) for i in range(5))])
            and w["lint"]["lints"]==[],"tools")
    t=w["test"]
    require(t["code"]==0 and t["counts"]==[["509","509"]] and t["failed"]==0 and
            t["numbers"]==["509 passed","0 skipped"] and not t["failed_cases"],"suite")
    if not detail:
        require(not t["case_seconds"] and t["junit_cases"]==0,"no initial detail")
        return None
    times=t["case_seconds"]
    require(t["errors"]==[] and t["junit_cases"]==len(times)==t["log_cases"]==509 and
            type(times) is dict and t["duration_source"]=="JUnit","complete cases")
    require(all(type(v) is float and isfinite(v) and 0<=v<seconds for v in times.values()),"duration")
    slow=sorted(([v,k,False] for k,v in times.items()),reverse=True)[:4]
    require(t["slowest"]==slow,"order")
    return times


def summarize(names):
    pins={}
    stats={}
    ordered=None
    def read(key):
        path="rust_just_"+key+".json"
        b=(HERE/path).read_bytes()
        pins[path]=sha256(b).hexdigest()
        return json.loads(b)
    first,=read("first")
    require(first["worker"]["test"]["code"]==96 and first["worker"]["payload"]==ORIGINAL,"config")
    timed,=read("scoped")
    require(timed["worker"]["test"].get("timeout") is True,"timeout")
    for key in ("result","serial"):
        v,=read(key)
        require(v["worker"]["payload"]==SCOPED and v["worker"]["test"]["code"]==100
                and v["worker"]["test"]["counts"]==[["116","114"]],"old result")
    require("2 timed out" in v["worker"]["test"]["numbers"],"serial")
    suite=read("suite")
    require(len(suite)==2,"two runs")
    for i,seconds in ((0,60),(1,360)):
        verify(suite[i],i,seconds,False)
    for key,role,seconds in names:
        row,=read(key)
        t=verify(row,role,seconds,True)
        if ordered is None:
            ordered=sorted(t)
        require(sorted(t)==ordered,"cases")
        w=row["worker"]
        stats[key]=dict(role=role,used_just=w["used_just"],budget=seconds,
                       count=len(t),max_seconds=max(t.values()),slowest=max(t,key=t.get),
                       suite_ns=w["test"]["elapsed_ns"],over30=sum(v>=30 for v in t.values()))
    return dict(archive=pins,suites=stats,patched=PATCHED,order=sha256(json.dumps(ordered).encode()).hexdigest())


CASES=(("fast",0,60),("extended",1,360))


if __name__=="__main__":
    print(json.dumps(summarize(CASES),sort_keys=True,separators=(",",":")))
