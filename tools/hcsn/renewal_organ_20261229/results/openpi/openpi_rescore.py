"""Independent post-seal arithmetic cross-check of OpenPI location measures.
Requires a prior main score and sealed predictions. Never opens other splits.
"""
from pathlib import Path
from hashlib import sha256
from collections import Counter,defaultdict
import re,json,unicodedata,itertools
from openpi_grid import project,source,need
from openpi_score import ADP
def clean(s):return ' '.join(unicodedata.normalize('NFKC',s).casefold().split())
def place(s):
    tokens=clean(s).split()
    n=max([len(prefix.split())for prefix in ADP if len(tokens)>len(prefix.split())and tokens[:len(prefix.split())]==prefix.split()]+[0])
    tokens=tokens[n:]
    if len(tokens)>1 and tokens[0]in ('a','an','the'):tokens=tokens[1:]
    return ' '.join(tokens)
def check_score(root,workspace,predictions,plan,result):
    scope=['state_core','state_text','rank1_core','rank1_text','rank5_core','rank5_text','emitted_subject','event_core','event_text','linked_before_after']
    allgroups={};totals=Counter();both={a:Counter()for a in plan['arms']}
    diffs={p:Counter()for p in plan['comparisons']};sanity={}
    for split in ('dev','test'):
        sealed=result[split];dst=predictions/split
        seal=(dst/'seal.json').read_bytes()
        need(sha256(seal).hexdigest()==sealed['identity']['seal']==plan[split]['seal'],'seal')
        objs=json.loads(seal)
        info=(workspace/split/'input.jsonl').read_bytes()
        need(sha256(info).hexdigest()==plan[split]['input']==objs['input'],'projection')
        grid=[json.loads(v)for v in info.splitlines()]
        recs=project(root,split,(workspace/split/'order.key').read_bytes())[0]
        labels={uid:(i,t)for i,(_,ids,_,_)in enumerate(recs)for t,uid in enumerate(ids)}
        raw=source(root,split,True)
        need(sha256(raw).hexdigest()==sealed['answer_sha256'],'answers')
        good=defaultdict(set);observed=set()
        for line in raw.splitlines():
            part=re.search(rb'(?:^\s*\{|,)\s*"id"\s*:\s*("(?:\\.|[^"\\])*")',line)
            if not part:raise ValueError('envelope')
            uid=json.loads(part[1])
            if uid not in labels:continue
            i,t=labels[uid];observed.add(uid)
            for row in json.loads(line)['answers_metadata']:
                e,l,r,a=map(clean,(row['entity'],row['before'],row['after'],row['attr']))
                if a=='location'and e and place(r)not in ('','-','?'):good[i,t,e].add((l,r))
        need(observed==set(labels),'index')
        gt=set(good);n=len(gt)
        main=sealed['report']
        need(n==main['denominators'].get('all',0),'denominator')
        available={(i,t,e)for (i,t,e)in gt if e in grid[i]['participants']}
        need(len(available)==main['denominators'].get('page_slot',0),'available')
        matches={}
        for a in plan['arms']:
            data=(dst/(a+'.jsonl')).read_bytes()
            need(sha256(data).hexdigest()==objs['outputs'][a],'prediction')
            pred=[json.loads(line)for line in data.splitlines()]
            issued={(i,t,grid[i]['participants'][j]):clean(s)for i,v in enumerate(pred)for t,step in enumerate(v['events'])for j,s in step}
            hits={k:set()for k in scope}
            hits['emitted_subject']=set(issued)&gt
            for idx in available:
                i,t,e=idx;j=grid[i]['participants'].index(e);out=pred[i]
                left,right=(clean(x) for x in out['state'][j][t:t+2])
                ranking=[clean(x)for x in out['rank'][j][t]]
                target={r for l,r in good[idx]}
                for tag,vals in [('state',[right]),('rank1',ranking[:1]),('rank5',ranking),('event',[issued.get(idx,'')])]:
                    if set(vals)&target:hits[tag+'_text'].add(idx)
                    if set(map(place,vals))&set(map(place,target)):hits[tag+'_core'].add(idx)
                linked={(place(l),place(r))for l,r in good[idx] if place(l)not in ('','?','-')}
                if (place(left),place(right))in linked:hits['linked_before_after'].add(idx)
            matches[a]=hits
            for key in scope:
                need(len(hits[key])==main['per_arm'][a]['all'].get(key,0),key)
                both[a][key]+=len(hits[key])
            need(len(issued)==main['events'][a]['events'],'event total')
            for tag,k in [('subjects','emitted_subject'),('event_core','event_core'),('event_text','event_text')]:
                l=len(hits[k]);nq=len(issued)+n
                need(main['events'][a][tag+'_f1']==(2*l/nq if nq else None),'micro')
        for p in plan['comparisons']:
            a,b=p.split('/')
            for k in scope:
                x,y=matches[a][k],matches[b][k]
                check=main['comparisons'][p][k]
                for field,v in [('gain',len(x-y)),('loss',len(y-x)),('both',len(x&y))]:
                    need(check[field]==v,'paired '+field)
                    diffs[p][k,field]+=v
                counts=Counter(i for i,_,_ in x-y)
                counts.subtract(i for i,_,_ in y-x)
                dist={0:1}
                for delta in counts.values():
                    if delta:
                        nxt=Counter()
                        for off,m in dist.items():
                            nxt[off-delta]+=m;nxt[off+delta]+=m
                        dist=nxt
                tail=sum(v for j,v in dist.items()if abs(j)>=abs(len(x)-len(y)))
                need(tail==check['numerator']and sum(dist.values())==check['denominator'],'block')
        sanity[split]=dict(pages=len(grid),targets=n,available=len(available),by_arm=len(matches)*len(scope),paired=len(diffs)*len(scope))
    total=result['combined']
    for a,c in both.items():
        for k,v in c.items():need(total['per_arm'][a]['all'].get(k,0)==v,'combined hits')
    for p,c in diffs.items():
        for (k,field),v in c.items():need(total['comparisons'][p][k][field]==v,'combined pairs')
    return dict(scope=scope,checks=sanity,matched=True)
