"""Release gates for the fixed readout and all secondary comparisons."""
import json
from math import log,fsum

from chapter_replication import HERE,SEEDS,check,digest
from mixture_check import read,SCORES,STREAMS,EXTRA,WEIGHTS,PRIMARY,UNSEEN,FIT
from mixture_score import ALL
from prefix_evaluate import REFS
from prefix_verify import RESULT
from heads_panel import PLAN
from heads_predict import PANEL
from heads_route import METHODS

FILES = {
    "heads_2931.json": "e236c9767f4b5745afbb907f6fca79053c648832c8a13ca7db2e8f1a774fd7ac",
    "route_2931.json": "ef652b146c80efe0d17b44f5b8b921f0d52889f7d322c0000b4cf787811e0c5b",
    "heads_2932.json": "06bee1042225517ecd9af8c2434affc4e20dce97b6bad0c35acc4b0016b8e53c",
    "route_2932.json": "d00a9cfe2ccac9fea5c2c236d12a013c83e02819ae1be19191cff0f16c4e2eb0",
    "heads_2933.json": "18b2f4e1db0f39c37be521638f8d3a3d7fb93c8ba031d2193f80df4248e51d76",
    "route_2933.json": "5aa15e86d2acb472393d21ac3d16fdd86ce2ee011176efc8d92c133b36cca868",
    "heads_2934.json": "57408a1bdec94652d3b6f626e2b2ee5480d60feffba00c8a713854dc2910afe1",
    "route_2934.json": "11e5547f433a4ce42a958ffdd244eca040818ef484fcd28edf403b8053a09868"
}


def bucket(rows):
    return {m:dict(won=sum(r["wins"][i] for r in rows),cases=len(rows),
              excess=fsum(r["losses"][i][0]-min(r["ref"]) for r in rows)/len(rows),
              worst=max(r["losses"][i][0]-min(r["ref"]) for r in rows),
              each=[sum(r["losses"][i][0]<r["ref"][j] for r in rows) for j in range(4)],
              failures=[[r["seed"],r["key"]] for r in rows if not r["wins"][i]])
            for i,m in enumerate(METHODS)}


def audit():
    info = read("heads_panel.json",PANEL)
    check(info["plan"]==PLAN and info["source"]==digest(HERE/"heads_panel.py"),"source")
    extra = ["test_"+k for k in info["languages"]]
    check(len(extra)==len(set(extra))==43 and not set(ALL).intersection(extra),"new languages")
    inputs = {}
    for name,pin in (("prefix_streams.json",STREAMS),("mixture_inputs.json",EXTRA)):
        u = read(name,pin)
        for x in u["rows"]:
            inputs[x["seed"],x["key"]] = x["values"]
    legacy = read("mixture_score.json",SCORES)
    earlier = read("prefix_results.json",RESULT)
    gates = {(r["seed"],r["key"]):r for r in legacy["rows"]}
    raw = {(r["seed"],r["key"]):r["nll"][earlier["names"].index("full_posterior")]
           for r in earlier["rows"]}
    rows = []
    errors = []
    for s in SEEDS:
        ext,path = "heads_"+str(s)+".json","route_"+str(s)+".json"
        a,b = read(ext,FILES[ext]),read(path,FILES[path])
        check(a["seed"]==b["seed"]==s and a["plan"]==b["plan"]==PLAN and
              a["panel"]==b["panel"]==PANEL and a["script"]==digest(HERE/"heads_predict.py")
              and [r["key"] for r in a["rows"]]==extra and FILES[ext]==b["extension"] and
              b["weights"]==WEIGHTS and b["ref"]==SCORES and b["refs"]==list(REFS) and
              b["methods"]==list(METHODS),"run")
        for k,h in b["scripts"].items():
            check(digest(HERE/k)==h,k)
        for r in a["rows"]:
            check(r["seed"]==s and r["targets"]==info["groups"][r["key"]]["targets"] and
                  len(r["ns"])==5 and min(r["ns"])>0,"model")
            inputs[s,r["key"]] = r["values"]
        for k,r in zip((*ALL,*extra),b["rows"],strict=True):
            i = s,k
            check(r["key"]==k and inputs[i]==r["source"] and
                  r["targets"]==info["groups"][k]["targets"] and
                  r["sequences"]==info["groups"][k]["rows"] and
                  len(r["ns"])==6 and min(r["ns"])>0,"score")
            if k in extra:
                check(r["sequences"]==2100 and r["controls"][0]==r["controls"][1],"fallback")
            if i in gates:
                v = gates[i]
                check(max(abs(x-y) for x,y in zip(r["ref"],v["ref"],strict=True))<1.e-10
                     and abs(r["controls"][0]-v["loss"][0])<1.e-10
                     and abs(r["controls"][1]-v["loss"][2])<1.e-10,"repeated")
            if i in raw:
                check(abs(r["losses"][-1][0]-raw[i])<1.e-10,"raw")
            check(len(r["ref"])==4 and len(r["wins"])==5,"width")
            for (loss,mean,mx,err),count,win in zip(r["losses"],(5,6,6,7,7),r["wins"],strict=True):
                check(0<loss<100 and mean<=mx+1.e-10 and mx<=log(count)+2.e-7 and
                      0<=err<2.e-7 and win==(loss<min(r["ref"])),"bound")
                errors.append(err)
            rows.append(dict(seed=s,**r))
    groups = {"fit":FIT,"primary":PRIMARY,"second":UNSEEN,"third":extra,"carry":["carry"]}
    groups["languages"] = [*PRIMARY[1:],*UNSEEN,*extra]
    def group(old):
        return {k:bucket([r for r in rows if (r["seed"]==2931)==old and r["key"] in keys])
                for k,keys in groups.items()}
    return dict(plan=PLAN,files=FILES,methods=METHODS,refs=REFS,original=group(True),
           new=group(False),max_error=max(errors),targets=sum(r["targets"] for r in rows),
           cases=len(rows),requests=sum(r["sequences"] for r in rows),
           total_ns=[sum(x) for x in zip(*(r["ns"] for r in rows),strict=True)],
           settlement=False,production=False)


if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True,separators=(",",":"),allow_nan=False))
