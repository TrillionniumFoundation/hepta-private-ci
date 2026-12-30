"""Predict from a shared numeric codebook. Grading is separated from capture."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
import sys,time,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mq_partition as pt
import mq_values as val
import mq_orbit_single as o
import mq_runner as r
from mq_runner import mem,file,check,hia,facts
from functools import lru_cache
def sources():
    return {p.name:file(p) for p in sorted(Path(__file__).parent.glob('*.py')) if p.name in
        ('mq_partition.py','mq_values.py','mq_orbit_single.py','mq_cf_transfer.py',
         'mq_remainder_filter.py','mq_temporal.py','mq_expand.py')}|r.sources()

class Frozen:
    def __init__(self,parent):self.parent=parent
    @lru_cache(maxsize=70000)
    def get(self,k):
        return self.parent.get(k)
def render(who,names,words):
    return [who,words.get(who) or mem.single(names.get(who,()))]
def overlays(bank,i):
    scope=bank.view(i)
    d={k:scope.get(k) for k in scope.pairs}
    scope.close()
    return d
def predict(question,actions,names,words,foreign,foreign_labels,parser,p,full,solo):
    task=parser.parse(question)
    out={}
    for label,mode in [('base','parent'),('last','terminal'),('full','full')]:
        obj,why=r.walk(task,p,full,mode)
        check((obj,why)==r.walk(task,p,solo,mode),'native baseline mismatch')
        out[label]=render(obj,names,words if mode!='parent' else {})
    out['single_edit']=render(next(iter(actions.values())) if len(actions)==1 else None,names,words)
    for arm,ans in o.predict(question,actions,p,parser).items():
        out[arm]=render(ans,names,words)
    # all_cover removes lexical scores but still keeps the matched subject.
    # This arm discards the question completely. No ground-truth subject or hop count.
    ends=set(actions.values())-{x for x,pred in actions}
    out['no_question']=render(mem.single(ends),names,words)
    moved=o.filtered(question,foreign,p,parser)
    out['rotated']=render(moved,names,foreign_labels)
    remove=max(actions)
    thin={k:v for k,v in actions.items() if k!=remove}
    reduced={k:v for k,v in words.items() if k in thin.values()}
    out['omit_one']=render(o.filtered(question,thin,p,parser),names,reduced)
    return out

def capture(inputs,out):
    t0=time.monotonic()
    check(r.sources()==pt.t.LOCK and file(o.__file__)=='3f57203e4dbe4cb78e8be6fbfa5c8068f63839e5f6c26d909d611b7fb7bc2783','parser or rule')
    out.mkdir(mode=0o700)
    complete,selected,_=pt.split(*inputs)
    entries=pt.tasks(selected)
    table,names,_=facts.graph(complete)
    del complete,selected
    engine=hia.CarryNative()
    base=mem.Parent(table,engine)
    p=Frozen(base)
    check(len(table)==9136 and all(p.get(k)==mem.single(v) for k,v in table.items()),'prior')
    parser=r.english.Parser(names,table,p)
    bank=val.Circuit(base,[d for q,d,l in entries])
    initial=bank.receipt()
    stats=Counter()
    distinct=set()
    for i,(_,actions,_) in enumerate(entries):
        check(overlays(bank,i)==actions,'all writes')
        distinct.update(actions.items())
    # Compare every branch in reverse order before the forward replay.
    for i in reversed(range(len(entries))):
        check(overlays(bank,i)==entries[i][1],'reverse')
    stats['unique_operations']=len(distinct)
    stats['unique_pair_numeric_bytes']=320*((len(distinct)+19)//20)
    stats['body_calls']=engine.calls
    stats['started']=len(entries)
    middle=time.monotonic()
    with (out/'predictions.jsonl').open('x') as f:
        for i,(questions,actions,words) in enumerate(entries):
            scope=bank.view(i)
            d={k:scope.get(k) for k in scope.pairs}
            check(d==actions,'recovered')
            solo=mem.Cell(base)
            for k,v in actions.items():solo.assign(k,v)
            stats['neighbors']+=solo.verify()
            stats['solo_page_bytes']+=len(solo.pages)*160
            stats['direct']+=len(d)
            j=(i+1)%len(entries)
            foreign=overlays(bank,j)
            predictions=[predict(q,d,names,words,foreign,entries[j][2],parser,p,scope,solo) for q in questions]
            f.write(json.dumps(predictions,sort_keys=True)+'\n')
            k=min(d)
            before=d[k]
            other='Q1' if before!='Q1' else 'Q2'
            bud=scope.bud({k:other})
            check(bud.get(k)==other and scope.get(k)==before,'private write')
            for neighbor in d:
                if neighbor!=k:check(bud.get(neighbor)==d[neighbor],'unchanged')
            stats['buds']+=1
            bud.close()
            scope.close()
            solo.close()
            try:scope.get(k)
            except ValueError:stats['closed']+=1
            else:raise ValueError('scope still active')
            check(overlays(bank,i)==d,'second read')
    check(bank.receipt()==initial and base.start==base.fingerprint(),'rollback')
    stats['cache']=p.get.cache_info()._asdict()
    report=dict(inputs=[file(p) for p in inputs],source=sources(),parent=base.start,bank=initial,stats=stats,
        calls=engine.calls,bank_calls=bank.values.hits,half_bits=bank.values.odd,
        predictions=file(out/'predictions.jsonl'),compile_seconds=middle-t0,
        inference_and_checks_seconds=time.monotonic()-middle,native=hia.ELF,gpu=False)
    with (out/'seal.json').open('x') as f:json.dump(report,f,sort_keys=True)
    return dict(pin=file(out/'seal.json'),capture=report)
def evaluate(inputs,out,pin):
    check(pin==file(out/'seal.json'),'pin')
    seal=json.loads((out/'seal.json').read_bytes())
    pred=out/'predictions.jsonl'
    check(seal['predictions']==file(pred) and seal['inputs']==[file(p) for p in inputs] and
          seal['source']==sources(),'replay identity')
    full,items,old=pt.split(*inputs)
    graph,names,_=facts.graph(full)
    eng=hia.CarryNative()
    p=mem.Parent(graph,eng)
    bank=val.Circuit(p, [r.requests(c)[0] for c in items])
    check(bank.receipt()==seal['bank'] and p.start==seal['parent'],'rebuild')
    summaries={}
    groups={}
    hops={}
    controls=Counter()
    with pred.open() as f:
        for i,(c,line) in enumerate(zip(items,f,strict=True)):
            predictions=json.loads(line)
            true=c['orig']['new_triples'][-1][-1]
            aliases={r.norm(a) for a in [c['new_answer'],*c['new_answer_alias']]}
            scope=bank.view(i)
            u,why=r.walk(r.baseline(c),p,scope,'full')
            controls['answered']+=u is not None
            controls['matches']+=u==true
            scope.close()
            editset=pt.req(c)
            labels=['total']
            if not old.intersection(editset):labels.append('new_atoms')
            check(len(predictions)==3,'questions')
            gold={arm:[q[arm][0]==true for q in predictions] for arm in predictions[0]}
            origin=gold['full'];new=gold['rank_cover']
            h=hops.setdefault(len(c['orig']['triples']),Counter())
            h['worlds']+=1;h['full']+=sum(origin);h['rank_cover']+=sum(new)
            for tag in labels:
                summary=summaries.setdefault(tag,{})
                groups.setdefault(tag,Counter())[editset]+=sum(new)-sum(origin)
                for arm,hits in gold.items():
                    m=summary.setdefault(arm,Counter())
                    m['worlds']+=1
                    m['ID']+=sum(hits)
                    m['all']+=all(hits)
                    m['string']+=sum(r.matches(q[arm][1],aliases) for q in predictions)
                    m['answers']+=sum(q[arm][0] is not None for q in predictions)
                    m['gained']+=sum(a and not b for a,b in zip(hits,origin,strict=True))
                    m['lost']+=sum(b and not a for a,b in zip(hits,origin,strict=True))
    qualified={}
    for tag in ('total','new_atoms'):
        q=summaries[tag]
        a,b=q['rank_cover'],q['full']
        vals=groups[tag].values()
        pos=sum(v>0 for v in vals);neg=sum(v<0 for v in vals)
        keep=a['ID']>b['ID'] and a['all']>b['all'] and a['lost']==0 and pos>neg
        beyond=all(a['ID']>q[k]['ID'] for k in ('single_edit','no_question','all_cover'))
        qualified[tag]=dict(positive=pos,negative=neg,tie=len(vals)-pos-neg,
            retains_and_improves=keep,beats_shortcuts=beyond)
    return dict(pin=pin,scores=summaries,by_hops=hops,groups=qualified,control=controls,
                passes=all(x['retains_and_improves'] and x['beats_shortcuts'] for x in qualified.values()))
if __name__=='__main__':
    mode=sys.argv[1]
    a=list(map(Path,sys.argv[2:5]));folder=Path(sys.argv[5])
    if mode=='capture':d=capture(a,folder)
    elif mode=='grade':d=evaluate(a,folder,sys.argv[6])
    else:raise ValueError('stage')
    print(json.dumps(d,sort_keys=True,indent=1))
