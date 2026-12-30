"""Count possible edit sites and old route intersections symbolically."""
from math import factorial, comb, prod
from collections import Counter
from itertools import permutations
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_history_residual import from_witness
from film_history_witness import build,require


def multiplicity(xs):
    return prod(factorial(v) for v in Counter(xs).values())


def test(form,ad,layer,final,mode):
    q=layer.witness.path
    raw,seq,role=ad.keys(form)
    if raw in layer.witness.protected:return 'protected'
    if layer.candidate(form,mode)!=q:return 'excluded'
    route=final.get(seq)
    if not route and any(x in 'ADWGYLTRV' for x in role[1]):
        route=final.get(role)
    require(layer.gate(form,{q[0]},None,mode)==q and
            layer.gate(form,set(),None,mode)==None,'head filter')
    if route:
        require(layer.gate(form,{q[0]},route,mode)==route,'preserve nonempty')
        return 'already_agree' if route==q else 'already_oppose'
    return 'no_active_layer'


def audit(folder,train,pairs):
    w,cohort,model,hist,snap=build(folder,train,pairs,True)
    from film_roles import SYN
    import film_adapt as ad
    final=snap[-1]
    layer=from_witness(w,cohort)
    ordered=layer.ordered
    n=len(ordered)
    seq=w.key[1];roles=layer.roles[1];r=len(roles)
    def kept(x):
        return x in SYN and SYN[x] not in ('K','Q','F')
    keep=[x for x in ordered if kept(x)]
    blank=[x for x in ordered if not kept(x)]
    require(len(keep)==r,'role alphabet')
    total=factorial(n)//multiplicity(ordered)
    per_syn=multiplicity(seq)//multiplicity(ordered)
    per_role=(comb(n,r)*factorial(n-r)*multiplicity(roles))//(
        multiplicity(blank)*multiplicity(keep))
    require(total==(factorial(r)//multiplicity(roles))*per_role,'partition')
    # Full-role observations are partitioned into normalized-string cylinders.
    # If a coarser active label exists, every active descendant agrees.
    def match(a,b):
        return tuple(sorted(a))==tuple(sorted(b))
    def category(p):
        return 'already_agree' if p==w.path else 'already_oppose'
    def visible(k):
        return any(x in 'ADWGYLTRV' for x in k[1])
    def symbolic(mode):
        wide=mode=='bag'
        count=Counter(protected=0,already_agree=0,already_oppose=0,
                      no_active_layer=total if wide else per_role)
        def add(p,weight):
            if p:
                count[category(p)]+=weight
                count['no_active_layer']-=weight
        rolemap={k:v for k,v in final.items() if k[0]==2 and visible(k)
                 and match(k[1],roles) and (wide or k[1]==roles)}
        for p in rolemap.values():add(p,per_role)
        for k,v in final.items():
            if k[0]!=1 or not match(k[1],seq):continue
            role=(2,tuple(x for x in k[1] if x in SYN.values() and x not in ('K','Q','F')))
            if not wide and role[1]!=roles:continue
            if role in rolemap:
                require(rolemap[role]==v,'nested')
            else:add(v,per_syn)
        for k in w.protected:
            if tuple(sorted(k[1]))!=layer.bag:continue
            _,s,g=ad.keys(' '.join(k[1]))
            if not wide and g[1]!=roles:continue
            p=final.get(s) or rolemap.get(g)
            count[category(p) if p else 'no_active_layer']-=1
            count['protected']+=1
        require(min(count.values())>=0,'nonnegative partition')
        return count
    formal={'bag':symbolic('bag'),'role_preserving':symbolic('role_preserving')}
    for mode in ['bag','role_preserving','adjacent']:
        for k in w.protected:
            require(layer.candidate(' '.join(k[1]),mode)==None,'no protected key')
    adj={ordered[:i]+(ordered[i+1],ordered[i])+ordered[i+2:]
         for i in range(n-1) if ordered[i]!=ordered[i+1]}
    formal['adjacent']=Counter(test(' '.join(x),ad,layer,final,'adjacent') for x in adj)
    complete_check=factorial(n)<=200000
    if complete_check:
        words=set(permutations(ordered))
        require(len(words)==total,'permutation support')
        for mode in ['bag','role_preserving']:
            states=Counter(test(' '.join(x),ad,layer,final,mode) for x in words
                  if mode=='bag' or ad.keys(' '.join(x))[2]==layer.roles)
            require(states==formal[mode],'explicit enumeration')
    return dict(scope='symbolic capacity only, not utility',
        parameters=dict(tokens=n,roles=r,raw_bag_size=total,
                        raw_bag_per_normalized=per_syn,raw_bag_per_role=per_role),
        complete_permutation_check=complete_check,protected_types=len(w.protected),
        formal=formal)


if __name__=='__main__':
    print(json.dumps(audit(*sys.argv[1:]),sort_keys=True,indent=2))
