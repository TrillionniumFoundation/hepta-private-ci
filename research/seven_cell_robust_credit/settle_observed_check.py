"""Independent audit of the two trial passes and the three durable settlement accounts."""
import json
from hashlib import sha256
from pathlib import Path
import re
import sys

from deferred_check import HERE,wire
from scale_audit import check
from settle_split_check import digest,messages,phase_audit


def canonical(t):
    return isinstance(t,str) and re.fullmatch("[0-9a-f]{64}",t) and int(t,16)!=0


def reconstruct(archive,mode,stamps,observations=None):
    report,ids,tables,logs,_,_ = messages(archive,mode)
    check(len(stamps)==8 and all(map(canonical,stamps)) and len(set(stamps))==8)
    if observations is not None:
        check(type(observations)==list and len(observations)==80)
    seen = set()
    channel,control,transcript = sha256(),sha256(),sha256()
    def add(h,line,response):
        h.update((line+"\n").encode("ascii"))
        h.update(wire(response))
    for slot,log in enumerate(logs):
        add(transcript,f"I {slot}",ids[slot])
        sample = tables["B"][10*slot:10*slot+10]
        actions = [prefix+word for prefix,word,*_ in sample]
        votes = [v[2] for v in sample]
        flags = "".join(str(int(q[1]=="read")) for q in sample)
        stamp = stamps[slot]
        if observations is not None:
            rows = observations[10*slot:10*slot+10]
            check(digest(wire(rows))==stamp)
            for q,line in zip(rows,actions,strict=True):
                name,receipt = q.rsplit(" ",1)
                check(name=="O"+line[1:] and canonical(receipt) and receipt not in seen)
                seen.add(receipt)
                add(control,q,[q,"observed"])
            v = f"V {slot} {ids[slot][3]} {ids[slot][7]} {sample[0][1]} abstain"
            add(control,v,[v,"verified"])
        pin = digest(wire([mode,slot,actions,stamp]))
        key = [mode,slot,digest(wire([mode,slot,actions,votes])),stamp]
        for v in (["outputs",mode,slot,flags,stamp,pin],["scored",*key,votes],
                  ["replayed",*key],["verified",*key]):
            channel.update(wire(v))
        for p,n in (("A",6),("B",10),("C",1)):
            for prefix,word,hit,*_ in tables[p][slot*n:slot*n+n]:
                add(transcript,prefix+word,[prefix+word,str(hit)])
        add(transcript,f"R {slot} {word} {log['receipts']} 54 {hit}",["recorded"])
    return dict(channel=channel.hexdigest(),fences=control.hexdigest(),transcript=transcript.hexdigest(),
                assignment=report["assignment"],ids=ids,tables=tables,logs=logs)


def build_pin(probe):
    expected = json.loads((HERE/"settle_observed_build.json").read_bytes())
    if probe is None:
        return expected["sha"]
    check(probe in ("reference","probe","selector"))
    from intent_driver_marks import PINS
    book = json.loads((HERE/"settle_driver_build.json").read_bytes())
    check(book["restored"]==PINS and book["generator"]==digest((HERE/"intent_driver_marks.py").read_bytes()))
    check(book["probe"]["sha"]!=book["reference"]["sha"])
    for k in ("reference","probe"):
        row = book[k]
        check(row["cli"]=="3c1c067f103e9c29dec1a3e50784055da9fee99fc0e207e9983326fff7120375")
        check(row["profile"]==expected["profile"] and canonical(row["sha"]))
    if probe=="selector":
        change = json.loads((HERE/"selector_build.json").read_bytes())
        reference,row = book["reference"],change["change"]
        check(change["reference"]==reference and row["profile"]==reference["profile"])
        check(row["cli"]==reference["cli"] and canonical(row["sha"]))
        check(row["sha"] not in (reference["sha"],book["probe"]["sha"]))
        folder = "codex-rs/ext/skills/src/dynamic_skill_selector/"
        check(change["source"]=={
            folder+"character_ngram.rs":"38b432555df2ab2dd89ab8af660a9812bc52c677a4f644e383fbdf2c2e81fcd5",
            folder+"character_ngram_tests.rs":"5da72a40982276c58d88bb4bc59e570ec4c532d4ce43020f14086d0cc522fd8e"})
        return row["sha"]
    return book[probe]["sha"]


def run(archive,root,*,probe=None):
    raw = (root/"observed").read_bytes()
    obs = json.loads(raw)
    info = json.loads((root/"assignment").read_bytes())
    mode,role,stamps = obs["mode"],obs["role"],obs["stamps"]
    check(role in ("AC","B") and wire(obs)==raw and not (root/"failure").exists())
    check(info["mode"]==mode and set(info["pins"])==set(role))
    check(("observations" in obs)==(role=="AC"))
    if role=="AC":
        check(type(obs["observations"])==list)
    x = reconstruct(archive,mode,stamps,obs.get("observations"))
    ids = x["ids"]
    public = wire([mode,[r[3:8] for r in ids]])
    check(public==(root/"public").read_bytes() and obs["channel"]==x["channel"])
    check(info["ids"]==[[v if (3<=i<8)==(role=="B") else None for i,v in enumerate(row)] for row in ids])
    check(all((root/p).exists()==(p in role) for p in "ABC"))
    result = dict(source=digest(raw),mode=mode,role=role,channel=x["channel"],manifest=digest(public),
                  stamps=stamps,counts={p:phase_audit(root/p,mode,info["pins"][p],x["tables"][p]) for p in role})
    if role=="AC":
        image = build_pin(probe)
        check(obs["binary"]==image)
        check(all(x[k]==obs[k] for k in ["assignment","transcript","logs","fences"]))
        fields = {"exchange_ns":16,"elapsed_ns":8,"roundtrip_ns":80}
        result.update(fences=x["fences"],binary=image,transcript=x["transcript"],
                      receipts=[s["receipts"] for s in x["logs"]],observed=len(obs["observations"]))
    else:
        fields = {"service_ns":16}
    for name,n in fields.items():
        check(len(obs[name])==n and all(type(t)==int and t>0 for t in obs[name]))
        result[name] = obs[name]
    return result


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
