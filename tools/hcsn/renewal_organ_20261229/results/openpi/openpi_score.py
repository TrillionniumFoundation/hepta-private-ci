"""Two-panel evaluator for sparse OpenPI location changes.
Sealed predictions for BOTH panels must validate before any reference read.
No external code, network, training, selection or per-item outputs.
"""
from pathlib import Path
from collections import defaultdict,Counter
import re,json,os,argparse
from openpi_grid import REV,Q,A,need,sha,dump,write,norm,source,spans,tag,project

HEXD=re.compile('[0-9a-f]{64}')
ARM=re.compile('[A-Za-z][A-Za-z0-9_-]{0,47}')
# Complement metric drops one relation and a single article. Strict metric does neither.
ADP=tuple(sorted(('in front of','on top of','at the bottom of','at the top of','in the middle of',
   'inside of','outside of','out of','next to','on','in','at','under','over','into','onto','through','inside',
   'outside','above','below','between','behind','from','to','near','around','underneath','beneath',
   'off','beside','by','against','within','along','toward','towards','across','beyond','among','upon'),
   key=lambda x:(-len(x),x)))
def split_place(s):
    x=norm(s)
    if x in ('','?','-'):return '',x
    for p in ADP:
        if x.startswith(p+' '):
            noun=x[len(p)+1:]
            return p,re.sub('^(a|an|the) +','',noun,count=1)
    return '',re.sub('^(a|an|the) +','',x,count=1)
def core(s):return split_place(s)[1]
def valid(s):
    return type(s)is str and bool(norm(s)) and norm(s)not in ('?','-')and bool(core(s))and core(s)not in ('?','-')
def unambiguous(z):
    out={}
    for k,v in z:
        need(k not in out,'duplicate JSON key')
        out[k]=v
    return out
def read(b):return json.loads(b,object_pairs_hook=unambiguous)
def shape(row,starts,obj,causal):
    need(type(obj)is dict and set(obj)=={'rank','state','events'},'three outputs')
    n=len(row['participants']);m=len(row['sentence_texts'])
    for name,N in [('rank',n),('state',n),('events',m)]:
        need(type(obj[name])is list and len(obj[name])==N,'axis')
    for j in range(n):
        scores=obj['rank'][j];values=obj['state'][j]
        need(type(scores)is list and len(scores)==m and type(values)is list and len(values)==m+1,'timeline')
        need(all(type(x)is str and (norm(x)in ('-','?')or valid(x))for x in values),'state')
        if causal:need(norm(values[0])=='-','causal initial')
        for t,S in enumerate(scores,1):
            need(type(S)is list and len(S)<=5 and all(map(valid,S))and len(set(map(norm,S)))==len(S),'ranking')
            if causal and starts[j]>t:need(not S and norm(values[t])=='-','unseen span use')
    for t,S in enumerate(obj['events'],1):
        need(type(S)is list and len(S)<=5,'event count')
        ids=set()
        for a in S:
            need(type(a)is list and len(a)==2,'event tuple')
            j,y=a
            need(type(j)is int and 0<=j<n and j not in ids and valid(y),'event')
            need(not causal or starts[j]<=t,'event from future')
            ids.add(j)
def validate(root,split,private,folder,plan):
    ref=plan[split];seal=ref['seal'];p=plan['program']
    need(all(HEXD.fullmatch(x)for x in (seal,p,ref['input'])),'hashes')
    b=(folder/'seal.json').read_bytes()
    need(sha(b)==seal,'seal')
    m=read(b)
    need(m['input']==ref['input']and m['program']==p,'program and input')
    need(set(m['outputs'])==set(plan['arms']),'roster')
    key=(private/'order.key').read_bytes();meta=read((private/'identity.json').read_bytes())
    need(meta['revision']==REV and meta['split']==split and meta['order_commit']==sha(tag(split,key))==ref['order_commit'],'commitment')
    need(tuple(meta['questions'])==Q[split]and tuple(meta['answers'])==A[split],'originals')
    records,counts=project(root,split,key)
    raw=(private/'input.jsonl').read_bytes()
    need(raw==b''.join(dump(row)for _,_,row,_ in records),'projection')
    need(m['input']==sha(raw)==meta['projection']['sha256']and meta['counts']==counts,'projection digest')
    saved={}
    for arm,h in m['outputs'].items():
        need(ARM.fullmatch(arm)and HEXD.fullmatch(h),'arm')
        f=(folder/(arm+'.jsonl')).read_bytes()
        need(sha(f)==h and (f.endswith(b'\n')or f==b''),'outputs')
        v=[read(x)for x in f.splitlines()]
        need(len(v)==len(records),'record count')
        for (_,_,row,starts),x in zip(records,v,strict=True):shape(row,starts,x,arm in plan['causal'])
        saved[arm]=v
    return records,saved,dict(split=split,counts=counts,seal=seal,outputs=m['outputs'],input=sha(raw),order_key_after_seal=key.hex())
