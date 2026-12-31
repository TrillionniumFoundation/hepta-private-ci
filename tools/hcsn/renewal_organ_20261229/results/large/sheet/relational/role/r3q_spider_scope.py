"""After the first transfer result, add a typed column vs table SUM decision."""
from r3q_spider_io import Source,SPLITS,PRIMARY
from r3q_spider_main import protocol
from r3q_spider_judge import parse,Unsupported,run,same
from r3q_schema import MEASURES,ORDINAL
from sheet_split import sha,canonical,check,write
from r2q_vote import VoteVM
from rq_slots import words,stem,NOISE
from collections import defaultdict,Counter
import gzip,hashlib,json,numpy as np
from pathlib import Path
WEIGHTS={'sum':48,'total':24,'altogether':19,'how_much':12,'additive':6,'ordinal':-13,'number_of':-31,
         'field':21,'partial':12,'projected':8,'direct':11,'count':-28,'average':-51,'declared':-17,
         'table':-12,'list':-21,'filter':-25}
def votes(w,h,tags,projected):
    q=set(map(stem,w));s=' '+' '.join(w)+' '
    h=set(map(stem,h))-NOISE
    precise=h and h<=q
    total='total'in w;many=' how many 'in s
    literal=bool(q&{'sum','summed','summation','plus','combined','add'})
    together=any(k in s for k in (' together ',' altogether ',' in all ',' in total '))
    add=bool((h-ORDINAL)&MEASURES)
    active=[]
    def emit(key,b):
        if b:active.append(key)
    emit('sum',literal);emit('total',total);emit('altogether',together)
    emit('how_much',' how much 'in s)
    emit('additive',add);emit('ordinal',h&ORDINAL)
    emit('number_of',' number of 'in s);emit('field',precise)
    emit('partial',not precise and h&q)
    emit('projected',projected)
    emit('direct',any(w[i]in ('total','sum','combined')and stem(w[i+1])in h for i in range(len(w)-1)))
    emit('count',many or 'count'in w or 'distinct'in w)
    emit('average',set(w)&{'average','avg','mean','maximum','minimum','most','least'})
    emit('declared','total'in h)
    emit('table',tags<=q and not (h-tags)&q)
    emit('list',set(w)&{'list','show','display','give'})
    emit('filter',bool(h&q)and all(i and w[i-1]in ('where','with','when','whose')for i,x in enumerate(w)if stem(x)in h))
    return tuple(active)
class Scope:
    def __init__(self,vm):
        self.vm=vm
        self.f=np.zeros((len(WEIGHTS),6),dtype='<f4')
        self.f[:,4]=list(WEIGHTS.values())
        self.packed=(self.f+64).astype(int).ravel().tolist()
    def margin(self,z):
        x=0
        for key in z:
            i=list(WEIGHTS).index(key)
            idx=self.vm('address',i,4)
            check(idx==6*i+4,'address')
            x=self.vm('vote',x,self.packed[idx])
        check(x-64*len(z)==sum(WEIGHTS[k]for k in z),'margin')
        return x-64*len(z)
    def revise(self,source,k,text,pred):
        if not pred:return [pred]*3
        t,j,a,where=pred
        w=words(text)
        markers={'sum','summed','summation','plus','add','combined','total','together','altogether','much'}
        if not set(w)&markers:return [pred]*3
        labels=source.schema[k]
        tags=set(map(stem,words(labels['table_names'][t])))-NOISE
        scores=[]
        for col in source.columns(k,t):
            if labels['column_types'][col]!='number'or col in [c for c,op,val in where]:continue
            h=words(labels['column_names'][col][1])
            z=votes(w,h,tags,col==j)
            if not set(z)&{'field','partial','projected'}:continue
            if not set(z)&{'sum','total','altogether','how_much'}:continue
            scores.append((self.margin(z),col))
        if not scores:return [pred]*3
        scores.sort(reverse=True)
        x,c=scores[0]
        unique=len(scores)==1 or scores[1][0]<x
        candidate=[t,c,4,where]
        return [candidate if unique and x>=r else pred for r in (34,46,58)]
def inspect(a,seal):
    source=Source(a.corpus);folder=a.dest/'spider'
    raw=(folder/'r3q_spider_seal.json').read_bytes();meta=json.loads(raw)
    check(sha(raw)==seal and protocol(a,source)==meta['protocol'],'protocol')
    vm=VoteVM(a.deps);head=Scope(vm)
    path=folder/'private_spider.gz'
    h=hashlib.sha256()
    with gzip.open(path,'rb')as f:
        for line in f:h.update(line)
    check(h.hexdigest()==meta['predictions'],'bundle')
    predictions={};forecasts=hashlib.sha256()
    with gzip.open(path,'rb')as f:
        for split in SPLITS:
            rows=[]
            for k,text in source.project(split):
                p=json.loads(next(f))['typed']
                targets=[p]+head.revise(source,k,text,p)
                rows.append(targets)
                forecasts.update(canonical(targets))
            predictions[split]=rows
        check(not f.read(1),'trailing')
    names=('typed','m34','m46','m58')
    result=defaultdict(lambda:defaultdict(Counter))
    for split in SPLITS:
        category=PRIMARY if split==PRIMARY else split.split('/')[1]
        for row,targets in zip(source.rows(split),predictions[split],strict=True):
            k=row['db_id']
            for name,z in zip(names,targets,strict=True):
                result[category][name].update(n=1,changed=z!=targets[0])
            try:gold=parse(row['sql'],source.schema[k])
            except Unsupported:continue
            truth=run(source,k,gold)
            hit=lambda p:bool(same(gold,p)and truth is not None and run(source,k,p)==truth)
            old=hit(targets[0])
            for name,z in zip(names,targets,strict=True):
                ok=hit(z)
                result[category][name].update(supported=1,joint=ok,sum_truth=gold[2]==4,
                    sum_joint=ok and gold[2]==4,harm=old and not ok,gain=ok and not old,
                    changed_supported=z!=targets[0])
    source.close()
    rec=dict(source=seal,script=sha(Path(__file__).read_bytes()),matrix=sha(head.f.tobytes()),
             vm=vm.details(),forecasts=forecasts.hexdigest(),counts=result)
    print(write(folder/'r3q_spider_scope.json',rec),dict(result))
