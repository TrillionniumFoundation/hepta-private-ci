"""Prewritten sparse reserve heads and post-hoc Hamming lower bounds."""
from memory import (BASE,CTX,ROOT_B,R,MODEL,PUBLIC,F,np,math,json,codec,sha256,
                    HERE,context,worlds,request,pressure,inputs,action,possible,
                    OWN,Counter,sys,gzip,descendants,weight,MARGIN)
from closure import Complete,SEED as OLD_SEED
from refinement import plan,score
from assessment import hash_file
from sparse_action import support,actuate
from edits import next_state
from experiment import E6

PIN="3d6fd7e24db31bed2766c5a603de25fefc438635c9a8f949ac3e994009135429"
SEED=5741120061
A=.025
U=math.sqrt((R*R-2*A*A)/(3+2*.8**2))


def reload_exact(changes,p,state,y):
    """Audit one static combination. Executability is checked after selection."""
    m=codec.decode(PUBLIC)
    net=m["network"]
    total=F(0)
    backups=[]
    for row,j,value in changes:
        a,i=(net["b2"],row) if j==48 else (net["w2"][row],j)
        total+=(F(float(value))-F(float(a[i])))**2
        backups.append((a,i,a[i]))
        a[i]=float(value)
    assert total<=F(25,64) and len(changes)<=5
    assert len(set((r,j) for r,j,v in changes))==len(changes)
    blob=gzip.compress(codec.canonical(m),mtime=0)
    actor=CTX.deploy["NumpyPolicy"](codec.decode(blob))
    out=actor.predict(p,state)
    others=max(v for j,v in enumerate(out["q"]) if j!=4+y and CTX.legal(p,state)[j])
    assert action(p,state,out)==4+y and out["q"][4+y]-others>=MARGIN/2
    for a,i,value in backups:
        a[i]=value
    assert gzip.compress(codec.canonical(m),mtime=0)==PUBLIC
    return sha256(blob).hexdigest()


class Reserve:
    def __init__(self,base):
        self.base=base
        b=BASE.network
        extra=[ROOT_B[j]-R*math.sqrt(.8) for j in range(3)]
        extra+=[ROOT_B[j]-U-d for j in range(3) for d in (A,-A)]
        extra+=[ROOT_B[3]+d*U for d in (-1,1)]
        extra+=[v+d*.8*U for v in b["w2"][3] for d in (-1,1)]
        assert len(extra)==107
        self.extra=np.frombuffer(np.asarray(extra,dtype="<f8").tobytes(),dtype="<f8")
        self.audit=dict(words=127,bytes=len(base.payload)+self.extra.nbytes,
            sha=sha256(base.payload+self.extra.tobytes()).hexdigest())
        self.reloaded={}

    def validate(self,p,state,changes,y):
        tag=tuple(changes)
        if tag not in self.reloaded:
            self.reloaded[tag]=reload_exact(changes,p,state,y)

    def choose(self,p,state,pred,y):
        old=self.base.pick(p,state,pred,F(y))
        if old:
            return ("old",old[0])
        sign=2*y-1
        active=[j for j in range(3) if CTX.legal(p,state)[1+j]]
        active.sort(key=lambda j:-pred["q"][j+1])
        primary=active[0]
        def valid(changes):
            shifted=list(pred["q"][1:4])
            z=pred["logit"]
            for i,j,value in changes:
                if i<3:
                    shifted[i]+=value-ROOT_B[i]
                elif j==48:
                    z+=value-ROOT_B[3]
                else:
                    z+=(value-BASE.network["w2"][3,j])*h[j]
            margin=sign*math.tanh(z/2)-max([0.]+[shifted[i] for i in active])
            if margin>=MARGIN/2+1.e-12:
                self.validate(p,state,changes,y)
                return True
            return False
        # The first Belief step is already in the frozen 20-word vocabulary.
        index=next(i for i,t in enumerate(self.base.keys) if t[3]==sign)
        value=self.base.words[self.base.reuse[index,3]]
        first=[(primary,48,self.extra[primary]),(3,48,value)]
        if valid(first):
            return ("pair",primary,y)
        if len(active)<2:
            return
        h=inputs(p,state,pred)
        ids=np.argsort(-np.abs(h[:48]),kind="stable")[:2].tolist()
        changes=[(j,48,self.extra[3+2*j+k]) for k,j in enumerate(active)]
        changes.append((3,48,self.extra[9+y]))
        for j in ids:
            pos=int(sign*h[j]>0)
            changes.append((3,j,self.extra[11+2*j+pos]))
        if valid(changes):
            return ("five",active,y,ids)

    def pick(self,p,state,pred,q):
        prior=self.base.pick(p,state,pred,q)
        if prior:
            return tuple(("old",i) for i in prior)
        chosen=[self.choose(p,state,pred,y) for y in possible(q)]
        return tuple(chosen) if all(chosen) else None