def accepted_plans(plan):
    arms=plan['arms'];pairs=plan['comparisons']
    need(arms and len(set(arms))==len(arms)and all(ARM.fullmatch(x)for x in arms),'arm names')
    need(set(plan['causal'])<=set(arms) and len(pairs)==len(set(pairs)),'scope')
    for p in pairs:
        u,v=p.split('/');need(u!=v and {u,v}<=set(arms),'pair')

def reference(root,split,records):
    """Read only the retained rows' answer objects, after both panels validate."""
    raw=source(root,split,True)
    wanted={uid for _,ids,_,_ in records for uid in ids}
    data={};counts=Counter()
    # Parse the ID only for excluded pages. Never parse their annotations.
    for line in raw.splitlines():
        match=re.match(rb'^\s*\{\s*"id"\s*:\s*("(?:[^"\\]|\\.)*")',line)
        if not match:
            match=re.search(rb',\s*"id"\s*:\s*("(?:[^"\\]|\\.)*")\s*\}\s*$',line)
        need(bool(match),'answer envelope')
        uid=json.loads(match[1])
        if uid not in wanted:continue
        q=read(line);need(uid==q['id']and uid not in data,'answer id')
        groups=defaultdict(set)
        for z in q['answers_metadata']:
            counts['annotated_rows']+=1
            if norm(z['attr'])!='location':continue
            counts['location_rows']+=1
            entity=norm(z['entity']);before=norm(z['before']);after=norm(z['after'])
            if not entity or not valid(after):
                counts['blank_or_marker']+=1;continue
            groups[entity].add((before,after))
        counts['unique_steps_entities']+=len(groups)
        counts['distinct_before_after']+=sum(len(x)for x in groups.values())
        counts['distinct_after']+=sum(len({v for a,v in x})for x in groups.values())
        data[uid]=dict(groups)
    need(set(data)==wanted,'missing reference steps')
    return [[data[u]for u in ids]for _,ids,_,_ in records],dict(counts),sha(raw)

def dimensions(records,refs):
    facts=[]
    for (_,_,row,first),gt in zip(records,refs,strict=True):
        terms={x:j for j,x in enumerate(row['participants'])}
        text=list(map(norm,row['sentence_texts']));page=[]
        for t,targets in enumerate(gt,1):
            before=gt[t-2]if t>=2 else {}
            cells=[]
            for entity,items in sorted(targets.items()):
                places={x for _,x in items};locs=set(map(core,places))
                with_rel={split_place(x)for x in places if split_place(x)[0]}
                j=terms.get(entity);visible=j is not None and first[j]<=t
                cur=entity in spans([text[t-1]])
                status='current'if cur else 'earlier'if visible else 'only_future'if j is not None else 'unseen'
                area='current'if any(x in text[t-1]for x in locs)else (
                     'earlier'if any(x in s for s in text[:t-1]for x in locs)else
                     'only_future'if any(x in s for s in text[t:]for x in locs)else 'absent')
                prev={k:{core(x)for _,x in rows}for k,rows in before.items()}
                same=bool(locs&prev.get(entity,set()))
                cross=any(k!=entity and locs&v for k,v in prev.items())
                keys=['all','entity_'+status,'place_'+area,'visible'if visible else 'not_visible',
                      'page_slot'if j is not None else 'no_page_slot',
                      'single_after'if len(places)==1 else 'multiple_after',
                      'single_core'if len(locs)==1 else 'multiple_core',
                      'with_direction'if with_rel else 'unmarked',
                      'last_step'if t==len(gt)else 'nonlast',
                      'slot_and_place_in_prefix'if visible and area in ('current','earlier')else 'other_coverage']
                if same:keys.append('same_preceding_slot')
                if cross:keys.append('other_preceding_slot')
                if cross and not same:keys.append('other_no_self_evidence')
                if cross and all(core(b)not in locs and valid(b)for b,_ in items):keys.append('other_and_changed')
                if any(core(b)in prev.get(entity,set())for b,_ in items if valid(b)):keys.append('source_consistent')
                cells.append((entity,j,places,locs,with_rel,items,keys))
            page.append(cells)
        facts.append(page)
    return facts

