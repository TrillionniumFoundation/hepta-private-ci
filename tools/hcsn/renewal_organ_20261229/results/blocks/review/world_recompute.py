"""Independent Blocks evaluation. No prediction or reference files read by default.
Raw dicts from a caller's already verified source. No model calls or per-case output.
"""
from collections import Counter,defaultdict
from math import hypot,isfinite,isclose,fsum
from statistics import median
import hashlib,json
def validate(stmt,reason):
    if not stmt:raise ValueError(reason)
def strictobj(pairs):
    x=dict(pairs);validate(len(x)==len(pairs),'duplicate JSON key');return x
def obs(v):
    validate(isinstance(v,list)and len(v)==3 and all(type(n)in(int,float)and isfinite(n)for n in v),'coordinates')
    return tuple(v)
def delta(p,q):return hypot(p[0]-q[0],p[1]-q[1],p[2]-q[2])
def world(g,p):
    frames=[list(map(obs,x))for x in p['states']];n=len(frames[0])
    side=p['side_length']
    validate(type(side)in(int,float)and 0<side<2 and n>1 and all(len(x)==n for x in frames),'scale')
    actions=[]
    for a in p['notes']:
        if a['type']!='A0':continue
        t=a['start'];v=a['finish']
        validate(type(t)is int and type(v)is int and v==t+1 and 0<=t<v<len(frames),'time')
        prev,curr=frames[t:v+1]
        steps=sorted(((delta(curr[j],prev[j])/side,-j)for j in range(n)),reverse=True)
        j=-steps[0][1]
        actions.append(dict(begin=t,previous=prev,destination=curr,slot=j,valid=steps[0][0]>steps[1][0],secondary=steps[1][0]>.05,
              repetitions=len(a['notes'])))
    actions.sort(key=lambda x:x['begin'])
    return dict(group=g,style=p['decoration'],side=side,actions=actions,initial=frames[0],terminal=frames[-1],
           complete=[a['begin']for a in actions]==list(range(len(frames)-1)))
def vote(command,old,act,width):
    validate(type(command)is list and len(command)==4 and type(command[0])is int and 0<=command[0]<len(old),'command')
    x=command[0];point=obs(command[1:])
    validate(max(map(abs,point))<=16,'range')
    j=act['slot'];target=act['destination'][j]
    def conflict(slot,q):
        return any(all(abs(v-w)<.9*width for v,w in zip(z,q))for i,z in enumerate(old)if i!=slot)
    r=delta(point,target)/width;v=act['valid'];bad=conflict(x,point)
    q=Counter(n=1,valid=int(v),source=int(v and x==j),target=int(v and r<=1),
        joint=int(v and x==j and r<=1),half=int(v and x==j and r<=.5),collision=int(bad),
        gold_conflict=int(v and conflict(j,target)),clear=int(v and x==j and r<=1 and not bad))
    return q,((delta(old[x],old[j])/width,r)if v else None)
def replay(env,guesses):
    if not env['complete']:
        validate(guesses==[],'incomplete chain')
        return Counter(incomplete=1),Counter()
    seq=env['actions'];n=len(seq);s=env['side']
    validate(type(guesses)is list and len(guesses)==n and n>0,'chain')
    b=env['initial'].copy();hits=collisions=0;d=Counter()
    for act,v in zip(seq,guesses):
        counts,_=vote(v,b,act,s);hits+=counts['joint'];collisions+=counts['collision']
        d['still']+=delta(b[v[0]],v[1:])<=1e-10
        d['axis_095']+=any(h!=v[0]and all(abs(a-q)<.95*s for a,q in zip(pt,v[1:]))for h,pt in enumerate(b))
        b[v[0]]=tuple(v[1:])
        err=max(delta(u,z)/s for u,z in zip(b,act['destination']))
        d['aligned_after']+=err<=1
        d['clear']+=counts['clear']
        d['invalid_steps']+=not act['valid']
        d['no_line_of_sight_assessment']+=1
    gap=[delta(q,v)/s for q,v in zip(b,env['terminal'])]
    d['worlds']=1
    d['every_step_clear']=int(d['clear']==n)
    d['every_board_matches']=int(d['aligned_after']==n)
    d['final_only']=int(max(gap)<=1 and hits<n)
    d['all_steps_but_terminal_miss']=int(hits==n and max(gap)>1)
    return Counter(worlds=1,actions=n,source_target=hits,all_steps=int(hits==n),final_all=int(max(gap)<=1),
          objects=len(gap),object_hits=sum(v<=1 for v in gap),sum_object_l2=sum(gap),collision=collisions),d
