"""Post-score diagnostic. Optimistic event-only ceilings, never used to select outputs."""
from pathlib import Path
import sys,json,collections,hashlib
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import pizza_machine as m,pizza_scope as q,pizza_dev as d,pizza_score as s
from pizza_cross import parse,need,sha


def atomic(row,text,target):
    """Return universal placeholder sequence, or None if any annotation splits a copy unit."""
    if row is None:return None
    if parse(target)[0]!=tuple(text.split()):return None
    pieces=iter(payload for _,payload in row if payload)
    skeleton=[]
    source=target.split()
    i=0
    while i<len(source):
        token=source[i]
        if token.startswith('(')or token==')':
            skeleton.append(token)
            i+=1
            continue
        piece=next(pieces,None)
        if not piece or tuple(source[i:i+len(piece)])!=piece:return None
        skeleton.append('')
        i+=len(piece)
    if next(pieces,None)is not None:return None
    return tuple(skeleton)


def roles(row,target):
    # In the frozen stack opcode language a typed leaf opens and closes around one payload.
    vocabulary=set(m.TAGS)-{''}
    valid=vocabulary|{'PIZZAORDER','DRINKORDER','ORDER','NOT','COMPLEX_TOPPING'}
    spans={}
    end=0
    for j,(_,v)in enumerate(row[:-1]):
        spans[end,end+len(v)]=j
        end+=len(v)
    labels=['']*len(row)
    for (name,left,right),copies in parse(target)[1].items():
        if name not in valid:return None
        if name in vocabulary:
            if (left,right)not in spans or copies!=1:return None
            i=spans[left,right]
            if labels[i]:return None
            labels[i]=name
    return tuple(labels)


def trie(rows,depth=0):
    # Unlimited controller memory, but an identical visible prefix must emit one common leaf role.
    parts=collections.defaultdict(lambda:collections.defaultdict(list))
    endings=collections.Counter()
    for events,leaf,shape in rows:
        if depth==len(events):endings[shape]+=1
        else:parts[events[depth]][leaf[depth]].append((events,leaf,shape))
    return max(endings.values(),default=0)+sum(max(trie(v,depth+1)for v in children.values())
                                             for children in parts.values())


def measured(text,targets,outputs,lex):
    limits=collections.defaultdict(collections.Counter)
    incompatible=0
    actual=0
    seen=set()
    immediate=[];reached={}
    for x,y,z in zip(text,targets,outputs,strict=True):
        events=m.lex(x,lex)
        t=atomic(events,x,y)
        match=z is not None and z.split()==y.split()
        if t is None:
            incompatible+=1
            need(not match,'impossible hit')
            continue
        actual+=int(match)
        key=tuple(e for e,p in events)
        limits[key][t]+=1
        if match:seen.add((key,t))
        leaf=roles(events,y)
        if leaf is None:
            need(not match,'unavailable leaf')
            continue
        immediate.append((key,leaf,t))
        if match:
            for j,z in enumerate(leaf):
                need(reached.setdefault(key[:j+1],z)==z,'noncausal leaf')
    need(len({k for k,v in seen})==len(seen),'observed control sees extra data')
    total=sum(max(t.values()) for t in limits.values())
    upper=trie(immediate)
    need(total>=upper>=actual,'ceiling')
    return dict(n=len(text),raw_exact=actual,atomic_incompatible=incompatible,compatible_groups=len(limits),
                conflicted_groups=sum(len(t)>1 for t in limits.values()),same_events_conflict=len(text)-incompatible-total,
                optimistic_event_only=total,headroom=total-actual,leaf_incompatible=len(text)-incompatible-len(immediate),
                conflicting_prefix_or_shape=len(immediate)-upper,online_leaf_ceiling=upper,online_headroom=upper-actual)


def run(split,seal):
    if split not in ('dev','test'):raise ValueError('split')
    manifest=(ROOT/('pizza_'+split+'_seal.json')).read_bytes()
    need(sha(manifest)==seal,'unsealed')
    result=json.loads((ROOT/('pizza_'+split+'_score.json')).read_bytes())
    need(result['seal']==seal,'unscored')
    outputs=s.projections(split,json.loads(manifest))
    x=d.src(split)
    y=s.labels(split)
    out={}
    for name,lex in [('hand',m.lexicon()),('catalog',m.lexicon(catalog=True)),('scopehand',q.lexicon(hand=True)),
                     ('scope',q.lexicon()),('updated',q.lexicon(learned=True))]:
        out[name]=measured(x,y,outputs[name],lex)
    return dict(split=split,seal=seal,measures=out)


if __name__=='__main__':
    z=run(sys.argv[1],sys.argv[2])
    b=s.stable(z)
    print(d.put('pizza_'+sys.argv[1]+'_ceiling.json',b,'--check'in sys.argv),z['measures'])
