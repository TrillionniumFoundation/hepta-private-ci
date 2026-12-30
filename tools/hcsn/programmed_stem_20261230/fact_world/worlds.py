"""One bit per distinct update transaction, with the transaction/question join deliberately removed."""
from pathlib import Path
import sys,json,tempfile,random
from collections import defaultdict,Counter
HOME=Path(__file__).resolve().parent
sys.path.insert(0,str(HOME))
from native_world import Segment
sys.path.insert(0,str(HOME.parent/'fact_scope'))
from scope import Filter,Dictionary,Native,manual,pack,sha,temporal
from data import inputs,put,NAME,checked
from transfer import split
from graph import words
def batches(rows):
    groups=[tuple(inputs([row])[0]) for row in rows]
    groups=sorted(set(groups))
    random.Random(42773).shuffle(groups)
    return groups
def prepare(old,ext,dest):
    dest.mkdir(exist_ok=True)
    for name,rows in [('dev',checked((old/NAME).read_bytes())),('new',split(old,ext)[0])]:
        writes,prompts=inputs(rows)
        groups=batches(rows)
        assert writes==sorted({t for group in groups for t in group})
        # Separate files with different sizes and independent ordering.
        put(dest/(name+'_batch.json'),pack(groups)+b'\n')
        put(dest/(name+'_questions.json'),pack(prompts)+b'\n')
        print(name,len(groups),len(prompts),flush=True)

def mix(groups):
    edges=[e for g in groups for e in g]
    random.Random(72013).shuffle(edges)
    result=[]
    at=0
    for g in groups:
        result.append(tuple(sorted(set(edges[at:at+len(g)]))))
        at+=len(g)
    return result
