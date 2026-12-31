"""Exact global scalar bounds after minimizing every feasible kappa coordinate.

Pure Fraction arithmetic. No files, arrays, model, or weight construction.
frozen_scalar.py is a byte-identical, separately qualified legacy kernel.
"""
from fractions import Fraction as F
import frozen_scalar as old

ZERO,ONE,TWO=F(0),F(1),F(2)


def _problem(gram,w,columns,c,counts):
    p=old._Problem(gram,w,columns,c,counts)
    if p.g[2][2]>ZERO:
        expanded=[]
        for wj,lines in zip(p.w,p.columns):
            counts['energy_lines_attempted']+=1
            if len(lines)>=old.MAX_LINES:
                raise old.LimitError('energy line would exceed 43 explicit lines')
            a=p.arith
            line=(a.div(a.sub(ZERO,a.mul(wj,p.g[0][2])),p.g[2][2]),
                  a.div(a.sub(ZERO,a.mul(wj,p.g[1][2])),p.g[2][2]))
            expanded.append(lines+(line,))
            counts['energy_lines_completed']+=1
        p.columns=tuple(expanded)
    elif p.g[0][2]!=ZERO or p.g[1][2]!=ZERO:
        raise ArithmeticError('PSD zero-v cross invariant failed')
    counts['expanded_explicit_lines']=sum(map(len,p.columns))
    return p


def _pieces(p,umin):
    a,counts=p.arith,p.counts
    active,events=p.pieces(umin)
    sums=[ZERO]*5
    for wj,line in zip(p.w,active):
        sums=[a.add(x,y) for x,y in zip(sums,p.terms(wj,line))]
    pieces=[];left=umin
    for right in sorted(events)+[ONE]:
        counts['piece_builds_attempted']+=1
        abc=p.coefficients(sums)
        pieces.append((left,right,abc))
        counts['piece_builds_completed']+=1
        for j,previous,new in events.get(right,()):
            counts['jump_checks_attempted']+=1
            kval=a.add(previous[0],a.mul(previous[1],right))
            if kval!=a.add(new[0],a.mul(new[1],right)):
                raise ArithmeticError('envelope continuity failed')
            factor=a.add(a.mul(p.w[j],a.add(p.g[0][2],a.mul(right,p.g[1][2]))),
                         a.mul(p.g[2][2],kval))
            slope=a.sub(new[1],previous[1])
            if factor<ZERO or slope<=ZERO:
                raise ArithmeticError('eliminated-kappa derivative jump is not nonnegative')
            counts['jump_checks_completed']+=1
            counts['event_updates_attempted']+=1
            before,after=p.terms(p.w[j],previous),p.terms(p.w[j],new)
            sums=[a.add(x,a.sub(n,o)) for x,o,n in zip(sums,before,after)]
            counts['event_updates']+=1
        left=right
    return pieces


def _select(p,pieces):
    counts=p.counts;cache={}
    def right_derivative(i):
        counts['selection_queries']+=1
        if i in cache:
            counts['selection_cache_hits']+=1
            return cache[i]
        left,right,abc=pieces[i]
        value=p.derivative(abc,right)
        cache[i]=value
        counts['selection_unique_derivatives']+=1
        return value
    if right_derivative(len(pieces)-1)<=ZERO:
        return len(pieces)-1
    lo,hi=0,len(pieces)-1
    while lo<hi:
        counts['piece_search_iterations']+=1
        mid=(lo+hi)//2
        if right_derivative(mid)>=ZERO:hi=mid
        else:lo=mid+1
    return lo


def _solve(gram,w,columns,umin,c,counts):
    p=_problem(gram,w,columns,c,counts);a=p.arith
    f1=p.direct_value(ONE)
    if umin is None:
        q=a.div(f1,p.c)
        n=1+(-(-q.numerator//q.denominator))
        umin=a.div(ONE,a.add(ONE,a.check(F(n))))
        counts['automatic_truncations']=1
    else:
        umin=a.check(umin)
        if not ZERO<umin<=ONE:raise ValueError('domain must satisfy 0 < umin <= 1')
    outside=p.head(umin)
    pieces=_pieces(p,umin)
    index=_select(p,pieces)
    left,right,abc=pieces[index]
    low,upper,u,bracket=p.segment(abc,left,right)
    counts['segments_completed']+=1
    g=p.derivative(abc,u)
    displacement=a.div(a.sub(ZERO,g),a.mul(TWO,p.c))
    displacement=max(a.sub(umin,u),min(a.sub(ONE,u),displacement))
    support=a.total((upper,a.mul(g,displacement),a.mul(p.c,a.mul(displacement,displacement))))
    lower=max(ZERO,low,support)
    if lower>upper:raise ArithmeticError('global strong-convex value bound failed')
    gap=a.sub(upper,lower)
    return dict(schema='hepta.convex-joint-scalar.v1',
        status='rational_point_with_global_bounds_for_all_feasible_kappa',
        global_lower=lower,global_upper=upper,gap=gap,u=u,c=p.c,f_at_1=f1,
        selected_piece=dict(index=index,interval=(left,right),coefficients_ABC=abc,
                            root_bracket=bracket,local_lower=low,support_lower=support,
                            support_subgradient=g,support_displacement=displacement),
        squared_distance_to_unique_u_minimizer_upper=a.div(gap,p.c),
        domain=dict(u_min=umin,u_max=ONE,full_positive_domain_covered=outside>=f1,
                    outside_head_lower_at_u_min=outside),
        kappa_energy_independent=p.g[2][2]==ZERO,
        all_feasible_kappa=True,stored_weight_global_optimality=False,
        work=dict(counts),
        caps=dict(columns=old.MAX_COLUMNS,expanded_explicit_lines_per_column=old.MAX_LINES,
                  interior_breakpoints=old.MAX_BREAKPOINTS,fraction_bits=old.MAX_BITS,
                  bisections_in_only_selected_segment=old.BISECTIONS))


def solve(gram,w,columns,umin=None,*,c=None,trace=None):
    """Minimize over every feasible kappa; expand exact energy lines internally."""
    if trace is not None and (type(trace) is not dict or trace):
        raise ValueError('trace must be None or an empty ordinary dict')
    target={} if trace is None else trace
    counts=old._new_counts()
    counts.update(dict.fromkeys(('energy_lines_attempted','energy_lines_completed',
        'expanded_explicit_lines','piece_builds_attempted','piece_builds_completed',
        'jump_checks_attempted','jump_checks_completed','selection_queries',
        'selection_cache_hits','selection_unique_derivatives','piece_search_iterations',
        'automatic_truncations'),0))
    target.update(api='solve_joint_convex',status='running',completed=False,
                  error_type=None,error=None,work=counts)
    try:
        answer=_solve(gram,w,columns,umin,c,counts)
        target['completed']=True
        return answer
    except BaseException as exc:
        target.update(error_type=type(exc).__name__,error=str(exc))
        raise
    finally:
        target['status']='completed' if target['completed'] else 'failed'
