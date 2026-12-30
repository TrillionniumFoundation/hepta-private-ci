"""Exact small synthetic checks for the two-stage column-shift upper bound.

No model inputs, general numerical QP, or real candidate construction.
"""
from fractions import Fraction
import hashlib
import json
from pathlib import Path

F = Fraction


def transpose(a):
    return [list(row) for row in zip(*a)]


def dot(a, b):
    if len(a) != len(b):
        raise ValueError('dot shape')
    return sum((x*y for x, y in zip(a, b)), F(0))


def mm(a, b):
    return [[dot(row, col) for col in transpose(b)] for row in a]


def mv(a, b):
    return [dot(row, b) for row in a]


def norm2(a):
    return sum((x*x for row in a for x in row), F(0))


def solve(a, b):
    n = len(b)
    rows = [list(row)+[value] for row, value in zip(a, b)]
    if len(a) != n or any(len(row) != n for row in a):
        raise ValueError('square system required')
    for k in range(n):
        p = next((i for i in range(k, n) if rows[i][k]), None)
        if p is None:
            raise ValueError('singular system')
        rows[k], rows[p] = rows[p], rows[k]
        v = rows[k][k]
        rows[k] = [x/v for x in rows[k]]
        for i in range(n):
            if i != k:
                v = rows[i][k]
                rows[i] = [x-v*y for x, y in zip(rows[i], rows[k])]
    x = [row[-1] for row in rows]
    if mv(a, x) != b:
        raise ArithmeticError('exact equation failed')
    return x


def construct(h, k, z0, w, groups, target, c, tau):
    n, m = len(h), len(w)
    if tau < 0:
        raise ValueError('nonnegative floor required')
    s = dot(w, w)
    if not s:
        raise ValueError('nonzero selected head required')
    ident = [[F(int(i == j)) for j in range(n)] for i in range(n)]
    if mm(h, k) != ident:
        raise ValueError('exact right inverse required')
    if len(groups) != n or any(sum(row) != 1 or any(x not in (0, 1) for x in row) for row in groups):
        raise ValueError('one group per row required')
    if any(sum(col) == 0 for col in transpose(groups)):
        raise ValueError('nonempty groups required')
    r = [target[i]-c[i]-dot(z0[i], w) for i in range(n)]
    b = mm(k, groups)
    gamma = solve(mm(transpose(b), b), [-x for x in mv(transpose(b), mv(k, r))])
    sg = mv(groups, gamma)
    rstar = [a+b for a, b in zip(r, sg)]
    y0 = [[z0[i][j]+rstar[i]*w[j]/s for j in range(m)] for i in range(n)]
    shift = [max(F(0), tau-min(row[j] for row in y0)) for j in range(m)]
    y = [[y0[i][j]+shift[j] for j in range(m)] for i in range(n)]
    final_gamma = [v+dot(w, shift) for v in gamma]
    d = [[y[i][j]-z0[i][j] for j in range(m)] for i in range(n)]
    kr = mv(k, rstar)
    k1 = mv(k, [F(1)]*n)
    return {'y0': y0, 'y': y, 'rstar': rstar, 'gamma': gamma, 'final_gamma': final_gamma,
            'shift': shift, 'squared_norm': norm2(mm(k, d)),
            'unconstrained_squared_norm': dot(kr, kr)/s,
            'shift_squared_norm': dot(k1, k1)*dot(shift, shift),
            'normal_residual': mv(transpose(b), kr),
            'cross_term': 2*dot(kr, k1)*dot(w, shift)/s}


