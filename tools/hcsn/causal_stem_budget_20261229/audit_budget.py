"""Independent receipt checks, using only the standard library and released weight manifests."""
from hashlib import sha256
from pathlib import Path
import argparse
import json
import math
import struct

ROOT=Path(__file__).resolve().parent
STEM=ROOT.with_name("causal_stem_20261229")
RELEASE="29a266de424cbe9aee465b47fb329a4e65d176c6bacbdad5d783f313c6fc26d2"
SOURCE="65ba5a146116424c746fb21a3763ee8632a727aead29d087f1d3ee4f9ca5f309"
ACTUAL="ca47b76644be2e1e41d28d2fe876374a1c1e9acf55ee0687fca4d27ceab4cc05"
PROFILE={"0.1B":(24,1024),"0.5B":(30,2048),"1B":(38,2560)}


def need(ok,what):
    if not ok:
        raise ValueError(what)


def h(b):
    return sha256(b).hexdigest()


def obj(x):
    return h(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode())


def read(name,expected):
    raw=name.read_bytes()
    need(h(raw)==expected,name)
    return raw


def verify(path,pin):
    for row in read(ROOT/"SOURCE.sha256",SOURCE).decode().splitlines():
        key,name=row.split("  ")
        read(ROOT/name,key)
    result=json.loads(read(path,pin))
    fixed=json.loads(read(STEM/"RELEASE.json",RELEASE))["files"]
    def item(f):
        return read(STEM/f,fixed[f][1])
    need(result["source"]==SOURCE and result["authority"]=="DENY_ALL","source")
    need(result["upstream"]=="a8119162d689c9b5ee950ff85bad29226a501c78","owner")
    samples=[]
    for row in ({0:1,4:-.25,11:.5,18:-.125,25:.75},{0:-1,1:.25,5:.75,8:.5,27:-.5}):
        samples.append(struct.pack("<32f",*(row.get(i,0) for i in range(32))))
    support=obj(result["support"])
    need(result["profile"]==obj(result["rate"]),"rates")
    goal=obj(dict(task="observe two synthetic events with the same physical stem",sequence=h(b"".join(samples)),
                  support=support,external_actions=False))
    ledger=result["shared"]
    need(result["objective"]==ledger["objective"]==goal,"goal")
    need(len(result["observations"])==ledger["used_operations"]==6,"operation count")
    need(result["kinds"]==["create_run"]+["register"]*3+["admit","complete","restore","admit","complete"]*3,
         "owner event order")
    pending=result["interrupted_before_infer"]
    need(pending["process"]["exit_code"]==23 and pending["outcome"]=="pending"
         and not any(pending["actual_confirmed"].values()) and len(pending["errors"])==3,"reserve failure")
    totals=dict(dense_macs=0,neural_calls=0,events=0,output_bytes=0)
    signatures=[]
    consumed=set()
    q24=0
    native_calls=0
    for name,(layers,width) in PROFILE.items():
        group=result["scales"][name]
        m=json.loads(item("results/"+name+"/manifest.json"))
        need(m["bytes"]==4*m["weights"] and len(m["tensors"])==8*layers+2,"weight shapes")
        products=[(t[0],math.prod(t[1])) for t in m["tensors"] if len(t[1])==2]
        values=dict(dense_macs=sum(s for _,s in products),neural_calls=len(products)+layers,events=1,
                    output_bytes=m["tensors"][-1][1][0]*4)
        need(values==group["allowance"],"rate reconstructed from tensor shapes")
        if name=="0.1B":
            need(values==pending["reserved"],"conservative charge")
        need([p["exit_code"] for p in group["processes"]]==[37,0],"process boundary")
        family=dict(preset=name,release=RELEASE,packed=h(item("results/"+name+"/weights.npz")),
             expanded=m["sha256"],source=h(item("stem.py")),kernel=h(item("q24_renewal.hepta")),
             engine=h(item("native.py")),adapter=h((ROOT/"bridge.py").read_bytes()))
        expected=dict(model_generation=obj(family),objective_digest=goal,legal_actions_digest=obj(["advance"]),
             support_digest=support,resource_profile_digest=obj(dict(profile=result["profile"],size=name,vector=values)))
        need(group["binding"]==expected,"five identities")
        errors=dict(group["denied"])
        need(len(errors)==15 and group["stale_previous_epoch_rejected"],"refusals")
        need(all(errors["wrong_"+k]=="restore binding mismatch" for k in expected),"identity rejection")
        need(all(errors["under_"+a]=="budget exhausted" for a in totals),"resource rejection")
        baseline=group["reference"]
        need(baseline["pairs"]==2*width*layers and baseline["native_calls"]==2*layers,"controls")
        rows=sorted((r for r in result["observations"] if r["size"]==name),key=lambda r:r["revision"])
        need([r["revision"] for r in rows]==[1,2] and rows[0]["snapshot"]==rows[1]["previous"],"link")
        for i,r in enumerate(rows):
            evidence=r["observed"]
            state=baseline["steps"][i]
            operation="step."+obj([ledger["run_id"],name,i,goal,h(samples[i])])
            need(operation not in consumed and operation==r["operation"] and h(samples[i])==r["input"],"operation")
            consumed.add(operation)
            need(r["outcome"]==("succeeded" if i==0 else "stopped"),"terminal")
            need(r["reserved"]==evidence["actual"]==values,"pricing")
            need(evidence["physical_sha256"]==m["sha256"] and evidence["product_sequence"]==obj(products),
                 "observed physical operations")
            need(evidence["native"]["source_sha256"]==family["kernel"],"HIA source")
            need(evidence["tensor_count"]==len(m["tensors"]) and evidence["affine_calls"]==len(products),"tensors")
            need(evidence["native_calls"]==evidence["native"]["calls"]==layers and
                 evidence["pairs"]==evidence["native"]["pairs"]==layers*width,"native count")
            need(r["state_bytes"]==4*state["q24_words"]==8*width*layers and r["state_sha256"]==state["state"],
                 "unwrapped state")
            need(state["matching_fp32"]==28 and state["scores"]==r["output"],"unwrapped scores")
            for axis in totals:
                totals[axis]+=values[axis]
            signatures.append([operation,r["output"],r["state_sha256"],r["snapshot"]])
            q24+=state["q24_words"]
            native_calls+=layers
    need(totals==ledger["initial"] and ledger["remaining"]==dict.fromkeys(totals,0),"total ledger")
    return dict(receipt=pin,stem_progress=obj(signatures),confirmed=totals,output_values=totals["output_bytes"]//4,
                state_words=q24,hcsn_calls=native_calls,affine_calls=totals["neural_calls"]-native_calls,
                pending=1,denials=51,owner_state_digest=result["owner_commitment"])


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--repeat",type=Path)
    cli.add_argument("--new",type=Path)
    options=cli.parse_args()
    verified=verify(ROOT/"ACTUAL.json",ACTUAL)
    if options.repeat:
        repeated=verify(options.repeat,h(options.repeat.read_bytes()))
        need({k:v for k,v in verified.items() if k!="receipt"}==
             {k:v for k,v in repeated.items() if k!="receipt"},"stable replay")
    raw=json.dumps(verified,sort_keys=True,indent=2)+"\n"
    if options.new:
        with options.new.open("x") as f:
            f.write(raw)
    print(raw)
