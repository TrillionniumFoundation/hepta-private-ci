"""From explicit lexical coefficients to a physically editable language daughter."""
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import re, json
import numpy as np
from . import physical_actions as a, sparse_field as s, scale_replay as r, hia_action
from .scale_visit_dense import dense_history
from .scale_replay import require

HERE=Path(__file__).resolve().parent
N=150
SCALE="0.1B"
GRIDS=((1,1),(3,1),(5,2),(7,3),(9,4))
MAIN=(5,2)


def load():
    rows=(HERE/"intent_weights.txt").read_text().splitlines()
    labels=[]
    features={}
    pairs=[]
    for j,row in enumerate(rows):
        label,rest=row.split(" ",1)
        labels.append(label)
        for block in re.split(r" (?=-?\d+@)",rest):
            text,words=block.split("@")
            score=int(text)
            require(0<abs(score)<=12,"weight")
            for phrase in words.split("|"):
                require(all(re.fullmatch(r"[a-z0-9]+(?: [a-z0-9]+)*\*?",item)
                            for item in phrase.split("&")),"term syntax")
                k=features.setdefault(phrase,len(features))
                pairs.append((k,j,score))
    require(len(labels)==len(set(labels))==N and len(features)<=1024-a.J,"label or feature count")
    t=np.zeros((len(features),N),dtype=np.int64)
    for k,j,score in pairs:
        require(t[k,j]==0,"repeated coefficient")
        t[k,j]=score
    return labels,list(features),t


def tokens(text):
    require(type(text)==str,"non-text")
    return re.findall("[a-z0-9]+",text.lower().replace("'","").replace("’",""))


class Matcher:
    """Each condition contributes at most once. & is order independent, * a suffix wildcard."""
    def __init__(self,features):
        self.parts=[tuple(term.split("&")) for term in features]
        self.anywhere=set().union(*self.parts)
        self.max_words=max(v.count(" ")+1 for v in self.anywhere)
        self.initial={}
        for p in self.anywhere:
            if p.endswith("*"):
                self.initial.setdefault(p[0],[]).append(p)
    def active(self,text):
        words=tokens(text)
        seen=set()
        for n in range(1,self.max_words+1):
            for i in range(len(words)-n+1):
                phrase=" ".join(words[i:i+n])
                if phrase in self.anywhere:
                    seen.add(phrase)
                for p in self.initial.get(phrase[0],()):
                    if p.count(" ")+1==n and phrase.startswith(p[:-1]):
                        seen.add(p)
        return [i for i,v in enumerate(self.parts) if all(p in seen for p in v)]


def codes(n):
    require(type(n)==int and 1<=n<=1024-a.J,"event count")
    variables=(np.arange(32)[:,None]>>np.arange(5))&1
    basis=np.column_stack((np.ones(32,dtype=int),variables,
                           variables[:,:1]*variables[:,1:]))
    bits=(np.arange(n)[:,None]>>np.arange(10))&1
    return (1.-2.*((bits@basis.T)&1))/np.sqrt(32.)


@lru_cache(maxsize=None)
def allow(high,runner,minimum,gap):
    idx,values=hia_action.choose([[high],[runner]],[1],minimum,gap)
    require(list(values)==[high,runner] and idx in (-1,0) and
            (idx==0)==(high>=minimum and high-runner>=gap and high>runner),"unexpected VM decision")
    return idx==0


def rank(scores):
    require(scores.dtype==np.int64 and scores.shape==(N,),"class score")
    x=np.argsort(-scores,kind="stable")[:2]
    return int(x[0]),int(scores[x[0]]),int(scores[x[1]])


def pick(triple,grid):
    top,u,v=triple
    return top if allow(u,v,*grid) else -1


def fingerprint(t):
    return sha256(np.ascontiguousarray(t,dtype="<i8")).hexdigest()


