"""Exact finite-law checks for a proper harmonic terminal training profile.

Pure stdlib/Fraction; no neural model, sampled data, RNG or optimizer.  The
three-dimensional forward Dual reference differentiates enumerated laws;
separate score/Rao--Blackwell sums do not reuse its derivative expression.
"""

from dataclasses import dataclass
from fractions import Fraction as F
from itertools import product
import argparse
import hashlib
import json
from pathlib import Path


DIM = 3
ZERO = (F(0),) * DIM


@dataclass(frozen=True)
class Dual:
    v: F
    d: tuple = ZERO

    def __post_init__(self):
        object.__setattr__(self, "v", F(self.v))
        object.__setattr__(self, "d", tuple(F(x) for x in self.d))

    def __add__(self, other):
        other = lift(other)
        return Dual(self.v + other.v, tuple(a + b for a, b in zip(self.d, other.d)))

    __radd__ = __add__

    def __neg__(self):
        return Dual(-self.v, tuple(-x for x in self.d))

    def __sub__(self, other):
        return self + -lift(other)

    def __rsub__(self, other):
        return lift(other) + -self

    def __mul__(self, other):
        other = lift(other)
        return Dual(self.v * other.v, tuple(a * other.v + b * self.v for a, b in zip(self.d, other.d)))

    __rmul__ = __mul__

    def __truediv__(self, other):
        other = lift(other)
        return Dual(self.v / other.v, tuple((a * other.v - b * self.v) / other.v**2 for a, b in zip(self.d, other.d)))

    def __rtruediv__(self, other):
        return lift(other) / self

    def __pow__(self, n):
        if type(n) is not int or n < 0:
            raise ValueError("Only nonnegative integer powers in this reference")
        result = Dual(1)
        for _ in range(n):
            result *= self
        return result


def lift(x):
    return x if isinstance(x, Dual) else Dual(x)


def variable(value, direction=0):
    return Dual(value, tuple(F(i == direction) for i in range(DIM)))


def plain(x):
    return lift(x).v


def derivative(x):
    return lift(x).d


def encode(x):
    if isinstance(x, Dual):
        return {"value": str(x.v), "gradient": [str(v) for v in x.d]}
    if isinstance(x, F):
        return str(x)
    if isinstance(x, dict):
        return {k: encode(v) for k, v in x.items()}
    if isinstance(x, (tuple, list)):
        return [encode(v) for v in x]
    return x


def delta(i, j):
    return F(i == j)


def moment(P, Q, kernel, transform=lambda s: s):
    return sum(P[t] * Q[i] * Q[j] * transform(kernel(i, t) + kernel(j, t) - kernel(i, j))
               for t, i, j in product(range(len(P)), repeat=3))


def bilinear(P, Q, kernel):
    return sum(p * q * kernel(i, j) for i, p in enumerate(P) for j, q in enumerate(Q))


def simplex(n, denominator):
    if n == 1:
        return [(F(1),)]
    return [tuple(F(x, denominator) for x in xs) + (F(denominator - sum(xs), denominator),)
            for xs in product(range(denominator + 1), repeat=n - 1) if sum(xs) <= denominator]


def counterexamples():
    p, q = F(3, 4), variable(F(3, 4))
    single = lambda x: 8 / (7 - 2 * x)
    assert single(p) == F(16, 11) and single(F(1)) == F(8, 5)
    P = (F(1, 2), F(1, 3), F(1, 6))
    Q = (F(67, 146), F(47, 146), F(32, 146))
    R = lambda z: F(1, 2) + sum(x*x for x in z)/2 - sum(p*x+p*x*x for p, x in zip(P, z))/3
    for z in (P, Q):
        assert moment(P, z, delta, lambda s: 1/(2+s)) == R(z)
    hessian = tuple(1 - 2*p/3 for p in P)
    kkt = tuple(a*x-p/3 for a, x, p in zip(hessian, Q, P))
    assert len(set(kkt)) == 1 and min(hessian) > 0 and Q != P
    assert R(P)-R(Q) == F(29, 15768)
    fixed_target = lambda x: 3 * (p/(x*x-2*x+3)+(1-p)/(x*x+2))
    J = fixed_target(q)
    assert J.v == F(624, 451) and J.d[0] == F(18944, 203401)
    assert fixed_target(F(4, 5))-J.v == F(211, 61336)
    global_q = moment((p, 1-p), (q, 1-q), delta, lambda s: (5-s)/6)
    assert derivative(global_q) == ZERO
    collapsed = 2*(p*q+(1-p)*(1-q))-1
    assert derivative(collapsed)[0] == 1
    return {"single_payoff": {"H_P": single(p), "H_mode": single(F(1))},
        "shifted_pair": {"P": P, "unique_Q_star": Q, "R_P": R(P), "R_star": R(Q),
            "H_P": 1/R(P), "H_star": 1/R(Q), "hessian": hessian, "kkt": kkt},
        "target_outside_reciprocal": {"J_at_P": J, "J_at_four_fifths": fixed_target(F(4, 5)),
            "improvement": fixed_target(F(4, 5))-J.v, "correct_global_q": global_q},
        "reusing_one_output_as_both_pair_members": {"score_at_P": collapsed,
            "nonzero_derivative_at_P": derivative(collapsed)[0]}}


