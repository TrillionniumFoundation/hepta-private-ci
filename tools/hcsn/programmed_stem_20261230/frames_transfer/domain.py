"""Pinned source and plan execution. Only aggregates and semantic images leave this module."""
import sys,json,base64,zlib,hashlib,itertools
from pathlib import Path
from collections import Counter
from decimal import Decimal
import numpy as np
D=Path(__file__).resolve().parent
OLD=D.parent/'story_frames'
def need(b):
    if not b:raise ValueError('contract violation')
def sha(v):return hashlib.sha256(v).hexdigest()
def pins():
    pinfile=OLD/'LOCK.sha256'
    need(sha(pinfile.read_bytes())=='614349daad41c1db4590f05f83be0547951dcbf846d7cc6896e633335b4f7430')
    for line in pinfile.read_text().splitlines():
        h,name=line.split('  ')
        need(sha((OLD/name).read_bytes())==h)
    need(sha((OLD/'SEALED.json').read_bytes())=='5388676019539bffd55e591529ea09d1d5cc47f870cc867ec7f60f597d87ead0')
pins()
sys.path.insert(0,str(OLD))
import predict_frames as pf
import aggregate as ag
import develop as dev
import grade_new,transfer
from controller import OPS,labels,assign,run,h,pack
NAMES=('SV','AS','CO')
IDS=['first','revised','final']

def prior():
    images=json.loads((OLD/'IMAGES.json').read_bytes())
    result={}
    for label,fn in zip(IDS,(pf.semantic.rule,pf.refined.rule2,pf.f.finalrule)):
        raw=zlib.decompress(base64.b64decode(images[label]['data'],validate=True))
        need(h(raw)==images[label]['weight'])
        w=np.frombuffer(raw,dtype='<f4').reshape(5,11,128)
        ids,audit=run(w)
        need(np.array_equal(ids,labels(fn)) and assign(ids).tobytes()==raw)
        result[label]=(w,ids,audit)
    return result

def inputs(root):
    paths=[root/'sv/SVAMP.json',root/'revise/ASDiv.xml',root/'frames/aggregate.json']
    sv=[' '.join(x) for x in dev.capture(paths[0])]
    aa=[' '.join(x) for x in transfer.text(paths[1])]
    cc=ag.view(paths[2])
    lookup=json.loads((OLD/'NATIVE_DEV.json').read_bytes())
    cert={k:lookup[k]['report'] for k in ('SV','AS')}
    cert['CO']=json.loads((OLD/'SEALED.json').read_bytes())
    views=dict(zip(NAMES,(sv,aa,cc)))
    for k,t in views.items():need(len(t)==cert[k]['size'] and h(pack(t))==cert[k]['input'])
    return dict(zip(NAMES,paths)),cert,views

def reveal(source,path):
    if source=='SV':
        dev.capture(path)
        return [Decimal(str(x['Answer'])) for x in json.loads(path.read_bytes())]
    if source=='AS':
        return [grade_new.answer(t.findtext('Answer','')) for t in transfer.rows(path)]
    return [ag.numeric(x.get('lSolutions')) for x in json.loads(ag.get(path,ag.AGG,598951))]

def token(p):
    return tuple(sorted(set((int(r),int(j)) for r,j,_,_ in p.events)))

def materialize(cell,texts,ids,cert):
    # Whole, frozen application first. Its numerical result and action trace must match the old digest.
    parser=pf.old.Roles()
    plans=[pf.f.shared(s,parser) for s in texts]
    cache={}
    direct=[pf.execute(cell,cache,p,ids,'main') for p in plans]
    need(h(pack(direct))==cert['arms']['main']['stream'])
    terms=[]
    counts=Counter()
    distinct=set()
    for plan,record in zip(plans,direct,strict=True):
        slots=token(plan)
        counts[len(slots)]+=1
        distinct.update(slots)
        # Pairs with repeated use of an address share one action. Early stop remains active.
        combos={}
        for code in itertools.product(range(len(OPS)),repeat=len(slots)):
            which=dict(zip(slots,code))
            v=pf.execute(cell,cache,plan,which,'main')
            combos[code]=v[0]
        need(combos[tuple(int(ids[k]) for k in slots)]==record[0])
        terms.append((slots,combos))
    stats=dict(size=len(plans),input=h(pack(texts)),stream=h(pack(direct)),addresses=len(distinct),
               distinct_operands=len(cache),addresses_per_plan=dict(sorted(counts.items())),
               programs=sum(len(c) for _,c in terms),native_clock=parser.calls)
    return terms,plans,cache,stats

class Panel:
    def __init__(self,source,all_data,path):
        self.name=source
        self.terms,self.plans,self.cache,self.stats=all_data
        targets=reveal(source,path)
        self.n=len(targets)
        need(len(self.terms)==self.n)
        self.stats['unreadable']=sum(t is None for t in targets)
        state=ag.state if source=='CO' else grade_new.state
        self.index={}
        self.domains=[]
        self.cost=[]
        for z,((slots,c),t) in enumerate(zip(self.terms,targets,strict=True)):
            self.domains.append(slots)
            self.cost.append({k:{'Y':1,'X':-4,'-':0}[state(v,t)] for k,v in c.items()})
            for s in slots:self.index.setdefault(s,[]).append(z)
    def vector(self,ids):
        return np.array([values[tuple(int(ids[s]) for s in slots)]
                   for slots,values in zip(self.domains,self.cost)],dtype='i1')
    def after(self,ids,old,slot,new):
        # Unreached addresses may become reachable if an earlier stop is rewritten.
        v=old.copy()
        for i in self.index.get(slot,()):
            code=tuple(int(ids[s]) if s!=slot else new for s in self.domains[i])
            v[i]=self.cost[i][code]
        return v
    def verify(self,cell,ids):
        vals=[]
        for p,(slots,c) in zip(self.plans,self.terms):
            key=tuple(int(ids[s]) for s in slots)
            out=pf.execute(cell,self.cache,p,ids,'main')
            need(c[key]==out[0])
            vals.append(out)
        return h(pack(vals))

def panels(root,cell,images):
    paths,cert,views=inputs(root)
    # Generate all numerical responses before exposing the references to the evaluation stage.
    raw={s:materialize(cell,views[s],images['final'][1],cert[s]) for s in NAMES}
    need(cell.stats()['by_reason']['fault']==0)
    result={s:Panel(s,raw[s],paths[s]) for s in NAMES}
    # Separate duplicate sensitivity, never used to rank candidate operations.
    for s in NAMES:
        flags=ag.split([x for t in NAMES if t!=s for x in views[t]],views[s])
        result[s].far=np.array([k=='far' for k in flags])
        result[s].stats['cross_source_overlap']=dict(Counter(flags))
    return result
def build_stats(panels):
    return {k:p.stats for k,p in panels.items()}

def score(v):
    n=len(v)
    a=int((v==1).sum())
    b=int((v==-4).sum())
    return dict(n=n,right=a,wrong=b,silent=n-a-b,utility=a-4*b)

def flows(a,b):
    marks={-4:'X',0:'-',1:'Y'}
    return dict(sorted(Counter(marks[i]+marks[j] for i,j in zip(a,b,strict=True)).items()))
