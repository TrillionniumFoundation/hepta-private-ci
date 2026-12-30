"""Directly edit a sparse HIA readout from later *textual* corroboration.
Only the builder sees later system responses. Neither builder nor infer reads
reference state values or actions. The final evaluation is a separate command.
"""
import argparse
import json
import re
from hashlib import sha256
from pathlib import Path
from collections import Counter
import woz_cell as c
import woz_predict as obs
import hia_q38 as h

ROOT=Path(__file__).resolve().parent
KEY="train-bookpeople"
LIMIT=8
N=c.NUM_RE
TERMS=r"(?:people|passengers?|tickets?|seats?|guests?|persons?|of us|adults?|travell?ers?)"
EXPLICIT=r"\b("+N+r")[- ]+"+TERMS+r"\b"
RECEIPT=r"\b(?:booked|booking|reservation|confirmed|tickets?|seats?|passengers?|reference|ref ?(?:#|number|code))\b"
NUMBERS=re.compile(r"\b("+N+r")\b")
LABELS=("count","for_count","short_amount","other_amount","same","self","pair","plain_number")
need=c.need

def digest(x):
    return sha256(obs.chars(x)).hexdigest()

def valid(number):
    return number in range(1,11) or number==15

def number_candidates(s):
    found=set()
    for m in NUMBERS.finditer(s):
        v=c.number(m[1])
        if not valid(v):
            continue
        if s[:m.start()].endswith((':','.')) or re.search(
                r"\b(?:at|after|by|before|from|until|past|within|in|about)\s+$",s[:m.start()]):
            continue
        if re.match(r"(?:[:.]\d|\s*(?:am|pm|nights?|days?|stars?|pounds?|minutes?|hours?|rooms?|weeks?)\b)",s[m.end():]):
            continue
        found.add(v)
    return found

def suggestion(line,previous,base,context):
    """All candidate keys and values come from observed text and earlier state."""
    s,p=map(c.compact,(line,previous))
    if KEY in base or re.search(c.NEG,s) or re.search(r"\b(?:not|instead|but|who|why|price|cost|fare|cancel)\b",s):
        return
    explicit_domain=bool(re.search(r"\b(?:train|trains|rail|railway|tickets?|passengers?)\b",s))
    if not (explicit_domain or context==2 or 'train-day' in base and re.search(c.ASK_COUNT,p)):
        return
    if not explicit_domain and re.search(r"\b(?:hotel|night|restaurant|table|dinner|taxi|cab|museum|attraction)\b",s):
        return
    ask=bool(re.search(c.ASK_COUNT,p) or re.search(r"\b(?:how many|number of) (?:tickets?|passengers?|seats?|are going)\b",p))
    book=bool(re.search(c.BOOK,s) or re.search(r"\b(?:purchase|buy|passengers?|travell?ing|ticket|group|party)\b",s))
    amounts=number_candidates(s)
    if re.search(r'\b(?:same (?:number|party|group|amount|people)|as many (?:tickets|seats)|all of us)\b',s):
        other={int(base[k]) for k in ('hotel-bookpeople','restaurant-bookpeople') if k in base}
        if len(other)==1 and not amounts:
            return 4,other.pop()
        return
    if re.search(r"\b(?:just (?:me|myself)|only (?:me|myself)|myself only|on my own|travell?ing alone|by myself)\b",s):
        if amounts<={1}:
            return 5,1
        return
    if re.search(r"\b(?:both of us|my (?:partner|friend|wife|husband) and i|me and my (?:partner|friend|wife|husband))\b",s):
        if amounts<={2}:
            return 6,2
        return
    if len(amounts)!=1:
        return
    v=amounts.pop()
    if re.search(EXPLICIT,s):
        return 0,v
    if re.search(r"\b(?:for|party of|group of) (?:the )?"+N+r"\b",s):
        return 1,v
    if ask:
        return 2,v
    if book:
        return 3,v
    if re.fullmatch(N+r"[.,! ]*(?:please[.!]?)?",s):
        return 7,v


def future_receipt(text):
    """Conservative proxy from the immediately following system text."""
    s=c.compact(text)
    if not re.search(RECEIPT,s) or re.search(
            r"\b(?:not|unable|no|sorry|can't|cannot|failed|unavailable|refuse)\b",s):
        return
    values={c.number(v) for v in re.findall(EXPLICIT,s) if valid(c.number(v))}
    return c.one(values)


def unit(engine,allow,v):
    # Row is a local projection of a pointer to the proposed number or a zero.
    # Reversal restores the original zero row exactly.
    need(allow in (0,h.S) and valid(v),"weight")
    y,r=engine.step((v,)+(0,)*31,((0,1,allow,0,0),)+(c.ZERO,)*19,c.Z)
    need(not any(r) and y[0] in (0,v),"new value")
    return y[0]


def line_stream(root,split):
    """Rebuild the original verified order with a separate feedback stream."""
    meta=obs.metadata()
    for path,oid,size in meta["files"]:
        if f"/{split}/" not in path:
            continue
        b=(root/path).read_bytes()
        from hashlib import sha1
        need(len(b)==size and sha1(b"blob %d\0"%size+b).hexdigest()==oid,"corpus")
        for di,d in enumerate(json.loads(b)):
            for ti,t in enumerate(d['turns']):
                if t['speaker']=='USER':
                    after=d['turns'][ti+1:ti+2]
                    reply=after[0]['utterance'] if after and after[0]['speaker']=='SYSTEM' else ''
                    yield (path,di),reply


def weights(proofs,deny=False):
    # Each dialogue may corroborate a family at most once.
    return [h.S if not deny and len(ok)>=2 and not bad else 0 for ok,bad in proofs]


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
        v=suggestion(line,prev,base,model.context)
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
    for uid,first,line,prev in obs.messages(split,root):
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
    proof=json.loads((ROOT/'results/woz_seal.json').read_bytes())[split]
    need(uids.hexdigest()==proof["uids_sha256"],"UID alignment")
    for n in ('system','latch'):
        need(digest(arms[n])==proof['arms'][n]['hash'],"changed parent")
    return dict(sha={n:digest(a) for n,a in arms.items()},changed=changed,users=len(arms['system']),
                uids=uids.hexdigest(),calls=e.calls),arms


def main(a):
    report=dict(source=sha256(Path(__file__).read_bytes()).hexdigest(),editor=build(a.root))
    streams={}
    for name in ("dev","test"):
        report[name],streams[name]=predict(name,a.root,report['editor']['coefficients'])
    if a.score is None:
        return report
    need(json.loads(a.score.read_bytes())==report,"sealed")
    import woz_grade as grade
    result=dict(seal=sha256(a.score.read_bytes()).hexdigest(),external_actions=0,production_admission=False)
    for split,arms in streams.items():
        # Use the original assessor with the stronger system parent as paired baseline.
        data={n:v for n,v in arms.items() if n not in ('system','latch')}
        data['latch']=arms['system']
        scores=grade.grade(split,a.root,data)
        need(scores['uids_sha256']==report[split]['uids'],"score slots")
        result[split]=dict(baseline_named_latch="system",panels=scores["panels"],
                           train_people=scores["fields"][KEY])
    return result


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("root",type=Path)
    ap.add_argument("--score",type=Path)
    print(json.dumps(main(ap.parse_args()),sort_keys=True,separators=(",",":")))
