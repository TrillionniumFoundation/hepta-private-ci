"""No future turn, frame, API metadata or user identifier reaches a draft head.
Scores use same original target and population as argument_replay.
"""
import json
from hashlib import sha256
from collections import Counter
from pathlib import Path
import argument_state as mem
import argument_experiment as exp
import argument_score as score
import hia_q38 as h
from argument_replay import PINS,check,dev,test,ROOT


def history(split,folder,seal):
    entries=test if split=="test" else dev
    w=9 if split=="test" else 10
    _,t=entries.metadata()
    tokens=(seal/"predictions.json").read_bytes()
    check(sha256(tokens).hexdigest()==PINS[split],"class alignment")
    fixed=json.loads(tokens)
    for entry in entries.plan(t):
        raw=(folder/entry[0]).read_bytes()
        verified=list(entries.input_stream(raw,entry,t))
        block=fixed[entry[0][-8:-5]]
        classes=bytes.fromhex(block["rows"])
        check(len(classes)==len(verified)*w and block["uids"]==sha256(
            "".join(u for u,_,_ in verified).encode()).hexdigest(),"alignment")
        n=0
        for record in json.loads(raw,object_pairs_hook=score.unique):
            last=""
            first=True
            for k,turn in enumerate(record["turns"]):
                check(turn["speaker"]==("SYSTEM" if k%2 else "USER"),"order")
                utterance=turn["utterance"]
                if k%2:
                    last=utterance
                else:
                    u,b,line=verified[n]
                    check(first==b and line==utterance,"desync")
                    yield u,first,line,last,classes[n*w+2]
                    first=False
                    n+=1
        check(n==len(verified),"missing rows")


def predict(split,folder,seal):
    modes=("reset","user","both")
    results={k:[] for k in modes}
    engine=h.CarryNative()
    audit={n:Counter() for n in modes}
    spans={n:Counter() for n in modes}
    ordered=sha256()
    for uid,first,text,prior,label in history(split,folder,seal):
        if first:
            states={k:mem.DraftState(engine) for k in modes}
            seen={}
        ordered.update(uid.encode())
        for name in modes:
            st=states[name]
            if name=="reset":
                st.reset()
            old=prior if name=="both" else ""
            item=st.step(text,label,old)
            results[name].append(item)
            audit[name][st.status]+=1
            if name=="both":
                seen["USER",st.turn]=text
                seen["SYSTEM",st.turn-1]=prior
            if item is None:
                continue
            trace=st.trace()
            check(trace.keys()==item["parameters"].keys(),"literal provenance")
            for key,where in trace.items():
                r,n=where["role"],where["turn"]
                check(n>=1 and (r=="USER" and n<=st.turn or r=="SYSTEM" and n<st.turn and name=="both"),
                      "visibility")
                latest=r=="USER" and n==st.turn
                source=text if latest else seen[r,n]
                check(source[where["start"]:where["end"]]==item["parameters"][key],"invented value")
                spans[name]["current" if latest else r]+=1
    arms={}
    adapt=0
    for k,rows in results.items():
        study,calls=exp.grid(split,rows)
        for i in ("raw","joint"):
            arms[k+"_"+i]=study[i]
        adapt+=calls
    receipt=dict(uids=ordered.hexdigest(),classifier=PINS[split],views=exp.overview(arms),
             status=audit,spans=spans,engine=engine.backend,h_steps=engine.calls,grid_steps=adapt)
    return receipt,arms


def main(args):
    specs={"test":(args.test,args.test_seal),"dev":(args.dev,args.dev_seal)}
    field_pins=json.loads((ROOT/"results/argument_field_seal.json").read_bytes())
    report=dict(pins={n:sha256((ROOT/n).read_bytes()).hexdigest() for n in (
        "argument_dialogue.py","argument_state.py","argument_state_unit.py",
        "results/argument_field_seal.json","argument_head.py","argument_score.py")})
    for k,v in field_pins['pins'].items():
        check(sha256((ROOT/k).read_bytes()).hexdigest()==v,"field pin")
    arms={}
    for split,(folder,seal) in specs.items():
        report[split],arms[split]=predict(split,folder,seal)
        check(report[split]['uids']==field_pins[split]['uids'],"UID pin")
    if args.score is None:
        return report
    check(report==json.loads(args.score.read_bytes()),"state seal")
    out=dict(sealed=sha256(args.score.read_bytes()).hexdigest(),actions=0,production_admission=False)
    for split,(folder,seal) in specs.items():
        _,x=exp.prior.predict(split,folder,seal)
        base,_=exp.grid(split,x)
        check(exp.overview(base)==field_pins[split]['arms'],"frozen baseline")
        data=dict(raw=base["raw"],joint=base["joint"],**arms[split])
        out[split]=exp.evaluate(split,folder,data,report[split]["uids"])
    return out

if __name__=="__main__":
    print(json.dumps(main(exp.parser().parse_args()),sort_keys=True,indent=2))
