"""Verify collection, source identity and bit-for-bit agreement of all CPU and GPU fields."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from lineage_bind import bind
from lineage_cpu import cpu
from lineage_source import check,digest,wire


def run(folder):
    def raw(name):
        return (folder/name).read_bytes()
    def get(name):
        return json.loads(raw(name))
    receipt=get("lineage_receipt.json")
    source=bind(folder/"lineage_oracle.py",folder/"lineage_access.json")
    check(receipt["source"]==receipt["run_source"]==sha256(source).hexdigest())
    check(receipt["request"]=="T4" and receipt["provider"]=="colab")
    check(receipt["outcome"]["compute_succeeded"] and receipt["outcome"]["provider_terminal_state"]=="succeeded")
    check(receipt["stopped"] and receipt["release"]=="released" and not receipt["missing"])
    check(receipt["submissions"]==1 and len(receipt["artifacts"])==1)
    name="lineage_device.json"
    content=raw(name)
    check(receipt["artifacts"][0]==dict(name=name,bytes=len(content),sha256=sha256(content).hexdigest()))
    gpu=get(name)
    check("T4" in gpu["device"] and gpu["bytes"]>0 and gpu["elapsed_ns"]>0 and gpu["work"]==6*462**3)
    check(sha256(raw("lineage_lock.json")).hexdigest()=="756e0bd0184ee733b1f732fd6a4ec7bdfb5a0ea9f68606299ad2267b7e9c10c5")
    check(sha256(raw("lineage_score.json")).hexdigest()=="7f30161341df3da02d95f0a4d8a2fd29a959c6af218ad03764b7263db669bd85")
    oracle=cpu(get("lineage_access.json"),get("lineage_lock.json"),get("lineage_score.json"))
    check(wire(oracle)==raw("lineage_cpu.json")==wire(gpu["result"]))
    totals={}
    for k,report in oracle["cases"].items():
        rows=report["controls"]
        by_generation=[]
        for i in range(4):
            gains=[sum(site[i]["gain"][j] for site in rows) for j in range(5)]
            pairs=[min(sum(site[i]["gain"][j] for h,site in enumerate(rows) if h!=drop)
                       for drop in range(3)) for j in range(4)]
            loss=sum(site[i]["score"] for site in rows)
            by_generation.append(dict(loss=loss,gains=gains,worst=pairs,
                                      passed=i>0 and min(pairs)>0 and gains[-1]>=0))
        total=sum(r["loss"] for r in by_generation)
        totals[k]=dict(new=total,reset=total+sum(r["gains"][1] for r in by_generation),
                       rows=by_generation)
    return dict(source=receipt["source"],device=sha256(content).hexdigest(),result=digest(oracle),
                combinations=gpu["work"],totals=totals)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(__file__).parent)))