def checks():
    e = F(1, 2)
    h = [[F(1), e, F(1), F(0)], [F(1), e, F(-1), F(0)],
         [F(1), -e, F(0), F(1)], [F(1), -e, F(0), F(-1)]]
    k = [[F(1, 4)]*4, [1/(4*e), 1/(4*e), -1/(4*e), -1/(4*e)],
         [F(1, 2), F(-1, 2), F(0), F(0)], [F(0), F(0), F(1, 2), F(-1, 2)]]
    s = [[F(1), F(0)], [F(1), F(0)], [F(0), F(1)], [F(0), F(1)]]
    z0 = [[F(0), F(0)] for _ in range(4)]
    w = [F(1), F(-1)]
    t, c, tau = [F(16), F(-16), F(4), F(-4)], [F(0)]*4, F(6)
    a = construct(h, k, z0, w, s, t, c, tau)
    out = {
        'gauge_normal_equation_exact': a['normal_residual'] == [F(0)]*2,
        'mixed_head_target_equalities': [dot(row, w) for row in a['y']] == [x+y for x,y in zip(t, mv(s, a['final_gamma']))],
        'activation_floor': all(x >= tau for row in a['y'] for x in row),
        'orthogonal_cross_term_zero': a['cross_term'] == 0,
        'squared_norm_decomposition': a['squared_norm'] == a['unconstrained_squared_norm']+a['shift_squared_norm'],
        'unconstrained_lower_bound': a['squared_norm'] >= a['unconstrained_squared_norm'],
    }
    for j in range(2):
        shifted = [row[:] for row in a['y']]
        for row in shifted:
            row[j] += 1
        out['fixed_y0_larger_shift_cost_'+str(j)] = norm2(mm(k, shifted)) > a['squared_norm']
    alternate = [[F(22), F(6)], [F(6), F(22)],
                 [F(52, 5), F(32, 5)], [F(32, 5), F(52, 5)]]
    alt_norm = norm2(mm(k, alternate))
    out['full_qp_nonoptimality_counterexample_feasible'] = all(v >= 6 for row in alternate for v in row) and [dot(row,w) for row in alternate] == t
    out['full_qp_nonoptimality_counterexample_lower_cost'] = alt_norm == F(2248, 5) < a['squared_norm'] == 528
    ident = [[F(int(i == j)) for j in range(4)] for i in range(4)]
    z = [[F(0)], [F(0)], [F(10)], [F(10)]]
    g = construct(ident, ident, z, [F(1)], s, [F(0)]*4, [F(0)]*4, F(6))
    joint_alternate = [[F(6)], [F(6)], [F(10)], [F(10)]]
    delta = [[u[0]-v[0]] for u,v in zip(joint_alternate,z)]
    out['joint_gauge_ansatz_counterexample_144_vs_72'] = g['gamma'] == [F(0),F(10)] and g['squared_norm'] == 144 and norm2(delta) == 72
    out['joint_alternate_remains_same_ansatz'] = joint_alternate == [[F(6)], [F(6)], [F(10)], [F(10)]] and mv(s,[F(6),F(10)]) == [row[0] for row in joint_alternate]
    direct, deleted_cross, cross = F(7)**2+F(6)**2, F(1)+2*F(6)**2, 2*F(6)
    out['nonorthogonal_gamma_missing_cross_85_vs_73'] = direct == 85 and deleted_cross == 73 and direct-deleted_cross == cross == 12
    neg = construct(h, k, [[F(0)] for _ in range(4)], [F(-2)], s, t, c, tau)
    out['negative_head_feasible'] = [F(-2)*row[0] for row in neg['y']] == [x+y for x,y in zip(t,mv(s,neg['final_gamma']))] and all(row[0]>=tau for row in neg['y'])
    stable = construct(h,k,[[F(8),F(8)] for _ in range(4)],w,s,[F(0)]*4,c,tau)
    out['already_feasible_no_shift_no_update'] = stable['shift']==[F(0),F(0)] and stable['squared_norm']==0
    tests = [
        ('zero_head_rejected', lambda: construct(h,k,z0,[F(0),F(0)],s,t,c,tau)),
        ('rank_deficient_operator_rejected', lambda: construct([[F(1)],[F(1)]],[[F(1,2),F(1,2)]],[[F(0)],[F(0)]],[F(1)],[[F(1)],[F(1)]],[F(1),F(0)],[F(0),F(0)],tau)),
        ('negative_floor_rejected',lambda: construct(h,k,z0,w,s,t,c,F(-1))),
    ]
    for name,fn in tests:
        try:
            fn()
        except ValueError:
            out[name]=True
        else:
            out[name]=False
    if not all(out.values()):
        raise AssertionError({k:v for k,v in out.items() if not v})
    return {'checks':out,'passed':sum(out.values()),'total':len(out),
            'exact_counterexamples':{'joint_gauge_fixed_first_stage':{'two_stage_squared_norm':'144','joint_ansatz_feasible_squared_norm':'72'},
                                    'general_floor_qp':{'two_stage_squared_norm':'528','other_feasible_squared_norm':'2248/5'},
                                    'nonorthogonal_approximate_gauge':{'actual_squared_norm':'85','omitted_cross_expression':'73','cross':'12'}},
            'scope':'Fixed Y0 common-column-shift optimality only; neither joint-gauge ansatz nor full floor QP optimality.',
            'real_inputs_read':0,'real_candidates_created':0,'numerical_qp_calls':0,
            'gelu_inverse_executed':False,'gelu_inverse_error_bound_source':'ACTIVATION_DOMAIN_TRANSPORT_ZH.md, section 5'}


if __name__=='__main__':
    p=Path(__file__).resolve()
    r={'schema':'hepta.common_column_shift.synthetic.v1','source_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),**checks()}
    f=p.with_name('common_column_shift_results.json')
    f.write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps({'result':str(f),'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'passed':r['passed'],'total':r['total']}))
