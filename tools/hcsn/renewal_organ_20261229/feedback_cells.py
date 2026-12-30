"""Feedback edits in a sibling lexical field. No gradient, optimizer or action path.

All original scores, representation and memory weights stay frozen. Human-written
weights specify the candidates and margins. Distinct feedback selects row addresses.
"""
from collections import Counter, defaultdict
from hashlib import sha1,sha256
from pathlib import Path
import argparse
import json
import re
import numpy as np
import hia_q38 as h
from intent_patch import corpus,sha,check

ROOT=Path(__file__).resolve().parent
Q,S=h.Q,h.S
THRESHOLDS=(2,4,8)
DEFAULT=4
ACTIVE=3*S//4
ZERO=(0,)*20


def canonical(s):
    return tuple(re.findall("[a-z0-9]+",s.lower()))


def address(words):
    return sha256(b"hcsn.evidence.v1\0"+" ".join(words).encode()).hexdigest()


def cues(tokens):
    # One or two adjacent lexical tokens. No sentence keys, position or order index.
    return {address(tokens[i:i+k]) for k in (1,2) for i in range(len(tokens)+1-k)
            if all(w.isalpha() for w in tokens[i:i+k]) and
            sum(map(len,tokens[i:i+k]))>=4 and k<len(tokens)}


class Registry:
    """Compile directly into selected rows. Conflicting feedback revokes a row."""
    def __init__(self,width):
        self.width=width
        self.stats=defaultdict(lambda:[set(),set(),False])
        self.observations=set()

    def observe(self,records):
        for line,prior,y in records:
            check(0<=prior<self.width and 0<=y<self.width,"label range")
            tok=canonical(line)
            key=address(tok)
            self.observations.add(key)
            for a in cues(tok):
                items,labels,error=self.stats[a]
                items.add(key)
                labels.add(y)
                self.stats[a][2]=error or (prior!=y)

    def compile(self,k):
        check(k in THRESHOLDS,"threshold")
        rows={}
        for a,(items,labels,error) in sorted(self.stats.items()):
            if len(labels)==1 and len(items)>=k and error:
                j=next(iter(labels))
                # A changed neuron has the fixed HIA affine row (1/4,0,3/4).
                # The other rows of the same head get (1/4,0,0).
                rows[a]=[j,len(items)]
        return rows


def triggered(sentence,rows):
    winners={rows[a][0] for a in cues(canonical(sentence)) if a in rows}
    return next(iter(winners)) if len(winners)==1 else -2 if winners else -1


def hia_vote(engine,prior,chosen,width):
    check(type(prior) is int and type(chosen) is int and
          0<=prior<width and -2<=chosen<width and width in (7,64),"selector")
    # A collision between incompatible nominations falls back to the unedited head.
    if chosen<0:
        return prior
    if engine is None:
        return chosen
    out=[]
    for start in range(0,width,20):
        n=min(width-start,20)
        x=tuple(Q*int(i+start==prior) for i in range(n))+(0,)*(32-n)
        w=tuple((i,i,S-ACTIVE,0,ACTIVE*int(start+i==chosen)) for i in range(n))
        vals,carry=engine.step(x,w+((0,)*5,)*(20-n),ZERO)
        check(not any(carry) and not any(vals[n:]),"Q38 residue")
        out.extend(vals[:n])
    check(sum(out)==Q and out[chosen]>=3*Q//4 and out.index(max(out))==chosen,
          "vote does not implement approved class")
    return chosen


def predict(lines,base,rows,width,engine=None):
    dest=[triggered(s,rows) for s in lines]
    new=[hia_vote(engine,int(b),v,width) for b,v in zip(base,dest,strict=True)]
    return new,dict(rows=len(new),nominations=sum(d>=0 for d in dest),
                    conflicts=dest.count(-2),changed=sum(int(a!=b) for a,b in zip(new,base)),
                    trace=sha256(bytes(new)).hexdigest())


def compare(y,base,edited):
    check(len(y)==len(base)==len(edited),"aligned")
    c=Counter((int(a)==int(t),int(b)==int(t)) for t,a,b in zip(y,base,edited))
    return dict(n=len(y),initial=c[True,False]+c[True,True],
                edited=c[False,True]+c[True,True],wins=c[False,True],
                losses=c[True,False],net=c[False,True]-c[True,False])


def unpack(records):
    return tuple(map(list,zip(*records,strict=True)))


def batches7(first,second):
    import terminal_cpu
    for group,folder in (("known",first),("next",second)):
        seal=json.loads((ROOT/"results"/("intent_"+group+".json")).read_text())
        lines=corpus(folder,group,0)
        labels=[terminal_cpu.NAMES.index(s) for s in corpus(folder,group,1)]
        yield group,list(zip(lines,seal["candidate"]["labels"],labels,strict=True))


