"""Synthetic mixed-service diagnostics. Build two separate guard variants in memory only."""
import json
from pathlib import Path
import sys
from hashlib import sha256
if __package__:
    from . import hia_turn_eval as e
else:
    import hia_turn_eval as e
m,h,c,p,need=e.m,e.h,e.c,e.p,e.need
HERE=Path(__file__).resolve().parent
SAMPLES={
    "plain":["Yes.","Yes, that is correct."],
    "mixed_switch":["Yes, find me a taxi.","Yes, book a flight.","Yes, check the weather."],
    "mixed_old":["Yes, order food.","Yes, play some music."],
    "topic_switch":["Yes, my reminder to book a flight is correct."],
    "topic_old":["Yes, the reminder about my train is correct."],
    "negative":["No.","Yes, but not now.","Yes, maybe.","Yes, at 8 pm.","Yes, at 7 pm or 8 pm."]}


def variant(which):
    graph=h.graph(p.ev.KEYS,p.WEIGHTS)
    if which!="original":
        roles=("service_switch",) if which=="switch" else ("service_switch","unrelated")
        rows=[i for i,(name,value,_) in enumerate(p.ev.ROWS) if name in roles and value>0]
        turn=next(fn for fn in graph["functions"] if fn["name"]=="turn")
        block=turn["blocks"][0]
        ops=block["ops"]
        check=[i for i,x in enumerate(ops) if x["attrs"].get("function")=="permits"]
        need(len(check)==1,"gate location")
        gate=ops[check[0]]
        prior=gate["args"][-1]
        need(block["term"]["values"][20]==prior,"eighth guard")
        zero=next(x["out"][0]["name"] for x in ops if x["op"]=="const" and x["attrs"]["value"]==0)
        extra=[]
        for i in rows:
            key=turn["params"][18+i]["name"]
            validated=next(x["out"][0]["name"] for x in ops
                           if x["attrs"].get("function")=="check1" and x["args"]==[key])
            ok="clear"+str(i)
            value="guard"+str(i)
            extra.append(dict(op="compare.eq",args=[validated,zero],attrs={},out=[h.h._typed(ok,"bool")]))
            extra.append(dict(op="select",args=[ok,prior,zero],attrs={},out=[h.h._typed(value)]))
            prior=value
        gate["args"][-1]=prior
        block["term"]["values"][20]=prior
        ops[check[0]:check[0]]=extra
    return m.vmcore.verify_program(graph)


def run(vm):
    pins=m.verify(vm)
    suite=[]
    for domain in c.DOMAINS:
        for category,words in SAMPLES.items():
            for word in words:
                sequence=[("USER",c.phrases(domain)[0]),("SYSTEM","Is 7 pm correct?"),
                          ("USER",word),("SYSTEM","Is 7 pm correct?"),("USER","Yes.")]
                suite.append((domain,category,sequence,"theta"))
    rows=[e.encode(d,k,i==0,s,w) for d,_,lines,k in suite for i,(s,w) in enumerate(lines)]
    variants={}
    previous=None
    for which in ("original","switch","both"):
        core=variant(which)
        out,cost=e.replay(core,rows)
        if which=="original":
            need(out==e.references(suite),"baseline")
            previous=out
        counts={}
        for idx,(domain,category,lines,mode) in enumerate(suite):
            trace=out[5*idx:5*idx+5]
            baseline=previous[5*idx:5*idx+5]
            need(trace[:2]==baseline[:2] and trace[1][3]==1,"common pending")
            scores=p.features(p.tm.norm(lines[2][1]))
            veto=(which!="original" and scores["service_switch"]>0) or (which=="both" and scores["unrelated"]>0)
            need(trace[2][12]==int(bool(baseline[2][12]) and not veto),"refined decision")
            has_clock=bool(p.tm.candidates(lines[2][1]))
            need(trace[2][5]==trace[2][12] and trace[2][22]==int(has_clock or trace[2][12]),"write ordering")
            key=counts.setdefault(category,dict(n=0,first=0,reconfirm=0))
            key["n"]+=1
            key["first"]+=trace[2][12]
            key["reconfirm"]+=trace[4][12]
        variants[which]=dict(program=sha256(core.canonical_bytes).hexdigest(),outputs=c.fp(out),cost=cost,counts=counts)
    return dict(schema="hia.turn.switch.v1",source=m.digest(HERE/"hia_turn_switch.py"),variants=variants,
                suite=c.fp(suite),episodes=len(suite),rows=len(rows),pins=pins,real_dialogues=0,device_actions=0)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
