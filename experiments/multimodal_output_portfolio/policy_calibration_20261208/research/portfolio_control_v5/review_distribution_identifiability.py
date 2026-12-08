"""Independent exact peer: integer-powered log identities and binomial laws.

Does not import the author checker or any ML code. Integer-powered rational
products prove the log identities without factorizing integers or approximating logs.
"""

from fractions import Fraction as Q
import hashlib
import itertools
import json
import math
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[2]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def exact_log_zero(terms):
    terms = [(Q(weight), Q(base)) for weight, base in terms if weight]
    assert all(base > 0 for _, base in terms)
    denominator = math.lcm(*(weight.denominator for weight, _ in terms))
    product = Q(1)
    for weight, base in terms:
        exponent = weight * denominator
        assert exponent.denominator == 1
        product *= base ** exponent.numerator
    assert product == 1


def main():
    doc = ROOT / "research/portfolio_control_v5/FIXED_OBSERVER_DISTRIBUTION_IDENTIFIABILITY.zh-CN.md"
    authored = ROOT / "portfolio_math/NDU_DISTRIBUTION_IDENTIFIABILITY_EXACT_CHECK_V1.json"
    assert sha(doc) == "e80492e9e4d7c9b973e5a8f50a7cc7207b07c4f2e643e9ee8309873eba2b3fb3"
    assert sha(authored) == "f60b8bff539078e256eaf1fa0a997028ce1013112c2a559ddc6c39fc8e76e2a7"
    reference = json.loads(authored.read_bytes())
    truth = (Q(3,4), Q(1,4))
    payoffs = tuple(sum(truth[y] / (2 if z == y else 1) for y in range(2)) for z in range(2))
    assert payoffs == (Q(5,8), Q(7,8))
    reports = [Q(k,8) for k in range(9)]
    risks = {p: p*payoffs[0] + (1-p)*payoffs[1] for p in reports}
    assert min(risks, key=risks.get) == 1
    assert risks[truth[0]] == Q(11,16) and 1/risks[Q(1)] == Q(8,5) > Q(16,11)
    assert Q(1,4) + Q(3,4)/risks[truth[0]] == Q(59,44)
    assert Q(1,4) + Q(3,4)/risks[Q(1)] == Q(29,20)
    assert all(sum((p,1-p)[z] * Q(1,2) / (2 if y == z else 1) for z,y in itertools.product(range(2), repeat=2)) == Q(3,4) for p in reports)
    positive = [tuple(Q(n,8) for n in triple) for triple in itertools.product(range(1,8), repeat=3) if sum(triple) == 8]
    assert len(positive) == 21
    log_count = 0
    for p,q in itertools.product(positive, repeat=2):
        exact_log_zero([term for j in range(3) for term in ((-q[j],p[j]), (q[j],q[j]), (-q[j],q[j]/p[j]))])
        log_count += 1
    assert log_count == reference["proper_log_score"]["cross_entropy_entropy_KL_formal_log_identities"] == 441
    compressed_events = laws = represented_events = 0
    minimum, maximum = Q(999), Q(-999)
    for p,q in itertools.product(reports, repeat=2):
        expected_score = p*p + (1-p)*(1-p) - 2*(p*q + (1-p)*(1-q))
        optimum_score = -(q*q + (1-q)*(1-q))
        assert expected_score - optimum_score == 2*(p-q)**2
        assert (expected_score == optimum_score) == (p == q)
        for particles in (2,3):
            actual, mass = Q(0), Q(0)
            for zeros in range(particles+1):
                multiplicity = math.comb(particles, zeros)
                pmass = multiplicity * p**zeros * (1-p)**(particles-zeros)
                within = Q(zeros*(zeros-1)+(particles-zeros)*(particles-zeros-1), particles*(particles-1))
                for target, target_mass in ((0,q),(1,1-q)):
                    matching = zeros if target == 0 else particles-zeros
                    score = within-Q(2*matching,particles)
                    terminal = 1/(3+score)
                    assert Q(-2) <= score <= 1 and Q(1,4) <= terminal <= 1
                    actual += pmass*target_mass*score
                    mass += pmass*target_mass
                    compressed_events += 1
                    represented_events += multiplicity
                    minimum,maximum = min(minimum,score),max(maximum,score)
            assert mass == 1 and actual == expected_score
            laws += 1
    assert laws == reference["proper_kernel"]["independent_K_two_or_three_sampler_laws"] == 162
    assert represented_events == reference["proper_kernel"]["all_tuple_target_outcomes_including_zero_probability"] == 1944
    assert compressed_events == 1134 and [str(minimum),str(maximum)] == reference["proper_kernel"]["observed_sample_score_range"] == ["-1","1"]
    joint_difference = {state: (Q(1,2) if state[0] == state[1] else -Q(1,2)) for state in itertools.product((0,1), repeat=2)}
    for coordinate in (0,1):
        assert all(sum(v for state,v in joint_difference.items() if state[coordinate] == label) == 0 for label in (0,1))
    assert sum(v*v for v in joint_difference.values()) == 1
    prior = (Q(1,2),Q(1,3),Q(1,6))
    z = sum(prior[j]/2**j for j in range(3))
    optimum = tuple(prior[j]/2**j/z for j in range(3))
    assert z == Q(17,24) and optimum == (Q(12,17),Q(4,17),Q(1,17))
    all_reports = [tuple(Q(n,8) for n in triple) for triple in itertools.product(range(9), repeat=3) if sum(triple) == 8] + [optimum]
    for p in all_reports:
        terms = [(Q(1),z)]
        for j in range(3):
            if p[j]:
                terms += [(p[j]*j,Q(2)),(p[j],p[j]/prior[j]),(-p[j],p[j]/optimum[j])]
        exact_log_zero(terms)
    assert len(all_reports) == reference["KL_regularized_gibbs"]["grid_and_optimum_objective_gap_KL_identities"] == 46
    assert all(2**j * optimum[j]/prior[j] == 1/z for j in range(3))
    g = lambda x: x/(Q(3,4)+x/4)
    placement = (g(g(Q(2))),g(g(Q(1))+1),g(g(Q(1)))+1)
    assert placement == (Q(32,23),Q(8,5),Q(2))
    a,b = (Q(1,4),Q(1)),(Q(1,2),Q(1,2))
    assert sum(a)>sum(b) and sum(1/x for x in a)>sum(1/x for x in b)
    assert "torch" not in sys.modules
    result = {
        "schema": "hepta.distribution-identifiability-independent-root-review.v1",
        "status": "analytical_scope_and_all_declared_finite_witnesses_passed",
        "document_sha256": sha(doc), "author_receipt_sha256": sha(authored),
        "independent_methods": ["integer-powered rational products for logarithmic identities", "binomial count aggregation instead of ordered-particle enumeration", "marginal projections for additive-kernel counterexample"],
        "proper_log_identities": log_count, "proper_kernel_pairs": 81,
        "sampler_laws": laws, "compressed_count_target_events": compressed_events,
        "represented_ordered_particle_target_events": represented_events,
        "Gibbs_gap_identities": len(all_reports), "Gibbs_stationarity_coordinates": 3,
        "fixed_observer_mode_value": "8/5", "fixed_observer_truth_value": "16/11",
        "sampled_terminal_generic_bounds": ["1/4","1"],
        "manual_proof_review": [
            "Fixed payoff impossibility is restricted to a p-independent single-sample payoff with conditionally independent target and generated sample.",
            "Proper log construction requires actual reported probabilities and admissible support; it does not supply unavailable latent marginal likelihood.",
            "Finite joint-kernel strict positivity on zero-sum vectors identifies the joint distribution; marginal-only scores may miss dependencies.",
            "Positive bounded U-stat terminal construction is proper for the explicitly stated inverse-expectation layer, not arbitrary recursive placement.",
            "The Gibbs solution concerns a new forward-KL regularized inverse-risk objective on an unrestricted finite simplex.",
            "Backward monotonicity gives the specified regularized fixed-kernel policy optimum; it does not prove global joint neural training optimality.",
            "Action-path KL cancellation requires the same generator kernel and common information; output-law KL and proper fitting are separate claims.",
            "Finite anchor weight, changed outer input aggregation and shared-parameter restrictions need their own stated objective and feasibility proof.",
        ],
        "recursive_propriety_after_nonlinear_nesting": "requires_separate_conditions_under_active_analysis",
        "Torch_imports": 0, "neural_forward": 0, "autograd": 0, "optimizer_steps": 0,
        "scientific_source_changes": 0,
        "verifier_sha256": sha(Path(__file__)),
    }
    out = ROOT / "audit/NDU_DISTRIBUTION_IDENTIFIABILITY_ROOT_PEER_V1.json"
    out.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print(json.dumps({"path":str(out),"sha256":sha(out),**result}))


if __name__ == "__main__":
    main()
