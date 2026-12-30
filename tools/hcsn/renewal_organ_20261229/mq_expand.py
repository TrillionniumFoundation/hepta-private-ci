"""Reopen locked English queries and add only absent, single-valued prior facts."""
from pathlib import Path
from hashlib import sha1
from collections import Counter
import sys,json,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mq_runner as r
from mq_runner import mem,check,file,hia,facts
FULL='86f8c0d357f55173fc80a1d040e3eb480e2e76a7'
ORIGINAL='6772a26da57ed22b75acdf1f8d58bee5cf8b4ce32913609958cf7c74d4323e9a'
def supplement(path):
    b=path.read_bytes()
    check(len(b)==44662559 and sha1(b'blob %d\0'%len(b)+b).hexdigest()==FULL,'archive')
    rows=json.loads(b)
    check(len(rows)==9218,'world count')
    return facts.graph(rows)
def expand(cases,path):
    table,names,_=facts.graph(cases)
    plus,wider,_=supplement(path)
    stats=Counter()
    stats['initial']=len(table)
    stats['additional_candidates']=len(plus)
    for k,v in plus.items():
        if k in table:
            stats['same' if table[k]==v else 'disagree']+=1
        elif len(v)!=1:stats['ambiguous']+=1
        else:
            table[k]=v;stats['filled']+=1
    for k,n in wider.items():
        if k not in names and len(n)==1:
            names[k]=n;stats['new_names']+=1
    stats['final']=len(table)
    return table,names,dict(stats)
def preserve(previous,current,counts):
    for (u,w,_),(v,n,_) in zip(previous,current,strict=True):
        if u is not None:
            check(v==u and w==n,'prior answer changed')
            counts['retained']+=1
        elif v is not None:counts['recovered']+=1
        else:counts['still_no_id']+=1
def run(source,extension,sealed,out):
    t=time.monotonic()
    check(file(sealed/'seal.json')==ORIGINAL,'earlier')
    m=json.loads((sealed/'seal.json').read_bytes())
    check(m['source']==file(source) and m['predictions']==file(sealed/'predictions.jsonl')
          and m['scripts']==r.sources() and m['split']=='unseen','earlier scores')
    out.mkdir(mode=0o700)
    items=facts.load(source)
    roots=items[600:]
    table,names,stats=expand(items,extension)
    engine=hia.CarryNative()
    graph=mem.Parent(table,engine)
    check(all(graph.get(k)==mem.single(v) for k,v in table.items()),'extended facts')
    diag=Counter()
    with (sealed/'predictions.jsonl').open() as f,(out/'answers.jsonl').open('x') as w:
        for c,old in zip(roots,map(json.loads,f),strict=True):
            actions,labels,conflict=r.requests(c)
            check(not conflict,'conflict')
            child=mem.Cell(graph)
            for k,v in actions.items():child.assign(k,v)
            child.verify()
            control=r.votes(r.baseline(c),graph,child,names,labels)
            preserve(old['structured'],control,diag)
            rows=[]
            for h in old['english']:
                vs=r.votes(h['parse'],graph,child,names,labels)
                preserve(h['votes'],vs,diag)
                rows.append(dict(parse=h['parse'],votes=vs))
            w.write(json.dumps(dict(english=rows,structured=control),sort_keys=True)+'\n')
            child.close()
    check(graph.start==graph.fingerprint(),'restore')
    closed=file(out/'answers.jsonl')
    with (out/'answers.jsonl').open() as w:
        result=r.grade(roots,map(json.loads,w))
    improved=result['outputs']['full']['exact']>4586 and result['outputs']['full']['structured']>1671
    return dict(original=ORIGINAL,source=file(extension),supplement=stats,weights=graph.start,replay=diag,
        program=file(Path(__file__)),results=result,native_calls=engine.calls,gpu=False,
        restored=True,output=closed,seconds=time.monotonic()-t,passes=improved)
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
