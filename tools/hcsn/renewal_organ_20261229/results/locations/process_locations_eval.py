"""Fixed training comparison. Only aggregate results are written, never text."""
import sys,json,os,hashlib,re
from pathlib import Path
from collections import Counter,defaultdict
import process_place as legacy
import process_place_window as old_window
from process_locations import *
from propara_score import eval_arm,norm as canon
from propara_grid import check,grid,sha,jsonb,write

LOCK='4abd2bc218ff1486b77652088b7ae5142ce15ef94c222a1ecb9cf861f9d7334c'
WEIGHT='6509ef3433dfe35034a65857c2dcf3bfbefdb6db19e088ca0f215581d735c94f'
PAIRS='state/instant state/infinite state/no_proxy state/no_roles state/role state/direction state/local state/memory state/linked state/window filled/local filled/window patched/window'.split()
def group(y,j,t,target,text):
    area='current'if y in text[t-1]else 'prior'if any(y in s for s in text[:t-1])else 'future'if any(y in s for s in text[t:])else 'unwritten'
    k=['all',area,'stable'if y==target[j][t-1]else 'change','one' if len(y.split())==1 else 'multi']
    if area=='prior':
        k.append('prior_same'if y==target[j][t-1]else 'prior_cross'if any(h!=j and z[t-1]==y for h,z in enumerate(target))else 'prior_other')
    if t==len(text):k.append('terminal')
    if ' of 'in y:k.append('of')
    if ' and 'in y:k.append('and')
    if ',' in y:k.append('comma')
    if y.endswith('s'):k.append('ends_s')
    if any(re.search(r'(?<!\w)'+re.escape(y)+r'(?!\w)',s)for s in text):k.append('literal')
    else:k.append('nonliteral')
    return k
def stats(pool,y):
    n=len(pool);rank=pool.index(y)+1 if y in pool else None
    return dict(n=1,size=n,empty=int(not pool),top=int(rank==1),top3=int(bool(rank and rank<=3)),
                top5=int(bool(rank and rank<=5)),top10=int(bool(rank and rank<=10)),hit=int(rank is not None))
def legacy_values(frames,tick,scope):
    lo=tick-1 if scope=='current'else 0
    hi=len(frames)if scope=='full'else tick
    best={}
    for k in range(lo,hi):
        delta=tick-1-k
        for a,p,v in frames[k]:
            value=legacy.SITE[p]-4*abs(delta)-(9 if delta<0 else 0)
            best[v]=max((value,k,-a),best.get(v,(-10**6,0,0)))
    return sorted(best,key=lambda q:(best[q],q),reverse=True)
def paired(x,y):
    tab={}
    for k in x:
        c=Counter()
        for h,g in zip(x[k],y[k],strict=True):
            d=0
            for a,b in zip(h,g,strict=True):
                c['gain']+=int(a>b);c['loss']+=int(a<b);d+=int(a)-int(b)
                c['both']+=int(a and b);c['n']+=1
            c['up']+=int(d>0);c['down']+=int(d<0);c['tie']+=int(d==0)
        tab[k]=c
    return tab

