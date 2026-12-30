"""Independent episode streams with all outputs committed before scoring."""
import argparse
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from . import android_panel as old
from .interrupt_policy import MODES

HERE = Path(__file__).resolve().parent
SOURCE = """
import sys,json
sys.path[:0]=json.loads(sys.stdin.readline())
from tools.hcsn.grounded_stem_20261230.interrupt_policy import Stream
s=Stream()
print("ready",flush=True)
for line in sys.stdin:
    d=json.loads(line)
    if d is None:
        s.reset()
        continue
    print(json.dumps(s.predict(d),allow_nan=False),flush=True)
"""


def freeze():
    manifest = HERE/"INTERRUPT_FROZEN.sha256"
    for row in manifest.read_text().splitlines():
        expected,name = row.split()
        if old.digest((HERE/name).read_bytes()) != expected:
            raise ValueError("source changed: "+name)
    old.verify_freeze()
    return old.digest(manifest.read_bytes())


def launch(paths, out, vm):
    sealed = []
    with tempfile.TemporaryDirectory() as folder:
        proc = subprocess.Popen([sys.executable,"-B","-I","-u","-c",SOURCE],cwd=folder,text=True,
                                encoding="utf8",stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        try:
            print(json.dumps([str(HERE.parents[2]),str(HERE),str(vm.resolve())]),file=proc.stdin,flush=True)
            if proc.stdout.readline().strip() != "ready":
                raise RuntimeError("initialization")
            for source in paths:
                stream = old.data.observations(source,allow_prefix=True)
                records = []
                for length in old.data.task_lengths(source,allow_prefix=True):
                    print("null",file=proc.stdin)
                    for _ in range(length):
                        event = next(stream)
                        print(json.dumps(event,allow_nan=False),file=proc.stdin,flush=True)
                        predictions = json.loads(proc.stdout.readline())
                        if len(predictions)!=len(MODES):
                            raise ValueError("incorrect number of outputs")
                        records.append(predictions)
                if next(stream,None) is not None:
                    raise ValueError("extra observations")
                name = out/(source.name+".pred.json")
                raw = json.dumps(records,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
                with name.open("xb") as sink:
                    sink.write(raw)
                name.chmod(0o400)
                sealed.append((source,name,old.digest(raw)))
        finally:
            proc.stdin.close()
            proc.stdout.close()
            if proc.wait()!=0:
                raise RuntimeError("worker")
    receipts = {source.name:h for source,_,h in sealed}
    with (out/"sealed.json").open("x") as f:
        json.dump(receipts,f,sort_keys=True)
    return sealed


def score(sealed):
    totals = Counter()
    arms = {m:Counter() for m in MODES}
    kinds = defaultdict(lambda:{m:Counter() for m in MODES})
    paired = {m:Counter() for m in MODES[1:]}
    signatures = {m:sha256() for m in MODES}
    delta = {m:Counter() for m in MODES[1:]}
    fragments = []
    for source,name,h in sealed:
        inputs = old.data.observations(source,allow_prefix=True)
        labels = old.data.references(source,name,h,allow_prefix=True)
        proposals = json.loads(name.read_bytes())
        stream = zip(inputs,labels,proposals,strict=True)
        shard = Counter()
        for length in old.data.task_lengths(source,allow_prefix=True):
            if length<1:
                raise ValueError("empty demonstration")
            hits = Counter()
            for _ in range(length):
                d,r,outputs = next(stream)
                w,t = d["width"],d["height"]
                kind = r["action_type"]
                totals["steps"] += 1
                shard["steps"] += 1
                ok = {}
                for m,p in zip(MODES,outputs,strict=True):
                    signatures[m].update(json.dumps(p,sort_keys=True).encode()+b"\n")
                    ok[m] = old.matches(p,r,w,t,.05)
                    hits[m] += int(ok[m])
                    for dst in arms[m], kinds[kind][m]:
                        dst["steps"] += 1
                        dst["correct"] += int(ok[m])
                        dst["lenient"] += int(old.matches(p,r,w,t,.10))
                        dst["absent"] += int(p is None)
                        dst["wrong"] += int(p is not None and not ok[m])
                        dst["wait"] += int(bool(p and p["action_type"]=="wait"))
                    if m!="physical":
                        a = paired[m]
                        a["moved"] += int(outputs[0]!=p)
                        a["new_only"] += int(ok["physical"] and not ok[m])
                        a["other_only"] += int(not ok["physical"] and ok[m])
            totals["tasks"] += 1
            shard["tasks"] += 1
            shard["correct"] += hits["physical"]
            shard["baseline"] += hits["original"]
            for m in MODES:
                perfect = hits[m]==length
                arms[m]["perfect"] += int(perfect)
                if m!="physical":
                    a = paired[m]
                    a["new_perfect_only"] += int(hits["physical"]==length and not perfect)
                    a["other_perfect_only"] += int(hits["physical"]!=length and perfect)
                    delta[m][hits["physical"]-hits[m]] += 1
        if next(stream,None) is not None:
            raise ValueError("unconsumed predictions")
        fragments.append(dict(source=source.name,sha256=old.digest(source.read_bytes()),
                              decisions=h,counts=shard))
    for m,c in arms.items():
        if c["correct"]+c["wrong"]+c["absent"]!=totals["steps"]:
            raise ValueError("accounting")
        if m!="physical":
            d = paired[m]
            if d["new_only"]-d["other_only"] != arms["physical"]["correct"]-c["correct"]:
                raise ValueError("paired")
            if sum(delta[m].values())!=totals["tasks"]:
                raise ValueError("task delta")
    return dict(total=totals,arms=arms,paired=paired,by_type=kinds,task_deltas=delta,parts=fragments,
                output_sha={k:v.hexdigest() for k,v in signatures.items()},device_actions=0)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("group",choices=("dev","holdout"))
    for k in ("folder","output","vm"):
        p.add_argument(k,type=Path)
    args = p.parse_args()
    frozen = freeze()
    dev = args.group=="dev"
    paths = [args.folder/"dev0.part"] if dev else [args.folder/f"test{i}.part" for i in range(6,10)]
    if any(path.stat().st_size != (32 if dev else 64)*1048576 for path in paths):
        raise ValueError("length")
    args.output.mkdir(mode=0o700,exist_ok=False)
    sealed = launch(paths,args.output,args.vm)
    if freeze()!=frozen:
        raise ValueError("source changed")
    result = score(sealed)
    result.update(group=args.group,freeze=frozen)
    if dev and result["output_sha"]["original"] != json.loads(
            (HERE/"android_dev.json").read_bytes())["output_sha"]["compact"]:
        raise ValueError("unexpected original policy change")
    print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False))