class Daughter:
    def __init__(self,root,num):
        manifest=json.loads((HERE/"scale_results.json").read_bytes())
        self.program=r.program_for(SCALE)
        self.w,self.heads,self.cfg,info=a.build(root,manifest,SCALE)
        self.origin=info["template_sha256"]
        require(self.cfg.width==1024 and self.cfg.layers==24 and
                self.origin==json.loads((HERE/"physical_ui_results.json").read_bytes())
                   ["scales"][SCALE]["template_sha256"],"ACT parent")
        self.events=codes(num).astype("<f4")
        self.ref=self.audit()
        self.modified=0
        self.dst=slice(-N-a.J,-a.J)
        self.src=slice(a.J,num+a.J)
        P=self.w["input_projection.weight"].astype(float)
        self.initial=self.events@P.T
        R=np.sqrt(1/64+self.cfg.rms_eps)*np.linalg.solve(P.T@P,P.T)
        code=codes(num)@R
        def write(w,key,q):
            self.modified+=int((w[key]!=np.asarray(q,dtype=w.dtype)).sum())
            w[key]=q
        for part,slope,bias in (("gate",48,-36),("drive",.55,0),("time",0,0)):
            path="blocks.0."+part+"."
            write(self.w[path+"weight"],self.src,code*slope if slope else 0)
            write(self.w[path+"bias"],self.src,bias)
        for j in range(24):
            name=f"blocks.{j}.out."
            write(self.w[name+"weight"],self.dst,0.)
            require(not self.w[name+"bias"][self.dst].any(),"unexpected bias")
        self.matrix=self.w["blocks.0.out.weight"][self.dst,self.src].T
        self.zero=self.digest()
        b=s.af.response(np.array([[.55]]))[0,0]
        self.factor=self.cfg.effective_residual_scale*6*(b-.375)*r.sigmoid(12.)
        require(self.factor>0 and not self.matrix.any(),"empty daughter")

    def digest(self):
        return a.digest(self.w,self.program)

    def audit(self):
        scores,rec=a.forward(self.w,self.heads,self.cfg,s.act_inputs())
        require(rec["mismatch"]==0,"old ACT changed")
        return dict(events=len(scores),wire=rec["output_sha256"],
                    decoded=fingerprint(np.asarray(list(scores.values()))))

    def read(self,chunk=128):
        rows=[]
        worst=0.
        for i in range(0,len(self.events),chunk):
            x=self.events[i:i+chunk]
            h=dense_history(self.w,self.cfg,x[:,None])[:,0]
            raw=(h[:,self.dst].astype(float)-self.initial[i:i+chunk,self.dst])/self.factor
            nearest=np.rint(raw)
            worst=max(worst,float(np.abs(raw-nearest).max()))
            rows.append(nearest.astype(np.int64))
        out=np.vstack(rows)
        require(worst<.25 and np.array_equal(out,self.matrix),"unreadable matrix")
        return out,worst

    def replace(self,prior,child):
        require(prior.shape==child.shape==self.matrix.shape and prior.dtype==child.dtype==np.int64
                and np.array_equal(self.matrix,prior) and np.max(np.abs(child.astype(float)))<=12,
                "stale or unsafe update")
        try:
            self.matrix[:]=child
            out,error=self.read()
            require(np.array_equal(out,child),"failed read after write")
        except BaseException:
            self.matrix[:]=prior
            raise
        return out,dict(physical=self.digest(),decoded=fingerprint(out),error=error,
                        changed=int(np.count_nonzero(prior!=out)))


def physical(root,weights):
    m=Daughter(root,len(weights))
    blank=np.zeros_like(weights)
    first,edited=m.replace(blank,weights)
    check=m.audit()
    zero,undone=m.replace(weights,blank)
    again,replay=m.replace(blank,weights)
    require(m.ref==check==m.audit() and np.array_equal(first,again) and edited==replay and
            undone["physical"]==m.zero and not zero.any(),"locality or replay")
    return again,dict(origin=m.origin,blank=m.zero,structure=m.modified,installed=edited,undone=undone,
                      replay=replay,ACT=check,scale=SCALE,layers=m.cfg.layers,width=m.cfg.width)
