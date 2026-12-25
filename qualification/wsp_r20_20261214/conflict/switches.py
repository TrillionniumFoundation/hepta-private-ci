"""Historical feasibility witnesses. No new fitting, no use for live control."""
from groups import *
from typing import NamedTuple


class Rule(NamedTuple):
    first: int
    second: int
    toggle: int = -1

    def signs(self):
        left=np.full(4,self.first)
        right=np.full(4,self.second)
        if self.toggle>=0:
            if self.toggle<4:
                left[self.toggle]*=-1
            else:
                right[self.toggle-3]*=-1
        return left,right


def rescore(model, x, rule, two, one, return_moves=False):
    table=fr.evaluate_features(x,model)
    live=set(x.idx)
    s0,s1=rule.signs()
    chosen=np.zeros((len(x.dates),4,12),'i1')
    for h in range(len(x.dates)):
        for v,(lag,fee) in enumerate(zip(LAGS,FEES)):
            initial=None
            for j in range(4):
                k=h*4+j
                if k not in live:
                    continue
                if initial is None:
                    mean,d=table[k,128]
                    sign=s0[j]
                    b=two
                else:
                    i,paid=initial
                    if not np.isfinite(paid):
                        break
                    region=(4-paid if paid>=0 else -4-paid)/G**(j-i)
                    segment=table[k,:129] if paid>=0 else table[k,129:]
                    mean,d=[np.interp(region,GRID,w) for w in segment.T]
                    sign=s1[j]
                    b=one
                if d==0 or mean+abs(d)+b<=0:
                    continue
                move=int(sign*np.sign(d))
                chosen[h,j,v]=move
                if initial is not None:
                    break
                gross,c=x.pay[k,lag]
                initial=(j,move*gross-c-fee)
    score=totals(x,chosen[None])[0].sum(0)
    check((score[:,3]==0).all() and score[:,:2].min()>1.e-10,'infeasible replay')
    if return_moves:
        return chosen
    return dict(trades=int(abs(chosen[:,:,5]).sum()),worst_cash=float(score[:,0].min()),
                worst_hour_utility=float(score[:,1].min()))


def witness(model,p,assignment,rect):
    two,one=representative(rect)
    return dict(offsets=[two,one],rule_by_clock={n[-1]:list(rule) for n,rule in assignment.items()},
                verification={n:rescore(model,p[n],r,two,one) for n,r in assignment.items()})


def current(model,p,rr):
    names=['N'+k for k in CLOCKS]
    # Exhaust all 4^5 assignments. Each extra branch permits one separate
    # first/second orientation. Cost counts negative signs retained/reversed.
    counts=0
    best=None
    for policy in product(rr,repeat=len(names)):
        feasible=intersect(*(rr[rule][n] for n,rule in zip(names,policy)))
        if not feasible:
            continue
        counts+=1
        key=(sum(r.first!=r.second for r in policy),
             sum((r.first==1)+(r.second==1) for r in policy),len(set(policy)))
        if best is None or key<best[0]:
            best=key,dict(zip(names,policy)),feasible[0]
    return dict(assignments=4**5, feasible=counts,
                minimum_clocks_with_split=best[0][0],
                witness=witness(model,p,best[1],best[2]))


def run(archive,ticks):
    model,p,_=load(archive,ticks)
    ob={k:observe(x,model) for k,x in p.items()}
    options={n:[] for n in CLOCKS}
    base={}
    for a,b in SPLIT.values():
        rule=Rule(a,b)
        base[rule]={k:cells(tables(z,*rule.signs()))[0] for k,z in ob.items()}
        for key in CLOCKS:
            common=intersect(*(rect for name,rect in base[rule].items() if name[1]==key))
            options[key].extend((rule,r) for r in common)
    new=current(model,p,base)
    initial={k:len(v) for k,v in options.items()}
    check([k for k,v in initial.items() if not v]==['Y'])
    successful=[]
    for a,b in SPLIT.values():
        for toggle in range(7):
            rule=Rule(a,b,toggle)
            combos=[(-np.inf,np.inf,-np.inf,np.inf)]
            for k in ('NY','CY','FY'):
                zones=cells(tables(ob[k],*rule.signs()))[0]
                combos=intersect(combos,zones)
                if not combos:
                    break
            if combos:
                successful.append(list(rule))
            options['Y'].extend((rule,r) for r in combos)
    sets=masks({key:[r for rule,r in rr] for key,rr in options.items()},CLOCKS)
    named={mask:('clock_fixed',value) for mask,value in sets.items()}
    covered=covers(named,CLOCKS)
    record=[]
    for mask,(_,point) in covered:
        rules={}
        joint=[]
        for i,name in enumerate(CLOCKS):
            if mask&(1<<i):
                for rule,r in options[name]:
                    if r[0]<point[0]<=r[1] and r[2]<point[1]<=r[3]:
                        rules.update({panel:rule for panel in p if panel.endswith(name)})
                        joint.append([r])
                        break
                else:
                    raise ValueError('missed bound')
        test=intersect(*joint)
        check(bool(test))
        record.append(witness(model,p,rules,test[0]))
    check(set(k for v in record for k in v['verification'])==set(p))
    return dict(new_day=new,all_periods=dict(initial_regions=initial,
                y_toggle_trials=28,y_success=successful,
                min_offset_pairs_with_y_toggle=len(covered),
                cover_stats=describe(named,CLOCKS),checked_settings=record))


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),indent=1,allow_nan=False))
