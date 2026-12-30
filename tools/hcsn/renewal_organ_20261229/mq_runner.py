"""Isolated counterfactual worlds, with predictions sealed separately from grading."""
import sys,json,time
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mq_facts as facts
import mq_memory as mem
import mq_english as english
from mq_facts import digest,check
from mq_english import norm
import hia_q38 as hia
def file(p):return digest(Path(p).read_bytes())
def sources():
    return {Path(p).name:file(p) for p in (__file__,facts.__file__,mem.__file__,english.__file__,hia.__file__)}
def requests(c):
    d={}
    labels={}
    for (s,r,v),entry in zip(c['orig']['edit_triples'],c['requested_rewrite'],strict=True):
        check(r==entry['relation_id'] and v==entry['target_new']['id'],'requested key')
        if (s,r) in d and d[s,r]!=v:return {},{},True
        d[s,r]=v
        labels[v]=entry['target_new']['str']
    return d,labels,False
def baseline(c):
    triples=c['orig']['triples']
    return triples[0][0],tuple(r for s,r,v in triples)
def walk(task,parent,cell,mode):
    if task is None:return None,'parse'
    u,path=task
    for j,r in enumerate(path):
        reader=cell if mode=='full' or (mode=='terminal' and j==len(path)-1) else parent
        u=reader.get((u,r))
        if u is None:return None,'gap'+str(j+1)
    return u,'complete'
MODES=('parent','terminal','full')
def votes(task,parent,edited,names,labels):
    out=[]
    for mode in MODES:
        node,why=walk(task,parent,edited,mode)
        word=None
        if node:
            rows=names.get(node,())
            if len(rows)==1:word=next(iter(rows))
            if mode!='parent' and node in labels:word=labels[node]
            if not word:why='unnamed'
        out.append((node,word,why))
    return out
def verify_order(base,rows,fwd):
    b=mem.Cell(base)
    for k,v in reversed(list(rows.items())):b.assign(k,v)
    check(b.fingerprint()==fwd.fingerprint() and b.pages==fwd.pages,'opposite order')
    b.close()
    out={}
    for key,v in rows.items():
        block,j=mem.address(key)
        t=out.setdefault(block,list(base.lookup(block)))
        hi,lo=divmod(int(v[1:]),1<<24)
        t[2*j]=hi<<14;t[2*j+1]=lo<<14
    check({k:tuple(row) for k,row in out.items()}==fwd.pages,'batch')
def run_world(c,parser,parent,names,stats):
    edits,labels,conflict=requests(c)
    child=mem.Cell(parent)
    sibling=mem.Cell(parent)
    untouched={k:parent.get(k) for k in edits}
    for key,v in edits.items():child.assign(key,v)
    stats['neighbors']+=child.verify()
    verify_order(parent,edits,child)
    stats['conflict']+=conflict
    stats['requested']+=len(c['requested_rewrite'])
    stats['direct']+=len(edits)
    stats['new_key']+=sum(v is None for v in untouched.values())
    stats['pages']+=len(child.pages)
    stats['changed']+=sum(sum(a!=b for a,b in zip(row,parent.lookup(k))) for k,row in child.pages.items())
    primary=[]
    for question in c['questions']:
        task=parser.parse(question)
        primary.append(dict(parse=task,votes=votes(task,parent,child,names,labels)))
    control=baseline(c)
    exact=votes(control,parent,child,names,labels)
    check(walk(control,parent,sibling,'full')[0]==exact[0][0],'isolation')
    check(all(sibling.get(k)==v for k,v in untouched.items()),'neighbor sibling')
    state=child.fingerprint()
    child.close();sibling.close()
    try:child.get((control[0],control[1][0]))
    except ValueError:stats['revoked']+=1
    else:raise ValueError('revoked read')
    check(all(parent.get(k)==v for k,v in untouched.items()),'rollback')
    return dict(english=primary,structured=exact,child=state,conflict=conflict)
