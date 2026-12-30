"""Evaluation only. No policy calls, no access to policy tuning or model state."""
from pathlib import Path
from collections import Counter
import json,math,statistics,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from world_data import TYPES,group_rows,check,key,encode
def readout(v,n):
    check(type(v)is list and len(v)==4 and type(v[0])is int and 0<=v[0]<n,'slot')
    check(all(type(x)in (int,float) and math.isfinite(x) and abs(x)<=16 for x in v[1:]),'point')
    return v[0],v[1:]
def conflicts(board,slot,p,s):
    return any(j!=slot and max(abs(u-v)for u,v in zip(q,p))<.9*s for j,q in enumerate(board))
def nextboard(board,cmd):
    slot,p=readout(cmd,len(board))
    return [q if j!=slot else p for j,q in enumerate(board)]
def visit(row,gold,cmd):
    b=row['board'];s=row['side']
    i,p=readout(cmd,len(b))
    j=gold['slot']
    valid=gold['valid']
    collision=conflicts(b,i,p,s)
    truth_collision=conflicts(b,j,gold['point'],s)
    e=math.dist(gold['point'],p)/s
    z=math.dist(b[i],b[j])/s
    return dict(n=1,valid=int(valid),source=int(valid and i==j),
       target=int(valid and e<=1),joint=int(valid and i==j and e<=1),
       half=int(valid and i==j and e<=.5),collision=int(collision),
       gold_conflict=int(valid and truth_collision),
       clear=int(valid and i==j and e<=1 and not collision),
       source_l2=z if valid else None,target_l2=e if valid else None)
def rollout(seq,cmds):
    if not seq['complete']:
        check(cmds==[],'unsupported rollout')
        return dict(incomplete=1)
    check(len(cmds)==len(seq['steps']),'length')
    b=seq['initial'];ok=True;hits=0;collisions=0
    check(bool(cmds),'empty')
    canonical=[s['rows'][0] for s in seq['steps']]
    for s,q,v in zip(seq['steps'],canonical,cmds):
        result=visit(dict(q,board=b),s['gold'],v)
        hits+=result['joint'];collisions+=result['collision']
        ok&=bool(result['joint'])
        b=nextboard(b,v)
    gap=[math.dist(x,y)/q['side'] for x,y in zip(b,s['after'])]
    return dict(worlds=1,actions=len(cmds),source_target=hits,all_steps=int(ok),
         final_all=int(max(gap)<=1),objects=len(gap),object_hits=sum(x<=1 for x in gap),
         sum_object_l2=sum(gap),collision=collisions)
def pair(a,b):
    total=sum(map(abs,a))
    # Exact two-sided paired sign flip for sums of integer per-world wins minus losses.
    counts={0:1}
    for x in map(abs,a):
        if x:
            q=Counter(counts)
            for i,n in counts.items():q[i+x]+=n
            counts=q
    check(sum(a)==b['won']-b['lost'],'net')
    tail=sum(k for i,k in counts.items() if abs(2*i-total)>=abs(sum(a)))
    return dict(won=b['won'],lost=b['lost'],both=b['both'],delta=sum(a),worlds=len(a),
       positive=sum(x>0 for x in a),negative=sum(x<0 for x in a),equal=a.count(0),
       sign_p=tail/sum(counts.values()))
def score(seq,predictions,pairs):
    out={}
    lengths=[sum(len(z['rows'])for z in s['steps'])for s in seq]
    for arm,guesses in predictions.items():
        check(len(guesses)==len(seq),'sequence count')
        panels={};replay=Counter();masks=[]
        for s,z,size in zip(seq,guesses,lengths):
            check(set(z)=={'independent','chain'}and len(z['independent'])==size,'keys')
            replay.update(rollout(s,z['chain']))
            rows=[];i=0
            for step in s['steps']:
                g=step['gold']
                for v in step['rows']:
                    row=visit(v,g,z['independent'][i]);i+=1
                    rows.append(row)
                    labels=['all',s['group'],s['style'],'secondary' if g['secondary']else'primary',
                          'unambiguous' if g['valid'] else 'no_unique']
                    for label in labels:panels.setdefault(label,[]).append(row)
            masks.append(rows)
        stats={}
        for k,panel in panels.items():
            value=Counter()
            for r in panel:value.update({name:v for name,v in r.items()if not name.endswith('_l2')})
            for n in ('source_l2','target_l2'):
                points=[e[n]for e in panel if e[n]is not None]
                value[n]=[statistics.mean(points),statistics.median(points)]if points else None
            stats[k]=value
        out[arm]=dict(independent=stats,replay=dict(replay),_rows=masks)
    comparison={}
    for item in pairs:
        s,t=item.split('/')
        cmp={}
        for metric in ('source','target','joint','half','clear'):
            sizes=[];hits=Counter()
            for l,r in zip(out[s]['_rows'],out[t]['_rows'],strict=True):
                diff=0
                for x,y in zip(l,r,strict=True):
                    a,b=x[metric],y[metric]
                    hits['won']+=a>b;hits['lost']+=a<b;hits['both']+=bool(a and b)
                    diff+=a-b
                sizes.append(diff)
            cmp[metric]=pair(sizes,hits)
        comparison[item]=cmp
    for a in out.values():del a['_rows']
    return dict(results=out,comparisons=comparison)