def batches64(more):
    import home_field
    names=home_field.build()[0]
    ix=json.loads((ROOT/"home_folds.json").read_text())["folds"]
    prev=json.loads((ROOT/"results/home_edit/result.json").read_text())
    for k in range(2,11):
        src=more/str(k)
        files=ix[str(k)]["files"]
        raw=[]
        for j,name in enumerate(names):
            file=name+".txt"
            b=(src/file).read_bytes()
            check(sha1(b"blob %d\0"%len(b)+b).hexdigest()==files[file],"HWU source")
            raw.extend((s.strip(),j) for s in b.decode("utf-8-sig").splitlines() if s.strip())
        order=np.random.default_rng(290642+k).permutation(len(raw))
        receipt=ROOT/"results/home_edit"/("sealed-%d.json"%k)
        check(sha(receipt)==prev["rows"][k-2]["receipt"],"HWU prior")
        base=json.loads(receipt.read_text())["arms"]["edited"]
        yield str(k),[(raw[i][0],p,raw[i][1]) for i,p in zip(order,base,strict=True)]


def fold(records,bank,width,engine=None,exclude=None):
    text,base,truth=unpack(records)
    q,log=predict(text,base,bank,width,engine)
    check(all(a==b or a==v for a,b,v in zip(q,base,truth)) or exclude is not None,
          "historical interference")
    log.update(compare(truth,base,q))
    if exclude is not None:
        ids=[i for i,s in enumerate(text) if address(canonical(s)) not in exclude]
        log["new_only"]=compare(*[[v[i] for i in ids] for v in (truth,base,q)])
    return log


def history(batches,width,engine):
    book=Registry(width)
    accumulated=[]
    progression=[]
    online=[]
    for key,part in batches:
        # Predict BEFORE ingesting labels or editing the current shard.
        before=book.compile(DEFAULT)
        measure=fold(part,before,width,engine,book.observations)
        online.append(measure)
        book.observe(part)
        after=book.compile(DEFAULT)
        accumulated.extend(part)
        retained=fold(accumulated,after,width)
        check(retained["losses"]==0,"frozen reference loss")
        deleted=set(before)-set(after)
        check(all(len(book.stats[k][1])>1 for k in deleted),"invalid revocation")
        _,baseline,truth=unpack(accumulated)
        prev_ids,_=predict([x[0] for x in accumulated],baseline,before,width)
        latest_ids,_=predict([x[0] for x in accumulated],baseline,after,width)
        step=compare(truth[:-len(part)],prev_ids[:-len(part)],latest_ids[:-len(part)])
        progression.append(dict(shard=key,before_feedback=measure,new=len(set(after)-set(before)),
                                revoked=len(deleted),active=len(after),archive=retained,
                                previous_snapshot_on_previous_rows=step))
    controls={}
    for k in THRESHOLDS:
        bank=book.compile(k)
        controls[k]=dict(active=len(bank),scores=fold(accumulated,bank,width))
    stats={s:sum(row[s] for row in online) for s in ("n","initial","edited","wins","losses","net")}
    fresh={s:sum(row["new_only"][s] for row in online) for s in stats}
    return book,dict(steps=progression,thresholds=controls,online=stats,online_distinct_from_past=fresh,
                     distinct=len(book.observations),authority=False)


def produce(args):
    engine=h.CarryNative() if args.native else h.CarryAssembly()
    final={}
    report={}
    for width,parts in [(7,batches7(args.known,args.second)),(64,batches64(args.home))]:
        book,r=history(parts,width,engine)
        final[str(width)]=book.compile(DEFAULT)
        report[str(width)]=r
    record=dict(rule="pure_distinct_feedback",threshold=DEFAULT,fields=final,
                inactive=[S,0,0],selected=[S-ACTIVE,0,ACTIVE],rest=[S-ACTIVE,0,0],
                priority="conflict_returns_original",authority=False)
    with args.weights.open("x") as f:
        json.dump(record,f,sort_keys=True,separators=(",",":"))
        f.write("\n")
    return dict(weights=sha(args.weights),runner=sha(Path(__file__)),engine=engine.backend,
                calls=engine.calls,history=report,scope="observed public labels only",
                no_device_actions=True,production_admission=False)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    for x in ("known","second","home","weights"):
        ap.add_argument(x,type=Path)
    ap.add_argument("--native",action="store_true")
    print(json.dumps(produce(ap.parse_args()),indent=2,sort_keys=True))
