"""Replay-only, query-local extension guards. No case metadata at decision time."""
from pathlib import Path
import sys,json,time
from collections import Counter,defaultdict
from functools import lru_cache
sys.path.insert(0,str(Path(__file__).resolve().parent))
import r_owner as o
from mq_runner import file,check,norm
SAVED='0ef6ab4fa20690de7f9924c24e4558cc42884648ede66dac99ffab54cd05400c'
NAMES=('end','reach','top','nonempty')
def checked(p,h):
    check(file(p)==h,'receipt')
    return json.loads(p.read_bytes())
class Unchanged:
    def __init__(self,old,names,bank):
        active={(x,r) for x,r,v in bank}
        self.graph=defaultdict(set)
        self.ends=set()
        self.lex=defaultdict(set)
        for x,r,y in old:
            if (x,r) not in active:
                self.graph[x].add(y)
                self.ends.add('Q'+str(y))
        subjects={x for x,r,y in old}
        for k,v in names.items():
            if int(k) in subjects and norm(v):self.lex[norm(v)].add(int(k))
        self.limit=max(len(x.split()) for x in self.lex)
    def mention(self,question):
        tokens=norm(question).split()
        hits={}
        for i in range(len(tokens)):
            for j in range(i+1,min(len(tokens),i+self.limit)+1):
                s=' '.join(tokens[i:j])
                for entity in self.lex.get(s,()):
                    hits[entity]=max(hits.get(entity,0),len(s))
        largest=max(hits.values(),default=0)
        return frozenset(hits),frozenset(k for k,v in hits.items() if v==largest)
    @lru_cache(maxsize=20000)
    def reach(self,x):
        frontier={x}
        end=set()
        for i in range(1,5):
            frontier={v for k in frontier for v in self.graph.get(k,())}
            if i>1:end.update('Q'+str(y) for y in frontier)
        return frozenset(end)
    def vote(self,question,before,after):
        if before==after or before is None:return [before]*4
        any_start,big=self.mention(question)
        fallback=before in self.ends
        def keep(heads):
            return any(before in self.reach(x) for x in heads) if heads else fallback
        all_names=keep(any_start)
        return [before if z else after for z in (fallback,all_names,keep(big),all_names or after is None)]
def capture(bundle,prior,out):
    t=time.monotonic()
    out.mkdir(mode=0o700)
    cap=checked(prior/'seal.json',SAVED)
    receipt=checked(bundle/'owner.json',cap['version'])['blobs']
    old,names=checked(bundle/'base.json',receipt['base'])
    questions=checked(bundle/'queries.json',receipt['queries'])
    m={}
    for k in o.src.K:
        record=prior/(str(k)+'.jsonl')
        check(file(record)==cap['universe'][str(k)]['predictions'],'prior answers')
        d,_=checked(bundle/(str(k)+'.json'),receipt[str(k)])
        u=Unchanged(old,names,d)
        path=out/(str(k)+'.jsonl')
        with record.open() as f,path.open('x') as w:
            for q,r in zip(questions,map(json.loads,f),strict=True):
                before=r['parent'][0];after=r['primary'][0]
                choices=u.vote(q,before,after)
                check(len(choices)==4 and all(t in (before,after) for t in choices),'selection')
                w.write(json.dumps(choices,separators=(',',':'))+'\n')
        m[k]=dict(prediction=file(path),endpoints=len(u.ends),cache=u.reach.cache_info()._asdict())
        u.reach.cache_clear()
    report=dict(program=file(__file__),prior=SAVED,by_k=m,seconds=time.monotonic()-t)
    return dict(pin=o.dump(out/'seal.json',report),capture=report)
def grade(data,bundle,prior,out,pin):
    c=checked(out/'seal.json',pin)
    check(c['program']==file(__file__) and c['prior']==SAVED,'version')
    seal=checked(prior/'seal.json',SAVED)
    receipt=checked(bundle/'owner.json',seal['version'])['blobs']
    old,names=checked(bundle/'base.json',receipt['base'])
    rows=o.src.project(data,('questions','orig_triples','new_triples','split'))
    order=o.order()
    reports={}
    for k in o.src.K:
        p=prior/(str(k)+'.jsonl')
        q=out/(str(k)+'.jsonl')
        check(file(p)==seal['universe'][str(k)]['predictions'] and
              file(q)==c['by_k'][str(k)]['prediction'],'predictions')
        arr=[None]*len(order)
        with p.open() as f,q.open() as g:
            for i,oldrow,y in zip(order,map(json.loads,f),map(json.loads,g),strict=True):
                arr[i]=dict(zip(NAMES,y,strict=True))|{a:z[0] for a,z in oldrow.items()}
        d,_=checked(bundle/(str(k)+'.json'),receipt[str(k)])
        u=Unchanged(old,names,d)
        groups={k:{} for k in ('changed','test_only','unchanged')}
        proof=Counter()
        for j,row in enumerate(rows):
            tag=o.src.role(row,k)
            if tag not in ('test_only','unchanged','overlap'):continue
            nameset=['unchanged'] if tag=='unchanged' else (['changed','test_only'] if tag=='test_only' else ['changed'])
            y=(row['orig_triples'] if tag=='unchanged' else row['new_triples'])[-1][2]
            results=arr[3*j:3*j+3]
            if tag=='unchanged':
                for query,preds in zip(row['questions'],results,strict=True):
                    allh,big=u.mention(query)
                    proof['missing_end']+=y not in u.ends
                    proof['unmatched']+=not allh
                    proof['missing_source']+=int(row['orig_triples'][0][0][1:]) not in allh
                    for arm,h in [('reach',allh),('top',big)]:
                        ok=any(y in u.reach(x) for x in h) if h else y in u.ends
                        proof[arm+'_unsupported']+=not ok
                        proof[arm+'_unsupported_correct']+=not ok and preds['parent']==y
                        if ok and preds['parent']==y:check(preds[arm]==y,'guarantee')
            for label in nameset:
                for arm in results[0]:
                    m=groups[label].setdefault(arm,Counter())
                    hit=[a[arm]==y for a in results]
                    m['n']+=3;m['id']+=sum(hit);m['all']+=all(hit)
                    m['errors']+=sum(a[arm]!=y and a[arm] is not None for a in results)
                    m['lost']+=sum(a['parent']==y and a[arm]!=y for a in results)
                    m['returned']+=sum(a[arm]!=a['primary'] for a in results)
        decisions={}
        for arm in NAMES:
            w=groups['unchanged']
            conditions=dict(hold=w[arm]['errors']<=w['parent']['errors'] and not w[arm]['lost'])
            for tag in ('changed','test_only'):
                a=groups[tag]
                conditions[tag]=all(a[arm][s]>a[other][s] for s in ('id','all')
                                    for other in ('parent','no_lex','terminal'))
            decisions[arm]=conditions
        reports[k]=dict(counts=groups,proof=proof,decisions=decisions)
        u.reach.cache_clear()
    return dict(pin=pin,scores=reports,passes={arm:all(all(r['decisions'][arm].values())
                for r in reports.values()) for arm in NAMES})
if __name__=='__main__':
    if sys.argv[1]=='capture':v=capture(*map(Path,sys.argv[2:]))
    elif sys.argv[1]=='grade':v=grade(*map(Path,sys.argv[2:6]),sys.argv[6])
    else:raise ValueError('stage')
    print(json.dumps(v,sort_keys=True,separators=(',',':')))
