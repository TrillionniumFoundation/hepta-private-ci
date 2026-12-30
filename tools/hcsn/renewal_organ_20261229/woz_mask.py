"""Mask one slot only while looking for feedback. Keep the parent intact at inference."""
from pathlib import Path
import re, sys, argparse, json
from hashlib import sha1, sha256
from collections import Counter
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from woz_rewrite import (c,h,obs,need,digest,suggestion,unit,LABELS,LIMIT,KEY,
                         future_receipt,line_stream,weights)
META={"repo":"budzianowski/multiwoz","commit":"fe0c8e65cfcd8462bd33c86e35f21addc84ca82b","tree":"2f5c0eb41655b9c4207b584b88ded777170925ce","files":[["data/MultiWOZ_2.2/train/dialogues_001.json","1ab08d377750e83493095b0eb1249df81a99ba21",10678768],["data/MultiWOZ_2.2/train/dialogues_002.json","d182eae43341a44ebe3807ed61e829d73dc34a84",10779713]]}

def messages(split,root):
    if split in ("dev","test"):
        yield from obs.messages(split,root)
        return
    need(split=="extra" and META["commit"]==obs.metadata()["commit"],"split")
    for path,oid,size in META["files"]:
        raw=(root/path).read_bytes()
        need(len(raw)==size and sha1(b'blob %d\0'%size+raw).hexdigest()==oid,"held file")
        for di,d in enumerate(json.loads(raw)):
            earlier=""
            first=True
            for ti,t in enumerate(d["turns"]):
                role,line=t["speaker"],t["utterance"]
                need(role in ("USER","SYSTEM") and type(line)==str,"type")
                if role=="USER":
                    u=sha256(f"{META['commit']}/{path}/{di}/{ti}".encode()).hexdigest()
                    yield u,first,line,earlier
                    earlier=""
                    first=False
                else:
                    earlier=line
            need(not first,"no users")


def build(root):
    e=h.CarryNative()
    checks=[(set(),set()) for _ in LABELS]
    hits=Counter()
    history=[]
    old=[0]*LIMIT
    for (uid,first,line,prev),(d,reply) in zip(obs.messages("dev",root),line_stream(root,"dev"),strict=True):
        if first:
            model=c.Circuit(e)
        base=model.turn(line,prev)['system']
        v=suggestion(line,prev,{k:x for k,x in base.items() if k!=KEY},model.context)
        if not v:
            continue
        k,amount=v
        hits[k]+=1
        feedback=future_receipt(reply)
        if not feedback:
            continue
        checks[k][int(amount!=feedback)].add(d)
        active=weights(checks)
        if old!=active:
            history.append(dict(row=k,enabled=active[k]!=0,version=digest(active)))
            old=active
    active=weights(checks)
    need(active==old,"generation")
    return dict(views=[dict(name=name,candidates=hits[k],positive=len(ok),contradicted=len(bad))
                for k,(name,(ok,bad)) in enumerate(zip(LABELS,checks,strict=True))],
                generations=history,coefficients=active,sha=digest(active),calls=e.calls,
                training_split="dev",explicit_gold_feedback=False,external_actions=0)


def predict(split,root,table):
    """Admission of an extra field never changes a previously present field."""
    e=h.CarryNative()
    arms={k:[] for k in ("latch","system","fixed","adaptive","immediate","rollback")}
    uids=sha256()
    changed=Counter()
    for uid,first,line,prev in messages(split,root):
        uids.update(uid.encode())
        if first:
            model=c.Circuit(e)
            overlay=dict(fixed=0,adaptive=0,immediate=0,rollback=0)
        before=model.turn(line,prev)
        base=before['system']
        for name in ("latch","system"):
            arms[name].append(before[name])
        v=suggestion(line,prev,base,model.context)
        for name in overlay:
            if KEY in base or name=="immediate" or re.search(c.NEG,c.compact(line)):
                overlay[name]=0
            if v:
                k,n=v
                w=(h.S if name=="fixed" else 0 if name=="rollback" else table[k])
                if (x:=unit(e,w,n)):
                    overlay[name]=x
            row=dict(base)
            if overlay[name] and KEY not in row:
                row[KEY]=str(overlay[name])
            need(row.items()>=base.items() and row.keys()-base.keys()<=set([KEY]),"locality")
            if row!=base:
                changed[name]+=1
            arms[name].append(row)
    need(arms['rollback']==arms['system'],"rollback failed")
    if split in ('dev','test'):
        proof=json.loads((ROOT/'results/woz_seal.json').read_bytes())[split]
        need(uids.hexdigest()==proof["uids_sha256"],"UID alignment")
        for n in ('system','latch'):
            need(digest(arms[n])==proof['arms'][n]['hash'],"changed parent")
    return dict(sha={n:digest(a) for n,a in arms.items()},changed=changed,users=len(arms['system']),
                uids=uids.hexdigest(),calls=e.calls),arms


def controls():
    e=h.CarryNative()
    props=[(set(),set()) for _ in LABELS]
    check=[]
    for k in range(LIMIT):
        for seq,(positive,negative) in enumerate(((0,0),(1,0),(2,0),(2,1))):
            props[k]=(set(range(positive)),set(range(negative)))
            w=weights(props)
            need(w[k]==h.S*int(seq==2) and not any(w[:k]+w[k+1:]),"local trigger")
            for v in (*range(1,11),15):
                y=unit(e,w[k],v)
                need(y==(v if seq==2 else 0),"readout")
                check.append(y)
        props[k]=(set(),set())
    return dict(checks=len(check),digest=digest(check),calls=e.calls)


def main(a):
    report=dict(source=sha256(Path(__file__).read_bytes()).hexdigest(),editor=build(a.root),
                controls=controls(),subset=a.subset)
    streams={}
    for name in (("dev","test") if a.subset=="previous" else ("extra",)):
        report[name],streams[name]=predict(name,a.root,report['editor']['coefficients'])
    if a.score is None:
        return report
    need(json.loads(a.score.read_bytes())==report,"sealed")
    import woz_grade as grade
    result=dict(seal=sha256(a.score.read_bytes()).hexdigest(),external_actions=0,production_admission=False)
    for split,arms in streams.items():
        data={n:v for n,v in arms.items() if n not in ('system','latch')}
        data['latch']=arms['system']
        if split=="extra":
            scores=grade._evaluate(grade._corpus(a.root,META["files"]),grade._seal(data))
        else:
            scores=grade.grade(split,a.root,data)
        need(scores['uids_sha256']==report[split]['uids'],"score slots")
        result[split]=dict(baseline_named_latch="system",panels=scores["panels"],
                           train_people=scores["fields"][KEY],bootstrap=scores["bootstrap"])
    return result


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("root",type=Path)
    ap.add_argument("--subset",choices=("previous","extra"),default="previous")
    ap.add_argument("--score",type=Path)
    print(json.dumps(main(ap.parse_args()),sort_keys=True,separators=(",",":")))