MEASURES='state_core state_text rank1_core rank1_text rank5_core rank5_text emitted_subject event_core event_text linked_before_after'.split()
def measure(order,cases,arms,pairs):
    facts=dimensions(order,cases)
    stats=defaultdict(Counter);per=defaultdict(lambda:defaultdict(Counter))
    mask={a:{k:[]for k in MEASURES}for a in arms}
    rates={a:Counter()for a in arms}
    for i,(_,_,row,_) in enumerate(order):
        for a in arms:
            for k in MEASURES:mask[a][k].append([])
        for t,cells in enumerate(facts[i],1):
            for a,source in arms.items():
                u=source[i];e={row['participants'][j]:norm(v)for j,v in u['events'][t-1]}
                q=rates[a];q['events']+=len(e);q['targets']+=len(cells)
                q['steps']+=1;q['steps_without_reference']+=not cells
                q['emitted_without_reference']+=len(e)if not cells else 0
                for entity,j,places,locs,relations,links,keys in cells:
                    if a==next(iter(arms)):
                        for k in keys:stats[k]['n']+=1
                    ranked=[]if j is None else list(map(norm,u['rank'][j][t-1]))
                    before=''if j is None else norm(u['state'][j][t-1])
                    state=''if j is None else norm(u['state'][j][t])
                    event=e.get(entity,'')
                    m=dict(state_core=core(state)in locs,state_text=state in places,
                        rank1_core=any(core(v)in locs for v in ranked[:1]),rank1_text=any(v in places for v in ranked[:1]),
                        rank5_core=any(core(v)in locs for v in ranked),rank5_text=any(v in places for v in ranked),
                        emitted_subject=entity in e,event_core=core(event)in locs,event_text=event in places,
                        linked_before_after=any(valid(x)and (core(before),core(state))==(core(x),core(y))for x,y in links))
                    for k,x in m.items():mask[a][k][-1].append(int(x))
                    q['event_core']+=m['event_core'];q['event_text']+=m['event_text'];q['subjects']+=m['emitted_subject']
                    extras=dict(rank_nonempty=bool(ranked),rank_count=len(ranked),
                         state_with_direction=bool(relations)and split_place(state) in relations,
                         top_with_direction=bool(relations and ranked and split_place(ranked[0])in relations),
                         event_with_direction=bool(relations)and split_place(event)in relations,
                         event_state_agree=bool(event)and core(event)==core(state),
                         event_in_rank=bool(event)and any(core(event)==core(v)for v in ranked))
                    c={k:int(v)for k,v in {**m,**extras}.items()}
                    for k in keys:per[a][k].update(c)
    def ratio(x,y):return x/y if y else None
    for a,q in rates.items():
        n=q['targets'];count=q['events']
        for key in ('subjects','event_core','event_text'):
            hits=q[key]
            q[key+'_fp']=count-hits;q[key+'_fn']=n-hits
            q[key+'_precision']=ratio(hits,count);q[key+'_recall']=ratio(hits,n);q[key+'_f1']=ratio(2*hits,count+n)
            need(per[a]['all']['emitted_subject'if key=='subjects'else key]==hits,'event totals')
        v=per[a]['all']
        need(v['state_text']<=v['state_core']<=per[a]['page_slot']['state_core']and
             v['rank1_text']<=v['rank1_core']<=v['rank5_core']<=n,'subset')
        need(v['event_text']<=v['event_core']<=v['emitted_subject']<=n,'event matching')
    comparisons={}
    for pair in pairs:
        a,b=pair.split('/')
        comparisons[pair]={k:paired(mask[a][k],mask[b][k])for k in MEASURES}
    return dict(denominators={k:q['n']for k,q in stats.items()},per_arm=per,events=rates,comparisons=comparisons)
def paired(x,y):
    gains=losses=both=n=0;d=[]
    for u,v in zip(x,y,strict=True):
        d.append(sum(u)-sum(v))
        for i,j in zip(u,v,strict=True):
            gains+=i>j;losses+=i<j;both+=bool(i and j);n+=1
    poly=[1]
    for step in map(abs,d):
        if step:poly=[a+b for a,b in zip(poly+[0]*step,[0]*step+poly)]
    numerator=sum(c for j,c in enumerate(poly)if abs(2*j-len(poly)+1)>=abs(gains-losses))
    denominator=sum(poly)
    need(gains-losses==sum(d) and denominator==1<<sum(bool(z)for z in d),'pair')
    return dict(n=n,gain=gains,loss=losses,both=both,up=sum(z>0 for z in d),down=sum(z<0 for z in d),
                tie=d.count(0),numerator=numerator,denominator=denominator,p=numerator/denominator)
def evaluate(root,workspace,predictions,plan):
    accepted_plans(plan)
    checked={}
    for split in ('dev','test'):
        checked[split]=validate(root,split,workspace/split,predictions/split,plan)
    merged=[];gold=[];pool={k:[]for k in plan['arms']};results={}
    for split,(records,pred,metadata)in checked.items():
        refs,notes,h=reference(root,split,records)
        report=measure(records,refs,pred,plan['comparisons'])
        results[split]=dict(identity=metadata,reference=notes,answer_sha256=h,report=report)
        for k in pool:pool[k].extend(pred[k])
        merged.extend(records);gold.extend(refs)
    results['combined']=measure(merged,gold,pool,plan['comparisons'])
    for a in pool:
        for k in MEASURES:
            total=results['combined']['per_arm'][a]['all'][k]
            need(total==sum(results[s]['report']['per_arm'][a]['all'][k]for s in checked),'partition')
    return results
if __name__=='__main__':
    os.umask(0o077)
    p=argparse.ArgumentParser()
    for k in ('root','workspace','predictions','release','output'):p.add_argument(k,type=Path)
    a=p.parse_args()
    print(write(a.output,dump(evaluate(a.root,a.workspace,a.predictions,read(a.release.read_bytes())))))
