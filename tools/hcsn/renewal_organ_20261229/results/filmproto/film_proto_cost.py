"""Costed drop-in extension of the original nearest rule.
Reads the original context table once. Revisit only cells with a lower bound
no worse than the first available graph-supported challenger."""
from pathlib import Path
from collections import Counter
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_proto_joint import *


class Dictionary:
    def __init__(self,graph,paths):
        programs=sorted(set(paths));n=len(programs)
        self.index={p:i for i,p in enumerate(programs)}
        def pattern(x):
            word=0
            for i,p in enumerate(programs):
                if p[0] in graph[x] and respond(graph,x,p):word|=1<<i
            return word
        masks=[pattern(x) for x in range(len(graph))]
        table=sorted(set(masks));pos={m:i for i,m in enumerate(table)}
        self.programs=programs
        self.address=[pos[m] for m in masks]
        self.table=table
        bits=(len(table)-1).bit_length()
        # Fixed-width little-endian serialization, with no padding between entries.
        rows=encode_bits(table,n);ids=encode_bits(self.address,bits)
        check(unpack(rows,n,len(table))==table and unpack(ids,bits,len(masks))==self.address,
              'bit packing')
        self.weight=dict(profile_count=len(table),programs=n,index_bits=bits,
            ids_bytes=len(ids),table_bytes=len(rows),payload_bytes=len(rows)+len(ids),
            direct_bits=len(graph)*n,nonempty_cells=sum(m.bit_count() for m in masks))
    def __getitem__(self,key):
        x,p=key
        return bool(self.table[self.address[x]]>>self.index[p]&1)


def encode_bits(values,bits):
    out=bytearray();w=b=0
    for v in values:
        check(0<=v<(1<<bits),'bit field')
        w|=v<<b;b+=bits
        while b>=8:out.append(w&255);w>>=8;b-=8
    if b:out.append(w)
    return bytes(out)


def unpack(data,bits,n):
    out=[];b=w=i=0
    for _ in range(n):
        while b<bits:w|=data[i]<<b;b+=8;i+=1
        out.append(w&((1<<bits)-1));w>>=bits;b-=bits
    return out


def select(cand,context,domains,roles,profile,exceptions):
    """Input rows contain only active prototype columns.
    Return entity IDs, prototype positions and anonymous exact operation counts."""
    C=cand['score']+np.float32(1)/np.sqrt(cand['lengths'])
    heads=np.asarray([p[0] for p in roles])
    n,w,m=context.shape
    check(C.shape==(n,w) and len(roles)==m,'shape')
    legal={i:np.array([h in domains[i] for h in heads]) for i in set(cand['ids'].ravel())}
    ok=np.stack([[legal[x] for x in row] for row in cand['ids']])
    cells=np.where(ok,context,np.float32(1e4))
    winner=cells.argmin(axis=2)
    costs=C+np.float32(.5)*cells.min(axis=2)
    order=np.argsort(costs,axis=1,kind='stable')
    result=[];stats=Counter(total=n,baseline_context_cells=n*w*m,valid_context_cells=int(ok.sum()))
    for i in range(n):
        first=int(order[i,0]);j=winner[i,first];x=cand['ids'][i,first]
        check(ok[i,first,j],'no admissible challenge')
        initial=(x,j)
        output=initial
        stats['initial_profile_tests']+=1
        if not profile[x,roles[j]]:
            stats['exception_tests']+=1
            if (x,roles[j]) in exceptions:stats['exceptions']+=1
            else:
                stats['opened']+=1
                best=(np.inf,w)
                for a in order[i]:
                    if (costs[i,a],a)>=best or not ok[i,a,winner[i,a]]:break
                    stats['visited_entity_slots']+=1
                    u=cand['ids'][i,a];j=winner[i,a]
                    if a!=first:stats['further_slot_tests']+=1
                    feasible=a!=first and profile[u,roles[j]]
                    if not feasible:
                        stats['rescanned_entity_slots']+=1
                        stats['extra_context_cells']+=m
                        # For accounting every legal prototype is queried once.
                        ids=np.flatnonzero(ok[i,a])
                        use=[k for k in ids if profile[u,roles[k]]]
                        stats['extra_profile_tests']+=len(ids)
                        if not use:continue
                        j=use[int(context[i,a,use].argmin())]
                    candidate=(C[i,a]+np.float32(.5)*context[i,a,j],a)
                    if candidate<best:best=candidate;output=(u,j)
                if output!=initial:stats['overridden']+=1
        result.append(output)
    return (*np.asarray(result).T,stats)


def evaluate(book,utter,rules,dictionary,evidence):
    data=load(book,utter,rules,dictionary)
    sub,tmp,y,dom,g=data
    items=[p for row in Path(rules).read_text().splitlines() for p in row.split()[1:]]
    profile=Dictionary(g,items)
    check(profile.weight['nonempty_cells']==404055,'frozen graph')
    c,ctx=bind(evidence,'mixed')
    pack=reduce(c,ctx,dom,y)
    alt=apply_filter(c,ctx,dom,y,profile)
    prefixes=np.arange(len(sub))
    reports={}
    for tag,group in [('template5',grouped(tmp)),('entity5',grouped(sub)),('template',tmp),('entity',sub)]:
        cost=Counter();correct=Counter()
        for value in sorted(set(group)):
            held=prefixes[group==value];fitting=prefixes[group!=value]
            keep=set()
            for mask in panels(tmp[fitting]):
                keep.update(build_exceptions(pack,y,fitting,fitting,profile,permit=mask))
            # Exact original replay restricted to the fitting gallery.
            cand={k:v[held] for k,v in c.items()}
            d=ctx[held][:,:,fitting]
            ix=np.ones((len(held),len(fitting)),dtype=bool)
            which,local=np.unique(cand["ids"],return_inverse=True)
            small=cand|{"ids":local.reshape(cand["ids"].shape)}
            base,loc=nearest(small,d,[dom[t] for t in which],y[fitting],ix)
            ids=which[loc]
            full=decide_arms(pack,y,held,fitting)
            check(np.array_equal(ids,full[1]) and np.array_equal(fitting[base],full[0]),'nearest')
            ref=crossover(full,decide_arms(alt,y,held,fitting),profile,y,keep)
            x,p,t=select(cand,d,dom,y[fitting],profile,keep)
            check(np.array_equal(x,ref[1]) and np.array_equal(fitting[p],ref[0]),'exact shortcut')
            cost.update(t)
            ok=(ids==sub[held])&(y[fitting[base]]==y[held])
            better=(x==sub[held])&(y[fitting[p]]==y[held])
            check(np.all(better|~ok),'nonempty promise')
            maximum=np.any(sub[held,None]==cand['ids'],axis=1)&np.isin(y[held],y[fitting])
            check(np.all(maximum|~better),'address ceiling')
            correct.update(base=int(ok.sum()),rescued=int(better.sum()),reachable=int(maximum.sum()))
        reports[tag]=dict(cost=cost,correct=correct)
    keep=set()
    for flag in panels(tmp):
        keep.update(build_exceptions(pack,y,prefixes,prefixes,profile,permit=flag))
    payload=[49*int(i)+profile.index[p] for i,p in sorted(keep)]
    bits=(49*len(g)-1).bit_length()
    encoded=encode_bits(payload,bits)
    check(unpack(encoded,bits,len(keep))==payload,'exception table')
    return dict(splits=reports,memory=profile.weight,exceptions=len(keep),
        exception_bits=bits,exception_bytes=len(encoded))


if __name__=='__main__':
    print(json.dumps(evaluate(*sys.argv[1:]),indent=2,sort_keys=True))
