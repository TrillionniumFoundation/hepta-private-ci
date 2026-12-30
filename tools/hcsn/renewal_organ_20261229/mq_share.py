"""Group temporal requests at their true sharing unit and challenge retention."""
from pathlib import Path
import sys,json,math,time
from collections import Counter,defaultdict
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mq_temporal as t
from mq_temporal import mem,facts,r,hia,file,check
PIN='5aae74a17e76b9ecf483333bce5aef0bfd3a77c797b1d0986da49b6cff5493e0'
def paired(c):
    ids={r.norm(v) for v in [c['new_answer'],*c['new_answer_alias']]}
    return lambda vote:r.matches(vote[1],ids)
def summarize(d):
    v=list(d.values())
    n=sum(x!=0 for x in v);a=sum(x>0 for x in v);k=min(a,n-a)
    sign=min(1,2*sum(math.comb(n,i) for i in range(k+1))/2**n)
    return dict(positive=a,negative=n-a,tied=len(v)-n,net=sum(v),
                histogram=dict(Counter(v)),sign_tail_if_exchangeable=sign)
def measure(src,cap):
    tic=time.monotonic()
    check(file(cap/'seal.json')==PIN,'pregraded')
    seal=json.loads((cap/'seal.json').read_bytes())
    out=cap/'outputs.jsonl'
    check(seal['file']==file(src) and seal['predictions']==file(out)
          and seal['freeze']==r.sources()==t.LOCK,'receipt')
    items=t.load(src)
    table,names,rels=facts.graph(items)
    engine=hia.CarryNative()
    p=mem.Parent(table,engine)
    check(p.start==seal['parent'][0],'source')
    values=defaultdict(set)
    labels=defaultdict(set)
    count=Counter()
    position=Counter()
    cases=[]
    for c in items:
        d,l,conflict=r.requests(c)
        check(not conflict and len(d)==1,'single')
        key,v=next(iter(d.items()))
        values[key].add(v)
        labels[v].add(l[v])
        count[key]+=1
        cases.append(key)
        idx=[j+1 for j,(s,u,x) in enumerate(c['orig']['triples']) if (s,u)==key]
        position[str(len(c['orig']['triples']))+':'+str(idx)]+=1
    edits={k:mem.single(v) for k,v in values.items() if len(v)==1}
    unique={k:mem.single(v) for k,v in labels.items() if len(v)==1}
    m=dict(cases=len(items),edits=len(values),agreed=len(edits),name_conflicts=len(labels)-len(unique),
           max_reuse=max(count.values()),distribution=dict(Counter(count.values())),position=position,
           entities=len(labels),conflicting_cases=sum(v for k,v in count.items() if k not in edits))
    child=mem.Cell(p)
    for k,v in edits.items():child.assign(k,v)
    r.verify_order(p,edits,child)
    m.update(neighbors=child.verify(),pages=len(child.pages),changed=sum(sum(x!=y for x,y in zip(a,p.lookup(k))) for k,a in child.pages.items()),
             direct_unchanged=sum(p.get(k)==v for k,v in edits.items()),child=child.fingerprint())
    # No change is allowed on any known fact outside the edited coordinates.
    fixed=0
    for k in table:
        if k not in edits:
            check(child.get(k)==p.get(k),'unselected key');fixed+=1
    m['prior_untouched']=fixed
    grouped=defaultdict(Counter)
    by_relation=defaultdict(Counter)
    totals=Counter()
    def inspect(task):
        if task is None:return (),None
        u,path=task
        keys=[]
        for a in path:
            key=(u,a);keys.append(key);u=p.get(key)
            if not u:break
        return tuple(keys),u
    with out.open() as f:
        for key,c,line in zip(cases,items,f,strict=True):
            first,aux=json.loads(line)
            test=paired(c)
            hits=[[],[],[],[]]
            for row,other in zip(first['english'],aux['english'],strict=True):
                task=row['parse']
                path,old=inspect(task)
                before,last,full=row['votes']
                check(old==before[0],'reference')
                new=r.votes(task,p,child,names,unique)[-1]
                if not set(path).intersection(edits):
                    check(new[0]==old,'unaffected path')
                    totals['unaffected']+=1
                    totals['unaffected_word_change']+=new[1]!=before[1]
                if key not in path:
                    totals['no_own_edit_on_old_path']+=1
                    totals['foreign_change']+=new[0]!=full[0]
                totals['changed_id_vs_single']+=new[0]!=full[0]
                totals['changed_text_vs_single']+=new[1]!=full[1]
                totals['changed_label_same_id']+=new[0]==full[0] and new[1]!=full[1]
                totals['unchanged_text_changed_id']+=new[0]!=full[0] and new[1]==full[1]
                for a,z in zip(hits,(last,full,other['votes'][2],new),strict=True):a.append(test(z))
                totals['loss_to_shared']+=test(full) and not test(new)
                totals['gain_to_shared']+=test(new) and not test(full)
                totals['loss_to_full']+=test(last) and not test(full)
                totals['gain_to_full']+=test(full) and not test(last)
            for a,b,kind in [(0,1,'full_minus_last'),(1,2,'wide_minus_full'),(1,3,'shared_minus_full')]:
                for x,y,unit in [(sum(hits[b]),sum(hits[a]),'questions'),(all(hits[b]),all(hits[a]),'worlds')]:
                    name=kind+'_'+unit
                    grouped[name][key]+=x-y
                    by_relation[name][key[1]]+=x-y
            totals['shared_questions']+=sum(hits[3])
            totals['shared_any']+=any(hits[3])
            totals['shared_all']+=all(hits[3])
            ctrl=r.baseline(c)
            obj,word,why=r.votes(ctrl,p,child,names,unique)[-1]
            totals['shared_structured']+=test((obj,word,why))
            totals['structured_changes']+=obj!=first['structured'][2][0]
    child.close()
    check(p.fingerprint()==p.start,'base retained')
    return dict(input_pin=PIN,groups=m,counts=totals,key_comparisons={k:summarize(d) for k,d in grouped.items()},
        relation_comparisons={k:summarize(d) for k,d in by_relation.items()},
        parent=p.start,program=file(__file__),hia=engine.calls,seconds=time.monotonic()-tic)
if __name__=='__main__':
    if len(sys.argv)==4:PIN=sys.argv[3]
    check(file(Path(sys.argv[2])/'outputs.jsonl')=='95bc7618e042dbfd66f54a1e2ed56b5e0685af32a227ee93f8fb99530273420d','published predictions')
    print(json.dumps(measure(*map(Path,sys.argv[1:3])),sort_keys=True,indent=1))