def run(path):
    raw=path.read_bytes()
    check(sha(raw)==LOCK and sha(Path(__file__).with_name('process_locations.py').read_bytes())==WEIGHT,'fixed identity')
    data=list(map(json.loads,raw.splitlines()))
    order=[(i,visible(d))for i,d in enumerate(data)]
    ref=[row['states']for row in data]
    versions=defaultdict(list);availability=defaultdict(lambda:defaultdict(Counter))
    grouped=defaultdict(Counter);budget=defaultdict(Counter)
    transitions=defaultdict(Counter);audit=Counter()
    for i,row in order:
        q=LocationField(row)
        old={m:legacy.predict(row,m)for m in ('memory','local','linked')}
        old['window']=old_window.predict(row,'bounded',1)
        lines={k:q.predict(k)for k in MODES}
        lines.update(old)
        for k in STAGES[:-1]:lines[k]=q.predict('state',k)
        lines['filled']=q.overlay(lines['local']);lines['patched']=q.overlay(lines['window'])
        for m,g in lines.items():
            check(grid(row,g),'prediction shape');versions[m].append(g)
        labels=[list(map(canon,z))for z in ref[i]]
        text=list(map(canon,q.ss));legacy_frames=[list(legacy.places(s))for s in text]
        for j,track in enumerate(labels):
            for t,y in enumerate(track[1:],1):
                for scope in SCOPES:
                    B=legacy_values(legacy_frames,t,scope)
                    budget['legacy/'+scope].update(n=1,size=len(B),empty=int(not B))
                    R=q.ranked(j,t,scope);A=[v.value for v in R]
                    budget['morph/'+scope].update(n=1,size=len(A),empty=int(not A))
                    if scope=='prefix':
                        old_hit=canon(lines['local'][j][t])==y
                        new_hit=canon(lines['state'][j][t])==y
                        record=transitions['direct']
                        record['n']+=1
                        record['filled']+=int(lines['filled'][j][t]!=lines['local'][j][t])
                        record['uncertain_anchor']+=int(lines['local'][j][t]=='?')
                        if y not in ('-','?'):
                            record['named']+=1
                            record['missing']+=int(y not in A)
                            record['found_below_first']+=int(y in A[1:])
                            record['top1']+=int(A[:1]==[y])
                            record['top1_state_wrong']+=int(A[:1]==[y]and not new_hit)
                            record['other_state_correct']+=int(A[:1]!=[y]and new_hit)
                            record['state_correct']+=int(new_hit)
                            record['old_state_correct']+=int(old_hit)
                            if new_hit:check(y in A,'state must be in reachable pool')
                    if y in ('-','?'):continue
                    keys=group(y,j,t,labels,text)
                    for name,pool in [('legacy',B),('morph',A)]+[(k,[v.value for v in q.ranked(j,t,scope,k)])for k in STAGES[:-1]]:
                        d=stats(pool,y)
                        for key in keys:availability[name+'/'+scope][key].update(d)
                    d=transitions[scope]
                    d['candidate_gain']+=int(y in A and y not in B)
                    d['candidate_loss']+=int(y not in A and y in B)
                    d['top_gain']+=int(A[:1]==[y]and B[:1]!=[y])
                    d['top_loss']+=int(A[:1]!=[y]and B[:1]==[y])
                    if scope=='prefix':
                        for key in keys:
                            grouped[key]['n']+=1
                            for method,grid0 in lines.items():grouped[key][method]+=int(grid0[j][t]==y)
    measures={};hits={}
    for key,values in versions.items():
        hits[key],d=eval_arm(order,values,ref)
        d['outputs']=sha(b''.join(jsonb(a)for a in values))
        measures[key]=d
    comp={p:paired(*(hits[o]for o in p.split('/')))for p in PAIRS}
    for scope in SCOPES:
        row=[availability[k+'/'+scope]['all']['hit']for k in STAGES]
        check(row==sorted(row)and availability['morph/'+scope]['all']['n']==4251,'nested tiers')
    d=transitions['direct']
    check(sum(d[k]for k in ('missing','found_below_first','top1'))==d['named'],'partition')
    check(d['top1']-d['top1_state_wrong']+d['other_state_correct']==d['state_correct'],'handoff')
    check(d['state_correct']==measures['state']['scores']['named_location']['correct'],'state scoring')
    for m,v in measures.items():
        check(grouped['all'][m]==v['scores']['named_location']['correct'],'reconciliation')
    return dict(training_only=True,training=LOCK,weights=WEIGHT,candidates=availability,
                all_grid_budget=budget,decisions=transitions,states=measures,control=comp,locations=grouped)
if __name__=='__main__':
    os.umask(0o077)
    print(write(Path(sys.argv[2]),jsonb(run(Path(sys.argv[1])))))
