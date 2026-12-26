"""Finite comparison policies. The scripted tutor uses explicit semantic priors."""
from functools import lru_cache
from collections import Counter
from frontier import fit,collect,lift,env_step
from solver import merge
from proof import History
from exhaust import positions


def plan(d,rows,fast):
    ids = range(4)
    def has(a):
        return [j for j in ids if a in rows[j]]
    def script(*pairs):
        return tuple(dict(pairs).get(j,()) for j in ids)
    if d=='blocks':
        pick = has('pick-up')
        deep = [j for j in has('unstack') if rows[j]['unstack']==3]
        p,r,s,u = 'pick-up','put-down','stack','unstack'
        if fast:
            for i in deep:
                for j in pick:
                    if i!=j:
                        return script((i,(u,s)),(j,(p,r)))
            if deep:
                return script((0,(u,s)),(1,(u,r,p)))
            if has(u):
                i = has(u)[0]
                return script((i,(p,s,u)),((i+1)%4,(p,r)))
            return script((0,(p,s,p,s,u)),(1,(p,r)))
        if deep:
            return script((deep[0],(u,r,p,s)))
        if has(u):
            return script((has(u)[0],(p,s,u,r)))
        return script((0,(p,s,p,s,u,r)))
    if d=='ferry':
        b,s,r = 'board','sail','debark'
        ready = has(b)
        if fast and len(ready)>1:
            return script((ready[0],(b,s)),(ready[1],(b,r)))
        if ready:
            return script((ready[0],(b,s,r)))
        if fast:
            return script((0,(s,b,s)),(1,(s,b,r)))
        return script((0,(s,b,s,r)))
    if d=='gripper':
        return script((0,('pick','drop')),(1,('move',))) if fast else script((0,('pick','drop','move')))
    assert d=='miconic'
    if not has('board'):
        return script((0,('up','board','down','depart')))
    j = has('board')[0]
    if fast:
        return script((j,('board','up','depart')),((j+1)%4,('up','down')))
    return script((j,('board','up','depart','down')))


def action(s,prev,keys,name,t,semantic,counts):
    choices = list(positions(prev,s,keys,name,t==0))
    if semantic and name in ('up','down'):
        riders = [f[1] for f in s if f[0]=='boarded']
        dest = {p:x for tag,p,x in (f for f in s if len(f)==3) if tag=='destin'}
        if riders:
            goals = {dest[p] for p in riders}
        else:
            goals = {x for tag,p,x in (f for f in s if len(f)==3)
                     if tag=='origin' and ('above',dest[p],x) in s}
        for k in choices:
            if keys[k][1][1] in goals:
                return k
    return min(choices,key=lambda i:counts[keys[i]]) if counts is not None else choices[0]


def generic(keys,s,h,cap):
    size = {}
    for a,args in keys:
        size[a] = min(size.get(a,7),len(lift(s,args)))
    def priority(a):
        return (h.count[a]>0,min(0,size[a]-cap.get(a,0)),h.pairs[h.last[0],a],h.count[a],a)
    chosen = min(size,key=priority)
    cap[chosen] = min(cap.get(chosen,7),size[chosen])
    h.observe(0,chosen)
    return chosen


def controller(w):
    @lru_cache(None)
    def walk(j,sequence,n):
        prev = s = w.start[j]
        history,cap,trace = History(),{},[]
        counts = Counter() if sequence=='active' else None
        for t in range(n):
            legal = w.legal(j,s)
            keys = list(legal)
            if isinstance(sequence,str):
                name = generic(keys,s,history,cap)
            elif t<len(sequence):
                name = sequence[t]
            else:
                name = keys[0][0]
            k = action(s,prev,keys,name,t,isinstance(sequence,tuple),counts)
            key = keys[k]
            if counts is not None:
                counts[key] += 1
            end = env_step(legal[key],s)
            trace.append((key,s,end))
            prev,s = s,end
        return trace
    return walk


def models(w,walk):
    @lru_cache(None)
    def packet(j,seq,n):
        return collect(walk(j,seq,n))

    @lru_cache(None)
    def good(schedule):
        return fit(merge([packet(*slot) for slot in schedule]))==w.target
    return good
