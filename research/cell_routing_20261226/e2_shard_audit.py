"""Check the saved result and compare with the earlier mean fit, no model loads."""
from hashlib import sha256
import json
from pathlib import Path
import re
from e2_shard import Machine

BASE = Path(__file__).resolve().parent


def need(v):
    if not v:
        raise ValueError("E2 shard evidence")


def read(name,pin):
    raw = (BASE/name).read_bytes()
    need(sha256(raw).hexdigest()==pin)
    return json.loads(raw)


def audit(data,prior,build):
    image = build["native"]
    need(image["fallback_used"] is False and image["python_emitter_used"] is False)
    need(image["artifact_sha256"]==Machine.image==data["image"])
    need(data["bank"]==prior["archive"] and data["bank"]["counts"]==[64,32])
    need(data["eta"]==0 and data["L2"]==.001 and data["gradient_limit"]==2e-6
         and data["absolute_limit"]==1e-9)
    need(all(data[k] is False for k in ("test_used","active","independent_hosts")))
    drifts,errors,norms = [],[],[]
    for seed,entry,ref in zip((2801,2802,2803),data["seeds"],prior["seeds"],strict=True):
        need(seed==entry["seed"]==ref["seed"])
        need(entry["statistics_bytes"]==143104 and entry["input_bytes"]==1622016)
        need([(x["slot"],x["cell"]) for x in entry["local"]]==[
              (i,j) for i in range(4) for j in range(8)])
        for part in entry["local"]:
            need(part["ns"]>0 and all(re.fullmatch("[0-9a-f]{64}",part[k])
                                      for k in ("rows","stats","ticket")))
        a,b,c = entry["stages"]
        need(a["digest"]==c["digest"]!=b["digest"] and a["dev"]==c["dev"])
        need(a["objective"]==c["objective"])
        for x,y in zip(a["heads"],c["heads"],strict=True):
            need((x["wire"],x["readout"])==(y["wire"],y["readout"]))
        for name,st in zip(("full","withdraw","rejoin"),entry["stages"],strict=True):
            cells = [j for j in range(8) if j!=3 or name!="withdraw"]
            need(st["step"]==name and st["cells"]==cells and st["n"]==32*len(cells))
            need([x["slot"] for x in st["heads"]]==list(range(4)))
            need(all(x["packet_bytes"]==8+4472*len(cells) and x["merge_ns"]>0
                     and x["sort_check_ns"]>0 for x in st["heads"]))
            need(len(st["abs_max"])==4 and all(0<=e<=1e-9 for e in st["abs_max"]))
            need(0<=st["autograd_norm"]<=2e-6)
            errors.extend(st["abs_max"])
            norms.append(st["autograd_norm"])
        baseline = ref["methods"]["mean"]["evaluation"]
        need(baseline["counts"]==a["dev"]["counts"])
        for k in ("greedy_cost","root_loss"):
            change = abs(baseline[k]-a["dev"][k])
            need(change<=1e-10)
            drifts.append(change)
    return dict(readouts=len(errors),autograd=len(norms),max_abs_error=max(errors),
                max_gradient=max(norms),max_dev_difference=max(drifts))


if __name__=="__main__":
    experiment = read("e2_shard.json","e81f536aec06aafeefda22780a9db37e0d54ccc86f30ab00ce651f936d74c93b")
    previous = read("e2_compact.json","c03f7bbea66743ccfa09cc0919ccea9ada5df4bed9b11e7d89c9929292968330")
    image = read("e2_shard_build.json","8b95fce0094e12868614489f1742bcc27a4f5d81344f484a67a68b61603778ae")
    print(json.dumps(audit(experiment,previous,image),sort_keys=True))