def lower_bound(p,s,pred,y,k):
    active=[j for j in range(3) if CTX.legal(p,s)[1+j]]
    if len(active)!=2:
        return
    # Sum half of the two required signed inequalities. Only three rows enter.
    h=inputs(p,s,pred)
    rhs=sum(F(pred["q"][j+1]) for j in active)-(2*y-1)*F(pred["logit"])-F(1,10**10)
    terms=sorted([F(float(v))**2 for v in h]*3,reverse=True)
    cap=F(25,64)*sum(terms[:k])
    if rhs>0 and rhs**2>cap:
        return dict(excludes=k,required=float(rhs),maximum=math.sqrt(float(cap)),
                    squared_gap=str(rhs**2-cap))


def diagnose(reserve):
    saved=json.loads((HERE/"closure.json").read_text())
    samples=worlds.sample(OLD_SEED,2048,"pm_closure")
    cases=[]
    for kind,panel in saved["panels"].items():
        for item in panel["examples"]:
            i=int(item["id"].rsplit("/",1)[1])
            p=pressure(samples[i],kind)
            s=CTX.initial(p)
            for a,e in item["prefix"]:
                assert a==action(p,s,BASE.predict(p,s))
                s=next_state(p,s,a,e)
            pred=BASE.predict(p,s)
            leaves=descendants(p,s,(),None,[])
            q,_=request(p,pred,leaves,s)
            assert str(q)==item["q"]
            key=reserve.pick(p,s,pred,q)
            arms=[]
            for y in possible(q):
                for k in range(1,10):
                    candidate=support(p,s,pred,[y],k,"direct").get(("joint",y))
                    if candidate:
                        assert actuate(p,s,candidate,y) is not None
                        break
                else:
                    raise AssertionError("no upper witness")
                arms.append(dict(y=y,support=k,cost=candidate[1],certificate=lower_bound(p,s,pred,y,k-1)))
            cases.append(dict(kind=kind,index=i,tick=s["tick"],q=str(q),chosen=key,
                              logits=pred["q"],z=pred["logit"],arms=arms))
    return cases


def evaluate(rows,law):
    out=score(rows,law)
    out["complete"]=out.pop("four")
    out["reserve"]=out.pop("nine")
    return out


def run():
    pins={f:hash_file(HERE/f) for f in ("HARD.md","reserve.py","closure.py","closure.json",
                                        "compact.py","memory.py","refinement.py")}
    assert pins["HARD.md"]==PIN
    first=Complete()
    last=Reserve(first)
    problems=diagnose(last)
    samples=worlds.sample(SEED,4096,"pm_reserve")
    groups={name:[plan(pressure(p,name),first,last) for p in (samples if name=="mixed" else samples[:512])]
            for name in ("iid","stress","mixed")}
    hashes={name:sha256(codec.canonical([r["seal"] for r in group])).hexdigest()
            for name,group in groups.items()}
    audit=sorted(last.reloaded.values())
    frozen=sha256(codec.canonical([pins,last.audit,audit,hashes])).hexdigest()
    print("Reserve sealed",frozen,file=sys.stderr,flush=True)
    law=context.load_independent(codec.decode(E6)["nominal_raw"],31)
    panels={}
    for name,rows in groups.items():
        counts=Counter()
        for r in rows:
            counts.update(r["counts"])
        examples=sum([r["witnesses"] for r in rows],[])
        panels[name]=dict(worlds=len(rows),leaves=sum(len(r["rows"]) for r in rows),
                    counts=counts,miss_count=len(examples),examples=examples[:8],
                    learned=evaluate(rows,OWN),independent=evaluate(rows,law))
    return dict(source_pins=pins,problems=problems,bank=last.audit,reloaded=audit,seal=frozen,panels=panels)


if __name__=="__main__":
    print(json.dumps(run(),indent=1,allow_nan=False))
