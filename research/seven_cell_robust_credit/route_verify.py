"""Cross-check the seven public-data GPU scans against CPU records."""
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def check(test):
    if not test:
        raise ValueError("route mismatch")


def read(name):
    return (HERE/("route_"+name)).read_bytes()


def audit():
    pack,receipt,cpu = [json.loads(read(name+".json")) for name in ("pack","receipt","margin")]
    raw = read("device.json")
    gpu = json.loads(raw)
    check(receipt["artifact"]==dict(sha256=sha256(raw).hexdigest(),size=len(raw)))
    check(pack["job"]==receipt["source"] and pack["source"]==sha256(read("device.py")).hexdigest())
    check(receipt["id"]=="cell-route-f6484b50-20261227-01")
    check(receipt["stopped"] and receipt["release"]=="released" and not receipt["missing"])
    check(receipt["outcome"]["compute_succeeded"] and receipt["outcome"]["provider_terminal_state"]=="succeeded")
    check(receipt["provider"]=="colab" and receipt["request"]=="T4" and "T4" in gpu["device"])
    check(gpu["input"]==pack["input"] and pack["original"]==cpu["source"])
    check(cpu["positions"]==gpu["positions"]==sum(pack["sizes"])==11088)
    check(cpu["ordered"]==gpu["ordered"]==117649**2)
    rows = gpu["results"]
    check(len(rows)==7 and [r["split"] for r in rows]==[[i,0] for i in range(6)]+[[6,16]])
    for g,t in zip(rows,cpu["results"],strict=True):
        check(set(g)=={"split","hist","kept","matrices","pass_count"})
        check(all(g[k]==t[k] for k in g) and len(g["matrices"])==2)
        check(sum(g["hist"][9:])==g["pass_count"]==0)
    return dict(tested=7*gpu["ordered"],aggregate=sum(sum(r["hist"]) for r in rows),
                nonempty=sum(x["pass_count"]>0 for x in rows),gpu=gpu["device"],matrices=2*len(rows))


if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True,indent=2))