def capture(source,split,folder):
    t=time.monotonic()
    check(split in ('dev','unseen'),'split')
    folder.mkdir(mode=0o700)
    all_items=facts.load(source)
    table,names,rels=facts.graph(all_items)
    engine=hia.CarryNative()
    parent=mem.Parent(table,engine)
    parser=english.Parser(names,table,parent)
    check(set(parser.lex)==set(rels),'relation vocabulary')
    check(all(parent.get(k)==mem.single(v) for k,v in table.items()),'base')
    stats=Counter()
    selected=all_items[:600] if split=='dev' else all_items[600:]
    with (folder/'predictions.jsonl').open('x') as f:
        for c in selected:
            result=run_world(c,parser,parent,names,stats)
            f.write(json.dumps(result,sort_keys=True)+'\n')
    check(parent.start==parent.fingerprint(),'immutable')
    m=dict(split=split,scripts=sources(),source=file(source),parent=parent.start,base=len(table),blocks=len(parent.pages),
        predictions=file(folder/'predictions.jsonl'),cases=len(selected),stats=dict(stats),gpu=False,
        hia=hia.ELF,native_calls=engine.calls,revoked=stats['revoked']==len(selected),
        opposite_order=True,batch_equal=True,rollback=True,seconds=time.monotonic()-t)
    with (folder/'seal.json').open('x') as f:json.dump(m,f,sort_keys=True)
    return dict(pin=file(folder/'seal.json'),capture=m)
def matches(s,targets):
    return bool(s and norm(s)) and norm(s) in targets
def grade(cases,seq):
    totals=Counter()
    reasons=Counter()
    methods={k:Counter() for k in MODES}
    hops={}
    for c,item in zip(cases,seq,strict=True):
        start,path=baseline(c)
        totals['cases']+=1
        totals['questions']+=3
        ids={norm(v) for v in [c['new_answer'],*c['new_answer_alias']]}
        old={norm(v) for v in [c['answer'],*c['answer_alias']]}
        h=hops.setdefault(len(path),Counter())
        h['worlds']+=1
        for j,k in enumerate(MODES):
            node,word,reason=item['structured'][j]
            methods[k]['structured']+=matches(word,ids)
            if k=='parent':totals['original_control']+=matches(word,old)
            if k=='full':
                reasons['structured_'+reason]+=1
                h['structured']+=matches(word,ids)
                h['id_control']+=node==c['orig']['new_triples'][-1][-1]
            hits=[]
            for row in item['english']:
                task=row['parse']
                who,w,why=row['votes'][j]
                hits.append(matches(w,ids))
                if k=='full':
                    reasons['english_'+why]+=1
                    h['english']+=hits[-1]
                    totals['head']+=bool(task and task[0]==start)
                    totals['exact_parse']+=bool(task and task[0]==start and tuple(task[1])==path)
                    before=matches(row['votes'][0][1],ids)
                    totals['newly_correct']+=int(hits[-1] and not before)
                    totals['lost']+=int(before and not hits[-1])
                if k=='parent':totals['original_english']+=matches(w,old)
            methods[k]['exact']+=sum(hits)
            methods[k]['any']+=any(hits)
            methods[k]['all']+=all(hits)
    return dict(totals=totals,outputs=methods,coverage=reasons,by_hops=hops)
def evaluate(source,folder,pin):
    check(file(folder/'seal.json')==pin,'seal')
    m=json.loads((folder/'seal.json').read_bytes())
    check(m['source']==file(source) and file(folder/'predictions.jsonl')==m['predictions'] and m['scripts']==sources(),'identity')
    cases=facts.load(source)
    test=cases[:600] if m['split']=='dev' else cases[600:]
    with (folder/'predictions.jsonl').open() as f:d=grade(test,(json.loads(a) for a in f))
    s=d['outputs']
    improved=all(s['full'][q]>s[k][q] for q in ('exact','all') for k in MODES[:2])
    return dict(pin=pin,split=m['split'],**d,passes=improved and not m['stats']['conflict'] and m['revoked'])
if __name__=='__main__':
    mode=sys.argv[1];src=Path(sys.argv[2]);out=Path(sys.argv[3])
    if mode=='capture':data=capture(src,sys.argv[4],out)
    elif mode=='grade':data=evaluate(src,out,sys.argv[4])
    elif mode=='dev':
        q=capture(src,'dev',out)
        data=dict(**q,grade=evaluate(src,out,q['pin']))
    else:raise ValueError('mode')
    print(json.dumps(data,sort_keys=True,indent=1))
