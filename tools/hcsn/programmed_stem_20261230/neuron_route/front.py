"""The forecast path has one input, a flat list of prompts. No fact graph is indexed here."""
from bridge import *
from model import Reader, CUES, words
from native import Native
from itertools import product
from types import SimpleNamespace
from tempfile import TemporaryDirectory

MODES=('field','flat','single','order','reverse')
NULL=(0,0,0,0,0,0)
COUNTRY=(30,36,37,38)
NEXT={17:COUNTRY,495:COUNTRY,1376:COUNTRY,36:(17,1376),37:(282,)}
def chains(rs=()):
    if len(rs)>=2:yield rs
    if len(rs)<4:
        for r in NEXT.get(rs[-1],()) if rs else REL:
            yield from chains((*rs,r))
TYPES=tuple(chains())

class Programs(Reader):
    """The last field is an opaque negative program ID, never an entity."""
    def __init__(self,lex,op,temp):
        self.lex=SimpleNamespace(locate=lex.locate,labels=defaultdict(lambda:''))
        self.cell=SimpleNamespace(op=op)
        self.kernels=temp
        self.by_anchor=defaultdict(list)
    def lookup(self,a):
        return self.by_anchor[a]
    def parse(self,prompt):
        self.by_anchor.clear()
        q=words(prompt)
        if not 1<=len(q)<=180:return 'length',{},0
        anchors=self.lex.locate(q)
        if not anchors:return 'anchor',{},0
        hits={r:set() for r in REL}
        for r in REL:
            for cue,_ in CUES[r]:
                for i in range(len(q)-len(cue)+1):
                    if q[i:i+len(cue)]==cue:hits[r].add((i,i+len(cue)))
        # Bound pathological forms before invoking the unmodified weighted reader.
        if len(anchors)>12 or sum(map(len,hits.values()))>24:return 'capacity',{},0
        occupied=set()
        for j,h,a in anchors:
            ok={r:[(l,u) for l,u in hits[r] if l>=h or u<=j] for r in REL}
            for seq,rs in enumerate(TYPES):
                if (a,seq) in occupied:continue
                groups=[ok[r] for r in rs]
                if not all(groups):continue
                disjoint=False
                for spans in product(*groups):
                    z=sorted(spans)
                    if all(s[1]<=t[0] for s,t in zip(z,z[1:])):
                        disjoint=True
                        break
                if not disjoint:continue
                occupied.add((a,seq))
                u=a
                trail=[]
                for k,r in enumerate(rs):
                    v=-(a*len(TYPES)+seq)*8-k
                    trail.append((u,r,v))
                    u=v
                self.by_anchor[a].append(tuple(trail))
        if not occupied:return 'no_typed_chain',{},0
        choice,_,_=self.query(prompt,MODES[:-1])
        out={}
        for name,answer in choice.items():
            if answer is not None:
                _,trail=answer
                need(all(v<0 for _,_,v in trail))
                out[name]=C.query(trail[0][0],*(r for _,r,_ in trail))
        if 'field' in out:
            a,n,*tail=out['field']
            out['reverse']=C.query(a,*reversed(tail[:n]))
        return ('route' if 'field' in out else 'tie_or_low_score'),out,len(occupied)

def formal_sample(questions,plan):
    # Fixed 24 blind positions, then up to 96 additional lexical admissions. No graph selection.
    pos={}
    for i,q in enumerate(questions):
        pos.setdefault(sha(b'NRP1-fixed-v1\0'+q.encode()),i)
    order=[pos[k] for k in sorted(pos)]
    blind=order[:24]
    extra=[i for i in order[24:] if plan[i]!=NULL][:96]
    stop=24+len(extra)
    return blind+extra,[plan[i] for i in blind+extra]+[NULL]*(-stop%24)

def plan(corpus,deps,folder):
    payload=read(corpus/'questions.json')
    need(all(type(q) is str for q in payload))
    need(sig(payload)==read(FP/'SEAL.json')['inputs'])
    d=lexicon()
    meta=read(FP/'NATIVE.json')
    stream={m:[] for m in MODES}
    flags=[]
    counts=Counter()
    with TemporaryDirectory(dir=folder) as td:
        h=Native(deps,Path(td))
        for row in ('edge','match'):
            need(h.meta[row]['src']==meta['meta'][row]['src'])
            need(h.meta[row]['obj']==meta['meta'][row]['obj'])
        parser=Programs(d,h,meta['temporal'])
        for q in payload:
            reason,r,n=parser.parse(q)
            flags.append(reason)
            counts[n]+=1
            for k in MODES:stream[k].append(r.get(k,NULL))
        need(h.calls['edge']==0 and h.calls['match']>0)
        calls=h.calls.copy()
    idx,physical=formal_sample(payload,stream['field'])
    summary={'inputs':sig(payload),'lexicon':d.digest,'calls':calls,'grammar_size':len(TYPES),
             'counts':dict(Counter(flags)),'typed_candidates':dict(sorted(counts.items())),
             'paths':sig(stream),'sample':sig(idx),'formal_n':len(idx),'slots':len(physical)}
    return stream,flags,idx,physical,summary
