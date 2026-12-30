"""Independent audit of the two previously sealed FSDD test decisions.

No recognizer imports, waveform handling, participant names or per-row reports.
Accept only the fixed manifest and seals. Print aggregate diagnostics.
"""
import argparse
import copy
from collections import Counter
from fractions import Fraction
import hashlib
import io
import wave
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
FROZEN = "0bf0b9703fcb1a768ed25567de307e1fb161e2b4851d341d7be5591a320c6a51"
PRED = {"base":"e648d277cabb61a66467cc9039d57e9e5c349fed658cc16be866718031824343", "channel":"718f7382b69afc050df75d52c664442d7b6d459bd8c28fc6d8a348a1d422cd69"}
HEADS = ("first","static","nearest","balanced","competition","selective")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def check(ok,code):
    if not ok:
        raise ValueError(code)


def public():
    index = (HERE/"human_digit_frozen.sha256").read_bytes()
    check(digest(index)==FROZEN,"frozen_index")
    locked = {}
    for line in index.decode().splitlines():
        h,fn = line.split()
        check(digest((HERE/fn).read_bytes())==h,"frozen_member")
        locked[fn]=h
    names = dict(base="human_digit.py",channel="human_digit_channel.py")
    manifest = json.loads((HERE/"human_digit_manifest.json").read_bytes())
    check(manifest["commit"]=="26eb9aaf76e81b692f806f9140c2d2777410d7a1","version")
    allrows = manifest["rows"]
    check(len(allrows)==len(set(x["sha"] for x in allrows))==180,"unique_inputs")
    subset = [x for x in allrows if x["split"]=="test"]
    expected = {(g,k,r) for g in (5,6) for k in range(10) for r in range(20,25)}
    check(len(subset)==100 and {(x["group"],x["digit"],x["take"]) for x in subset}==expected,
          "test_panel")
    check(sum(x["size"] for x in subset)==631832,"test_size")
    check(not any(x["group"] in (5,6) for x in allrows if x["split"]!="test"),"group_leak")
    ordered = sorted(subset,key=lambda x:hashlib.sha256(b"human-digit/v1/"+x["sha"].encode()).digest())
    return ordered,locked["human_digit_manifest.json"],{k:locked[n] for k,n in names.items()}


def validate(doc,manifest,model):
    check(doc["split"]=="test" and doc["model"]==model and doc["manifest"]==manifest,
          "versions")
    rows = doc["predictions"]
    check(len(rows)==110,"row_count")
    for r in rows:
        check(set(r)==set(HEADS),"heads")
        check(all(x is None or (type(x)==int and 0<=x<10) for x in r.values()),"domain")
        check(r["competition"] is None or r["competition"]==r["balanced"],"rival_switch")
        check(r["selective"] is None or r["selective"]==r["competition"],"gate_switch")


def sealed(raw,seal,manifest,model):
    check(digest(raw)==seal,"seal")
    doc = json.loads(raw)
    validate(doc,manifest,model)
    return doc


def probes(doc,seal,manifest,model,raw):
    checks = []
    def expect(tag,fn):
        try:
            fn()
        except ValueError as exc:
            check(str(exc)==tag,"probe_reason")
            checks.append(tag)
        else:
            raise RuntimeError("fault not detected: "+tag)
    expect("seal",lambda:sealed(raw+b"\n",seal,manifest,model))
    for tag in ("versions","row_count","heads","domain","rival_switch","gate_switch"):
        x = copy.deepcopy(doc)
        r = x["predictions"][0]
        if tag=="versions":
            x["split"]="dev"
        elif tag=="row_count":
            x["predictions"].pop()
        elif tag=="heads":
            r.pop("first")
        elif tag=="domain":
            r["nearest"]=True
        elif tag=="rival_switch":
            r["balanced"],r["competition"]=0,1
        elif tag=="gate_switch":
            r["competition"],r["selective"]=None,2
        expect(tag,lambda:validate(x,manifest,model))
    return checks


def tally(order,doc,reported,key,raw):
    rows=doc["predictions"]
    check(reported["seal"]==digest(raw)==PRED[key],"report_seal")
    check(reported["split"]=="test" and reported["recordings"]==100 and
          reported["speakers"]==2 and reported["negative_controls"]==8 and
          reported["silences"]==2 and reported["model"]==doc["model"] and
          reported["manifest"]==doc["manifest"] and
          reported["controls_sha256"]==doc["control_sha256"],"report_context")
    check(set(reported["heads"])==set(HEADS),"report_heads")
    results={}
    for h in HEADS:
        pred=[r[h] for r in rows]
        categories = ["skip" if p is None else "hit" if p==rec["digit"] else "miss"
                      for rec,p in zip(order,pred[:100],strict=True)]
        per_digit = [[sum(r["digit"]==k and outcome==state for r,outcome in zip(order,categories))
                      for state in ("hit","miss","skip")] for k in range(10)]
        groups = lambda allowed:len({r["group"] for r,s in zip(order,categories) if s in allowed})
        hit,miss,skip = (categories.count(s) for s in ("hit","miss","skip"))
        item = dict(correct=hit,wrong=miss,declined=skip,negative_false=8-pred[100:108].count(None),
                    silence_false=2-pred[108:].count(None),digit_correct_wrong_declined=per_digit,
                    any_error_groups=groups({"miss"}),active_groups=groups({"hit","miss"}),
                    conditional_error=str(Fraction(miss,hit+miss)) if hit+miss else None)
        check(item==reported["heads"][h],"head_report")
        results[h]=dict(digit=categories,neg=pred[100:108],silence=pred[108:])
    base,main=results["balanced"]["digit"],results["selective"]["digit"]
    n=100-base.count("skip")
    expected=str(Fraction(base.count("hit")*(100-main.count("skip")),n)) if n else None
    check(expected==reported["expected_correct_same_count_uniform_retention_among_digit_answers"],
          "retention")
    return results


