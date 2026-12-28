"""Independent host run of the frozen protocols, timing each child separately."""
from hashlib import sha256
import json,subprocess,sys
from pathlib import Path
from lineage_source import check,wire,digest


def fetch(path):
    return json.loads(Path(path).read_bytes())


def run(folder):
    report={}
    for script,reference,args in [("logit","logit",[]),("kernel","check",[folder]),("policy","run",[folder])]:
        name="reg84_"+script+".py"
        child=subprocess.run([sys.executable,"-B","reg84_clock.py",name,*args],check=True,stdout=subprocess.PIPE)
        item=fetch("meter.json")
        check(sha256(child.stdout).hexdigest()==item["result"])
        with open(script+"-raw.json","xb") as f:
            f.write(child.stdout)
        Path("meter.json").rename(script+"-meta.json")
        expected=Path("reg84_"+reference+".json").read_bytes()
        if script=="logit":
            out=json.loads(child.stdout)
            original=json.loads(expected)
            check(original["fits"]==out["fits"] and set(original["values"])==set(out["values"]))
            diffs=[abs(v-w) for k,groups in out["values"].items()
                   for e,f in zip(groups,original["values"][k],strict=True)
                   for v,w in zip(e,f,strict=True)]
            check(len(diffs)==out["fits"] and max(diffs)/2**32<1e-4)
            item.update(max_ticks=max(diffs),distinct=sum(x!=0 for x in diffs),fits=out["fits"],
                        peak=out["max_abs_gradient"],max_iter=out["max_iter"])
        else:
            check(expected==child.stdout)
        report[script]=item
    return report


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(sys.argv[1])))