def proper_identity_grid():
    checks, unique_checks = 0, 0
    for n in (2, 3):
        grid = simplex(n, 6)
        for offdiag in (F(0), F(1, 4)):
            kernel = lambda i, j: offdiag + (1-offdiag)*delta(i, j)
            for P, Q in product(grid, repeat=2):
                es = moment(P, Q, kernel)
                cp = bilinear(P, P, kernel)
                mmd = cp + bilinear(Q, Q, kernel)-2*bilinear(P, Q, kernel)
                q = moment(P, Q, kernel, lambda s: (5-s)/6)
                assert es == cp-mmd and q == (5-cp+mmd)/6
                assert F(2, 3) <= q <= 1 and mmd >= 0
                assert (mmd == 0) == (P == Q)
                assert 1/q <= 6/(5-cp)
                checks += 1
                unique_checks += (P == Q)
    P, Q = (F(1, 2), 0, 0, F(1, 2)), (0, F(1, 2), F(1, 2), 0)
    marginal = lambda i, j: (delta(i//2, j//2)+delta(i%2, j%2))/2
    discrepancy = lambda k: bilinear(P, P, k)+bilinear(Q, Q, k)-2*bilinear(P, Q, k)
    assert discrepancy(marginal) == 0 and discrepancy(delta) == 1
    return {"exact_P_Q_kernel_checks": checks, "unique_diagonal_optima": unique_checks,
        "sum_of_marginal_kernels_misses_joint_law": {"marginal_MMD2": discrepancy(marginal),
            "joint_delta_MMD2": discrepancy(delta)}}


def whole_pair_gradient():
    a, b, shared = variable(F(2, 5), 0), variable(F(1, 4), 1), variable(0, 2)
    Q = (a+shared/4, b-shared/4, 1-a-b)
    P = (F(1, 2), F(1, 3), F(1, 6))
    target = (F(-1, 2), F(1, 4), F(3, 4))
    positions = tuple(x+shared*(i+1)/10 for i, x in enumerate(target))
    k = lambda x, y: (1+x*y)/2
    exact, full, centered, missing_second = Dual(0), [F(0)]*DIM, [F(0)]*DIM, [F(0)]*DIM
    for t, i, j in product(range(3), repeat=3):
        ai, aj, pair = k(positions[i], target[t]), k(positions[j], target[t]), k(positions[i], positions[j])
        S = ai+aj-pair
        mass = P[t]*Q[i]*Q[j]
        exact += mass*S
        for d in range(DIM):
            li, lj = Q[i].d[d]/Q[i].v, Q[j].d[d]/Q[j].v
            full[d] += mass.v*(S.d[d]+S.v*(li+lj))
            centered[d] += mass.v*(S.d[d]+(ai-pair).v*li+(aj-pair).v*lj)
            missing_second[d] += mass.v*(S.d[d]+(ai-pair).v*li)
    assert tuple(full) == tuple(centered) == exact.d
    assert tuple(missing_second) != exact.d
    return {"forward_Dual": exact, "whole_payoff_times_two_scores": full,
        "own_particle_excluded_baselines": centered, "missing_second_trajectory_score": missing_second,
        "note": "shared direction changes both output law and smooth payoff; finite algebra, not native-Hepta qualification"}


def text_rb_gradient():
    a, b, shared = variable(F(2, 5), 0), variable(F(1, 3), 1), variable(0, 2)
    core = (a+shared/3, 1-a-shared/3)
    text = ((b+shared/4, 1-b-shared/4), (b+F(1, 6)-shared/5, 1-b-F(1, 6)+shared/5))
    Q = tuple(core[i]*text[i][j] for i, j in product(range(2), repeat=2))
    P = (F(1, 2), F(1, 4), F(1, 6), F(1, 12))
    exact = moment(P, Q, delta, lambda s: (5-s)/6)
    rb_value, rb_gradient, omit_text = F(0), [F(0)]*DIM, [F(0)]*DIM
    for t, i, j in product(range(4), range(2), range(2)):
        C = sum(text[i][u]*text[j][v]*(5-delta(2*i+u,t)-delta(2*j+v,t)+delta(2*i+u,2*j+v))/6
                for u, v in product(range(2), repeat=2))
        mass = P[t]*core[i]*core[j]
        rb_value += mass.v*C.v
        for d in range(DIM):
            core_score = core[i].d[d]/core[i].v+core[j].d[d]/core[j].v
            rb_gradient[d] += mass.v*(C.d[d]+C.v*core_score)
            omit_text[d] += mass.v*C.v*core_score
    assert rb_value == exact.v and tuple(rb_gradient) == exact.d
    assert tuple(omit_text) != exact.d and omit_text[1] == 0 and exact.d[1] != 0
    return {"full_joint_enumeration": exact, "RB_value": rb_value,
        "RB_direct_plus_both_core_scores": rb_gradient, "omitted_text_direct": omit_text,
        "conditional_factorization_only": True}


def fixed_k_and_data_independence():
    q, p = variable(F(3, 4)), F(3, 4)
    q_t = tuple(moment(tuple(F(j==t) for j in range(2)), (q,1-q), delta, lambda s:(5-s)/6) for t in range(2))
    q_global = p*q_t[0]+(1-p)*q_t[1]
    records = []
    for K in (0, 1, 2, 12):
        primitive = lambda z: sum((1-z)**n for n in range(K+2))
        T = lambda z: sum((n+1)*(1-z)**n for n in range(K+1))
        global_value = primitive(q_global)
        target_conditioned = p*primitive(q_t[0])+(1-p)*primitive(q_t[1])
        assert global_value.d[0] == 0
        assert (target_conditioned.d[0] == 0) == (K == 0)
        for value in (F(2,3), F(3,4), F(5,6), F(1)):
            z = variable(value)
            assert derivative(primitive(z))[0] == -plain(T(z))
            relative_tail = 1-value*value*plain(T(z))
            assert relative_tail == (1-value)**(K+1)*(1+(K+1)*value)
            if K == 12:
                assert relative_tail <= F(29, 3**14)
        records.append({"K":K, "global":global_value, "same_target_A_D":target_conditioned})
    return {"fixed_K_population_checks": records, "K12_coefficient_relative_tail": F(29,3**14),
        "K12_value_relative_gap": F(1,3**14), "K12_value_absolute_gap": F(1,2*3**13),
        "same_target_independent_generation_streams_do_not_restore_global_target": True}


def matched_graph_budget_baseline():
    p, q = F(3, 4), variable(F(2, 5))
    target = (p,1-p)
    Q = (q,1-q)
    exact = moment(target, Q, delta)
    checks = []
    for K, active in ((4,2),(8,2)):
        derivative_sum = F(0)
        for t in range(2):
            for ys in product(range(2), repeat=K):
                mass = target[t]
                for y in ys:
                    mass *= Q[y].v
                for i in range(active):
                    alpha = F(2,K)*(delta(ys[i],t)-sum(delta(ys[i],ys[j]) for j in range(K) if j!=i)/(K-1))
                    derivative_sum += mass*F(K,active)*alpha*Q[ys[i]].d[0]/Q[ys[i]].v
        assert derivative_sum == exact.d[0]
        checks.append({"particles":K,"active_graphs":active,"partial_gradient_multiplier":F(K,active),
            "enumerated_target_particle_outcomes":2*(2**K),"gradient":derivative_sum})
    return {"full_proper_score":exact,"partial_graph_U_statistic":checks,
        "four_cases_K8_active2_matches_D4_pair_plus_N12_forward_and_graph_counts":True,
        "wall_time_and_kernel_algebra_cost_not_declared_equal":True}


def run():
    result = {"profile":"hepta.proper-harmonic-terminal.exact-reference.v1",
        "status":"passed", "neural_calls":0,"random_draws":0,"optimizer_updates":0,
        "TRAIN_or_DEV_or_TEST_opened":False,
        "counterexamples":counterexamples(), "proper_grid":proper_identity_grid(),
        "whole_pair_gradient":whole_pair_gradient(), "text_RB":text_rb_gradient(),
        "fixed_K":fixed_k_and_data_independence(), "matched_budget_baseline":matched_graph_budget_baseline()}
    result["source_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    return encode(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output)
    result = run()
    with output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps({"status":"passed","output":str(output),"sha256":hashlib.sha256(output.read_bytes()).hexdigest()}))
