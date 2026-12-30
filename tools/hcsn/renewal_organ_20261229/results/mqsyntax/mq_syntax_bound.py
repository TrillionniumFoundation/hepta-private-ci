"""Anonymous-fiber diagnostic. Reference targets enter grade() only."""
from collections import defaultdict,Counter
from mq_orbit_single import OPEN,terminal,classify,check

VIEWS=('score','weights','relations')

def bundle(features,images,detail):
    # A singleton endpoint ID is an opaque comparable token. All other
    # candidate images retain only their non-answer type, not their values.
    col=defaultdict(list)
    non=[]
    for q,x in features.items():
        attr=(x[0],) if detail=='score' else x if detail=='weights' else (x,q[1])
        y=terminal(images[q])
        if y is None:non.append((attr,classify(images[q])))
        else:col[y].append(attr)
    role={y:tuple(sorted(items)) for y,items in col.items()}
    blocks=Counter(role.values())
    unique={y:k for y,k in role.items() if blocks[k]==1}
    return (tuple(sorted(role.values())),tuple(sorted(non))),role,unique

def budget_curve(history):
    # For each fiber a repair to a different visible block loses every
    # previously correct decision in that fiber, or costs zero.
    total=sum(c*n for (c,g),n in history.items())
    best=[0]*(total+1)
    for (c,g),n in history.items():
        for _ in range(n):
            for j in reversed(range(c,total+1)):
                best[j]=max(best[j],best[j-c]+g)
    return best

def grade(study):
    # Rows are (opaque observation key, ID->role, ID->unique role, old guess,
    #            endpoint reference, frozen decisions). No policy is learned.
    obs=defaultdict(list);t=Counter()
    for key,role,unique,p,y,outputs in study:
        action=None if p is None else unique[p]
        target=unique.get(y)
        obs[key].append((action,target,p,y))
        group='old_none' if p is None else 'old_right' if p==y else 'old_wrong'
        state='absent' if y not in role else 'symmetric' if target is None else 'visible'
        t[group+'_'+state]+=1
        t['rows']+=1
    hist=Counter()
    for items in obs.values():
        reps={a for a,_,_,_ in items}
        check(len(reps)==1,'legacy policy must be a function of each view')
        a,=reps
        visible=Counter(y for _,y,_,_ in items if y is not None)
        win=max(visible.values(),default=0)
        ok=sum(x==y for _,_,x,y in items)
        wrong=len(items)-ok if a is not None else 0
        gain=max((n for key,n in visible.items() if key!=a),default=0)
        check(ok==visible.get(a,0),'old role')
        t['fibers']+=1
        t['unshared_fibers']+=len(items)==1
        t['any_policy_upper']+=win
        t['zero_error_answer_upper']+=len(items) if win==len(items) else 0
        t['old_correct']+=ok
        t['old_wrong']+=wrong
        if a is None:t['can_fill_old_none']+=win
        else:
            if gain:hist[ok,gain]+=1
            if ok:t['visible_wrong_blocked_by_preservation']+=sum(visible.values())-ok
            else:t['visible_wrong_blocked_by_competing_targets']+=sum(visible.values())-gain
    curve=budget_curve(hist)
    t['max_fix_without_loss']=curve[0]
    t['max_fix_with_unrestricted_loss']=curve[-1]
    t['min_loss_to_fix_max']=curve.index(curve[-1])
    t['preserve_upper']=t['old_correct']+t['can_fill_old_none']+curve[0]
    t['minimum_rejections_at_zero_empirical_error']=t['rows']-t['zero_error_answer_upper']
    check(t['any_policy_upper']==t['old_correct']+t['can_fill_old_none']+
          max(v-c for c,v in enumerate(curve)),'frontier')
    check(t['old_wrong_visible']==curve[0]+t['visible_wrong_blocked_by_preservation']+
          t['visible_wrong_blocked_by_competing_targets'],'decomposition')
    return dict(counts=dict(t),cost_gain_histogram=sorted([c,g,n] for (c,g),n in hist.items()),
                fix_curve=curve)
