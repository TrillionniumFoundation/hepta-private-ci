"""Reconstruct distinct event schedules for inference with no numerical scores in the inputs."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
import sys,time,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mq_cf_transfer as tc
import mq_orbit_single as o
import mq_synapse as sn
from mq_runner import check,file,hia,facts,mem,english,norm,baseline
import numpy as np
def proposals(q,parser):
    tokens=norm(q).split()
    eligible={}
    for i in range(len(tokens)):
        for j in range(i+1,min(len(tokens),i+parser.longest)+1):
            key=' '.join(tokens[i:j])
            for src in parser.alias.get(key,()):
                if len(key)>eligible.get(src,(0,))[0]:eligible[src]=len(key),i,j
    for src,(n,i,j) in sorted(eligible.items()):
        if n!=max(x[0] for x in eligible.values()):continue
        line=' '+' '.join(tokens[:i]+['entity']+tokens[j:])+' '
        active={}
        for k,words in parser.lex.items():
            hits=[(w,line.index(' '+t+' ')) for t,w in words if ' '+t+' ' in line]
            if hits:
                v=max(a for a,b in hits)
                active[k]=v,min(b for a,b in hits if a==v)
        for path in parser.options(src):
            bits=[0]*4
            for t,r in enumerate(path):
                w,pos=active.get(r,(0,1000000))
                check(0<=w<=18,'word strength')
                bits[t]=(64 if r in path[:t] else w) | (32 if t>=2 else 0)
                if t==len(path)-1:
                    if pos<24:bits[t]|=128
                    if r=='P495' and ' country ' in line:bits[t]|=256
            yield (src,path),bits

def process(inputs,cap,out,scores=None):
    t0=time.monotonic()
    out.mkdir(mode=0o700)
    pred=cap/'predictions.jsonl'
    check(file(pred)=='9200faa9fa02c2938f0f6d9ec0521b95a2273f74e50ab983e17cebb0ac04b2b5','prior')
    full,items,_=tc.pt.split(*inputs)
    table,names,_=facts.graph(full)
    engine=hia.CarryNative()
    base=mem.Parent(table,engine)
    p=tc.Frozen(base)
    parser=english.Parser(names,table,p)
    bank=tc.val.Circuit(base,[tc.r.requests(c)[0] for c in items])
    uses=Counter()
    patterns=Counter()
    queries=[]
    with pred.open() as f:
        for i,(c,line) in enumerate(zip(items,f,strict=True)):
            d=tc.overlays(bank,i)
            previous=json.loads(line)
            for q,res in zip(c['questions'],previous,strict=True):
                pool={}
                control=o.ranked(q,parser)
                for task,events in proposals(q,parser):
                    image=o.image(p,d,task)
                    block=image is not o.OPEN and not image
                    if block:events[-1]|=512
                    mask=tuple(events)
                    need=control[task]-(128 if block else 0)
                    if mask in patterns:check(patterns[mask]==need,'conflicting score')
                    patterns[mask]=need
                    pool[task]=(mask,image)
                    uses['candidates']+=1
                    uses['blocked']+=block
                check(set(pool)==set(control),'lexical pool')
                queries.append((list(pool.values()),res['rank_cover'][0],c['orig']['new_triples'][-1][-1]))
                uses['no_candidates']+=not bool(pool)
    masks=sorted(patterns)
    with (out/'schedules.json').open('x') as f:json.dump(masks,f,separators=(',',':'))
    target=np.array([patterns[k] for k in masks])
    check(np.array_equal(sn.ideal(masks),target),'terms')
    programs=dict(compact=sn.fast(masks),cleared=sn.fast(masks,forget=True),
        silence=sn.fast(masks,no_gate=True),uniform=np.where(target< -40,-128.,0.))
    if scores is not None:
        data=json.loads(Path(scores).read_bytes())
        check(data['masks']==file(out/'schedules.json'),'schedules')
        programs['physical']=np.asarray(data['values'],dtype='f4')
    reports={}
    for name,values in programs.items():
        eps=float(abs(values-target).max())
        scores=dict(zip(masks,map(int,np.rint(values)),strict=True))
        v=Counter()
        v['mask_errors']=int((np.rint(values)!=target).sum())
        for pool,base_id,gold in queries:
            keys=[(scores[mask],image) for mask,image in pool if scores[mask]>=-40]
            best=max((a for a,b in keys),default=0)
            images=[im for w,im in keys if w==best]
            obj=o.terminal(o.join(images))
            v['ID']+=obj==gold;v['answers']+=obj is not None
            v['changed']+=obj!=base_id
            v['lost']+=obj!=gold and base_id==gold
            v['gained']+=obj==gold and base_id!=gold
        reports[name]=dict(v,peak_error=eps)
    return dict(n=len(queries),mask_count=len(patterns),stats=uses,source=file(__file__),
        weights=file(sn.__file__),masks=file(out/'schedules.json'),bytes=(out/'schedules.json').stat().st_size,
        reports=reports,seconds=time.monotonic()-t0,native_calls=engine.calls)
if __name__=='__main__':
    print(json.dumps(process(list(map(Path,sys.argv[1:4])),*map(Path,sys.argv[4:])),sort_keys=True,indent=1))