def sign(positive,negative,both,deltas):
    # Distinct implementation: a Laurent polynomial of signed changes, not subset sums.
    net=sum(deltas)
    validate(net==positive-negative,'delta')
    states={0:1}
    for d in (v for v in deltas if v):
        nxt=defaultdict(int)
        for k,v in states.items():nxt[k+d]+=v;nxt[k-d]+=v
        states=nxt
    denominator=sum(states.values());validate(denominator==2**sum(v!=0 for v in deltas),'outcomes')
    p=sum(v for k,v in states.items()if abs(k)>=abs(net))/denominator
    return dict(won=positive,lost=negative,both=both,delta=net,worlds=len(deltas),positive=sum(i>0 for i in deltas),
                negative=sum(i<0 for i in deltas),equal=deltas.count(0),sign_p=p)
METRIC='source target joint half clear'.split()
def scoring(worlds,predictions,pairs):
    statistics={};details={};roll={};comparisons={}
    for arm,guesses in predictions.items():
        validate(type(guesses)is list and len(worlds)==len(guesses),'number of worlds')
        counters=defaultdict(Counter);errors=defaultdict(list);ch=Counter();extra=Counter()
        outcomes=[];actions=[];ac=[];macro=[];chain=[]
        for env,obj in zip(worlds,guesses):
            validate(type(obj)is dict and set(obj)=={'independent','chain'},'format')
            cmd=obj['independent']
            validate(type(cmd)is list and len(cmd)==sum(z['repetitions']for z in env['actions']),'trial count')
            chain_stats,other=replay(env,obj['chain']);ch.update(chain_stats);extra.update(other)
            chain.append(chain_stats)
            j=0;hits=[];action=[]
            for act in env['actions']:
                tot=0
                tags=('all',env['group'],env['style'],'secondary'if act['secondary']else'primary',
                      'unambiguous'if act['valid']else'no_unique')
                for _ in range(act['repetitions']):
                    counts,err=vote(cmd[j],act['previous'],act,env['side']);j+=1
                    hits.append(tuple(counts[k]for k in METRIC));tot+=counts['joint']
                    for tag in tags:
                        counters[tag].update(counts)
                        if err is not None:errors[tag].append(err)
                action.append(tot/act['repetitions'])
            if hits:
                macro.append(sum(u[2]for u in hits)/len(hits));ac.extend(action)
            outcomes.append(hits)
        stats={}
        for label,x in counters.items():
            entry=dict(x)
            for i,name in enumerate(('source_l2','target_l2')):
                err=[r[i]for r in errors[label]]
                entry[name]=[fsum(err)/len(err),median(err)]if err else None
            stats[label]=entry
        details[arm]=outcomes
        statistics[arm]=dict(independent=stats,replay=dict(ch))
        roll[arm]=dict(extra=extra,world_macro_joint=fsum(macro)/len(macro),action_macro_joint=fsum(ac)/len(ac),
               world_macro_final_l2=fsum(r['sum_object_l2']/r['objects']for r in chain if r['worlds'])/ch['worlds']if ch['worlds']else None)
    for q in pairs:
        a,b=q.split('/')
        validate(a!=b and q not in comparisons,'pairs')
        comparison={}
        for j,k in enumerate(METRIC):
            won=lost=both=0;deltas=[]
            for x,y in zip(details[a],details[b],strict=True):
                net=0
                for u,v in zip(x,y,strict=True):
                    net+=u[j]-v[j];won+=u[j]>v[j];lost+=u[j]<v[j];both+=u[j]*v[j]
                deltas.append(net)
            comparison[k]=sign(won,lost,both,deltas)
        comparisons[q]=comparison
    return dict(results=statistics,comparisons=comparisons),roll
def compare(x,y,counts=None):
    if counts is None:counts=Counter()
    if isinstance(x,dict):
        validate(set(x)==set(y),'fields')
        for k in x:compare(x[k],y[k],counts)
    elif isinstance(x,list):
        for a,b in zip(x,y,strict=True):compare(a,b,counts)
    elif type(x)is float:
        validate(isclose(x,y,rel_tol=2e-13,abs_tol=2e-13),'numeric')
        counts['floats']+=1;counts['different_last_bit']+=x!=y
    else:
        validate(x==y,'mismatch');counts['exact']+=1
    return counts
