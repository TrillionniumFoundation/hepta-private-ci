"""A binary field on ordered output transitions, with exact local preservation.

These data-derived constraints reuse the labelled SGD test outcome. They must
be evaluated on new data. No service, state label or utterance enters this layer.
"""
import json
import sys
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
import hia_q38 as h

ROOT=Path(__file__).resolve().parent
BANS=((0,2),(59,61),(52,53))
SOURCE="62eaf94b1f58346038806dd2b77c1a5df7604c74a82bd778c243b20a56135d21"


def check(test,error):
    if not test:
        raise ValueError(error)


def table():
    return tuple(tuple((0,1,h.S,0,0) if (a,b) in BANS else (0,1,0,h.S,0)
                       for b in range(64)) for a in range(64))


W=table()
TENSOR=sha256(json.dumps(W,separators=(",",":")).encode()).hexdigest()
STEP=h.Q//64


def apply(engine,prior,candidate):
    check(all(type(v) is int and 0<=v<64 for v in (prior,candidate)),"decision domain")
    y,r=engine.step((prior*STEP,candidate*STEP)+(0,)*30,
                    (W[prior][candidate],)+((0,)*5,)*19,(0,)*20)
    check(not any(r) and not any(y[1:]) and y[0]%STEP==0,"selection")
    return y[0]//STEP


def stress(engine):
    changed=[]
    for a in range(64):
        for b in range(64):
            v=apply(engine,a,b)
            check(v in (a,b),"no third label")
            if v!=b:
                changed.append((a,b))
    check(sorted(changed)==sorted(BANS),"changed support")


def regression(corpus,sealdir):
    import dialogue_score as score
    import sgd_protocol as p
    raw=(sealdir/'predictions.json').read_bytes()
    check(sha256(raw).hexdigest()==SOURCE,"frozen outcome")
    pred=score.predictions(raw,json.loads((sealdir/'seal.json').read_text()),
                           ["%03d"%i for i in range(1,35)])
    contract=json.loads((ROOT/'sgd_protocol.json').read_text())
    listing=p.metadata()[1]
    e=h.CarryNative()
    stress(e)
    examples=list(score.verified_records(corpus,p.plan(listing),listing,contract,pred))
    original=score.evaluate(examples)
    check(original['gate']==json.loads((ROOT/"results/dialogue_score.json").read_text())['gate'],
          "gating decision changed")
    loss=Counter()
    gain=Counter()
    flipped=Counter()
    correct=Counter()
    def revised():
        for first,key,row,ref in examples:
            a,b=row[4],row[6]
            y=apply(e,a,b)
            if y!=b:
                flipped["first" if first else "later"]+=1
            if first and ref.get("sixty_four",("",))[0]=="mapped":
                target=ref["sixty_four"][1]
                if a!=b and a==target:
                    loss[a,b]+=1
                if a!=b and b==target:
                    gain[a,b]+=1
                if a==target and y!=target:
                    raise ArithmeticError("protected loss")
                correct[a]+=int(a==target)
            v=bytearray(row)
            v[6]=y
            v[7]=row[7] if b==y else 0
            yield first,key,bytes(v),ref
    replay=score.evaluate(revised())
    check(set(loss)==set(BANS) and sum(loss.values())==23,"audit support")
    return dict(first_mapped_loss_edges=[[a,b,n,gain[a,b]] for (a,b),n in sorted(loss.items())],
                first_updated=replay['first']['all']['sixty_four']['main'],
                first_original=original['first']['all']['sixty_four']['main'],
                later_updated=replay['later']['all']['sixty_four']['main'],
                later_original=original['later']['all']['sixty_four']['main'],
                first_dedup=replay['first']['dedup']['sixty_four']['main'],flipped=flipped,
                examples=len(examples),field=TENSOR,source=SOURCE,calls=e.calls,
                domain_checked=4096,scope="label-informed same-data regression",
                default_promotion=False,service_actions=0)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--replay",type=Path,nargs=2)
    p.add_argument("--field",type=Path)
    a=p.parse_args()
    if a.field:
        with a.field.open("x") as stream:
            json.dump(dict(sha256=TENSOR,values=W,source=SOURCE),stream,separators=(",",":"))
            stream.write("\n")
    if a.replay:
        print(json.dumps(regression(*a.replay),sort_keys=True,indent=2))
    elif not a.field:
        import dialogue_head as model
        e=h.CarryNative()
        for packet in sys.stdin:
            lines=json.loads(packet)
            check(type(lines)==list and 0<len(lines)<=200,"input")
            rows=model.process(lines,e)
            for row in rows:
                row.append(apply(e,int(row[4]),int(row[6])))
            print(json.dumps([rows,e.calls],separators=(",",":")),flush=True)


if __name__=="__main__":
    main()