class Weights:
    """Per edge e record masks for worlds where e is readable and where it is a write."""
    def __init__(self,lex,groups,op,seg,*,prior=None):
        self.op,self.seg=op,seg
        self.n=len(groups)
        self.full=(1<<self.n)-1
        assert 0<self.n<=65536
        edits=[lex.encode(g)[0] for g in groups]
        parent,_=lex.encode(manual() if prior is None else prior)
        touched=defaultdict(int)
        owned=defaultdict(int)
        for i,m in enumerate(edits):
            for ar,values in m.items():
                touched[ar]|=1<<i
                if len(values)==1:owned[(*ar,values[0])]|=1<<i
        usable=owned.copy()
        for ar,values in parent.items():
            if len(values)==1:usable[(*ar,values[0])]|=self.full^touched[ar]
        self.by=defaultdict(list)
        self.digests=[]
        w=(self.n+7)//8
        self.nbytes=0
        self.count=0
        for t,mask in sorted(usable.items()):
            a,r,b=t
            if mask:
                self.by[a].append((r,b,mask,owned[t]))
                x=mask.to_bytes(w,'little')+owned[t].to_bytes(w,'little')
                self.digests.append([a,r,b,sha(x)])
                self.nbytes+=len(x)
                self.count+=1
        # Independent local reconstruction for small or sampled transaction columns.
        self.checks=0
        for j in sorted(set(range(0,self.n,max(1,self.n//32)))|{self.n-1}):
            single={**parent,**edits[j]}
            expected={(a,r,vs[0]) for (a,r),vs in single.items() if len(vs)==1}
            observed={(a,r,b) for a,vec in self.by.items() for r,b,mask,_ in vec if mask&(1<<j)}
            assert observed==expected
            self.checks+=1
        self.cache={}
        self.visits=0
    def extract(self):return {}
    def trace(self,anchor):
        if anchor in self.cache:return self.cache[anchor]
        result={}
        def expand(a,trail,columns,changed,used):
            for r,b,valid,write in self.by.get(a,()):
                if b in used:continue
                assert self.op.edge(a,r,a,r,b)==b
                new=trail+((a,r,b),)
                labels=columns+[valid]
                active=changed|write
                compatible=self.seg.intersect(labels,self.full,self.n)
                self.visits+=1
                if not compatible:continue
                if len(new)>=2 and active:
                    hits=self.seg.intersect(labels,active,self.n)
                    if hits:result[new]=hits
                if len(new)<4:expand(b,new,labels,active,used|{b})
        expand(anchor,(),[],0,{anchor})
        self.cache[anchor]=result
        return result
    def info(self):
        return dict(groups=self.n,edges=self.count,semantic_bits_bytes=self.nbytes,
                identity=sha(pack(self.digests)),columns_checked=self.checks,
                visits=self.visits,candidates=sum(len(z) for z in self.cache.values()))

class Blind(Filter):
    def lookup(self,a):
        return [t for t in self.cell.trace(a) if self.active&~self.demand.support(t)==0]
    def respond(self,q):
        self.active=self.demand.see(q)
        candidates={}
        for j,h,a in self.lex.locate(words(q)):
            for t in self.lookup(a):
                candidates[t]=self.cell.trace(a)[t]
        # Scores are computed once per path regardless of the number of matching groups.
        p,n,k=self.query(q,('field','flat'))
        def val(m):return p[m][0] if p.get(m) else None
        match=bool(p.get('field') and p.get('flat') and p['field'][1]==p['flat'][1])
        picked=val('field') if match else None
        winner=p['field'][1] if match else None
        z=candidates.get(winner,0)
        assert bool(z)==match
        all_bits=0
        for mask in candidates.values():all_bits|=mask
        endpoints={t[-1][2] for t in candidates}
        return dict(agree=picked,sole=picked if len(endpoints)==1 else None,
                alone=picked if all_bits.bit_count()==1 else None,
                field=val('field'),flat=val('flat')),dict(eligible=len(candidates),
                groups=all_bits.bit_count(),terminals=len(endpoints),winning=z.bit_count(),winner=winner)
def run(deps,src,out,tag):
    batches=[tuple(map(tuple,x)) for x in json.loads((src/(tag+'_batch.json')).read_bytes())]
    prompts=json.loads((src/(tag+'_questions.json')).read_bytes())
    edges=sorted({e for group in batches for e in group})
    lex=Dictionary([*manual(),*edges])
    reference=json.loads((HOME.parent/'fact_scope'/('DEV_SEAL.json' if tag=='dev' else 'FIRST_SEAL.json')).read_bytes())
    assert sha(pack(prompts))==reference['prompts'] and lex.digest==reference['models']['base']['lex']
    assert sha(pack(edges))==reference['edits']
    with tempfile.TemporaryDirectory() as t:
        tmp=Path(t)
        op=Native(deps,tmp)
        seg=Segment(deps,tmp)
        assert seg.identity==json.loads((HOME/'NATIVE.json').read_bytes())['identity']
        k=temporal()
        views={'bound':batches,'mixed':mix(batches),'atoms':[(t,) for t in edges]}
        models={v:Blind(lex,Weights(lex,groups,op,seg),k) for v,groups in views.items()}
        answers=[]
        for i,q in enumerate(prompts):
            answers.append({name:r.respond(q) for name,r in models.items()})
            if (i+1)%1000==0:print(tag,i+1,seg.count,flush=True)
        b=pack(answers)+b'\n'
        report=dict(predictions=sha(b),requests=sha(pack(batches)),questions=sha(pack(prompts)),
                count=len(prompts),mask_calls=seg.count,words=seg.words,op=op.calls,
                views={name:r.cell.info() for name,r in models.items()})
        out.mkdir(exist_ok=True)
        put(out/(tag+'_answers.json'),b)
        put(out/(tag+'_seal.json'),pack(report)+b'\n')
        print(json.dumps(report,sort_keys=True),flush=True)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('checks required')
    a,b,c=[Path(x).resolve() for x in sys.argv[2:]]
    if sys.argv[1]=='prepare':prepare(a,b,c)
    else:
        assert sys.argv[1] in ('new','dev')
        run(a,b,c,sys.argv[1])