def pair(a,b):
    states=("hit","miss","skip")
    first,second=a["digit"],b["digit"]
    counts=Counter(zip(first,second))
    out={"digit_matrix":[[counts[i,j] for j in states] for i in states]}
    check(sum(map(sum,out["digit_matrix"]))==100,"pair_mass")
    for k in ("neg","silence"):
        hist=Counter((u is not None,v is not None) for u,v in zip(a[k],b[k],strict=True))
        out[k+"_matrix"]=[[hist[i,j] for j in (False,True)] for i in (False,True)]
    return out


def input_check(repo,objects):
    # Optional independent RIFF / PCM audit of calibration + final test.
    manifest=json.loads((HERE/"human_digit_manifest.json").read_bytes())
    if repo:
        root=repo/"recordings"
        groups=sorted({p.stem.split("_")[1] for p in root.glob("*.wav")})
        check(len(groups)==6,"raw_groups")
    seen=set()
    totals=Counter()
    for r in manifest["rows"]:
        if r["split"] not in ("cal","test"):
            continue
        if repo:
            path=root/f"{r['digit']}_{groups[r['group']-1]}_{r['take']}.wav"
        else:
            path=objects/r["sha"]
        raw=path.read_bytes()
        check(len(raw)==r["size"] and
              hashlib.sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==r["sha"],
              "raw_blob")
        with wave.open(io.BytesIO(raw),"rb") as f:
            check((f.getframerate(),f.getnchannels(),f.getsampwidth(),f.getcomptype())
                  ==(8000,1,2,"NONE"),"pcm_format")
            samples=f.readframes(f.getnframes())
            check(len(samples)==2*f.getnframes() and len(samples)>0,"pcm_size")
            seen.add(digest(samples))
        totals[r["split"]]+=len(raw)
    check(totals=={"cal":503324,"test":631832} and len(seen)==160,"pcm_uniqueness")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base",type=Path)
    parser.add_argument("channel",type=Path)
    src=parser.add_mutually_exclusive_group()
    src.add_argument("--repo",type=Path)
    src.add_argument("--objects",type=Path)
    args=parser.parse_args()
    if args.repo or args.objects:
        input_check(args.repo,args.objects)
    order,manifest,models=public()
    rows={}
    reports={}
    controls=set()
    faults={}
    for key,source in (("base",args.base),("channel",args.channel)):
        raw=source.read_bytes()
        doc=sealed(raw,PRED[key],manifest,models[key])
        faults[key]=probes(doc,PRED[key],manifest,models[key],raw)
        controls.add(doc["control_sha256"])
        fn="human_digit_test_result.json" if key=="base" else "human_digit_channel_test_result.json"
        reports[key]=json.loads((HERE/fn).read_bytes())
        rows[key]=tally(order,doc,reports[key],key,raw)
    check(len(controls)==1,"mismatched_controls")
    compare={}
    for h in HEADS:
        compare["base_to_channel_"+h]=pair(rows["base"][h],rows["channel"][h])
    for key in ("base","channel"):
        for alternate in ("first","static","nearest","competition","selective"):
            compare[key+"_balanced_to_"+alternate] = pair(rows[key]["balanced"],rows[key][alternate])
    old,new=reports["base"]["heads"],reports["channel"]["heads"]
    x,y=old["selective"],new["selective"]
    preregistered = dict(
        closed_strict_advantage=all(new["balanced"]["correct"]>z["correct"]
                                   for z in (old["balanced"],new["first"],new["static"],new["nearest"])),
        first_template_gain=new["first"]["correct"]>old["first"]["correct"],
        selective_gain=(y["correct"]>x["correct"] and all(
                    y[k]<=x[k] for k in ("wrong","negative_false","silence_false"))),
        selective_no_errors=(y["correct"]>0 and all(
                    y[k]==0 for k in ("wrong","negative_false","silence_false"))),
    )
    print(json.dumps(dict(seals=PRED,aggregate_crosschecked=True,detected_faults=faults,
                          digit_order=["hit","miss","skip"],control_order=["declined","accepted"],
                          comparisons=compare,preregistered=preregistered),sort_keys=True,indent=2))


if __name__=="__main__":
    main()
