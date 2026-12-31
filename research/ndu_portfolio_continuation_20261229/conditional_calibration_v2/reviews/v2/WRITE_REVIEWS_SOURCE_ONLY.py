"""Hash supplied proof sources and serialize a completed independent paper review."""
import difflib
import hashlib
import json
from pathlib import Path

WORK = Path('/workspace/scratch/ca8ebade3ce1')
V1 = WORK / 'root_persistent/conditional_calibration_source_v1'
V2 = WORK / 'root_persistent/conditional_calibration_source_v2'
OUT1 = WORK / 'general_persistent/conditional_calibration_source_review_v1'
OUT2 = Path(__file__).resolve().parent
FREEZES = [(V1 / 'SOURCE_FREEZE_V1.json', '4b47cf25464a1d6a92fc8cd3858fda59de435902772f24a0185002f6cbf9aac1'),
           (V2 / 'SOURCE_FREEZE_V2.json', 'e2c3fe0b263a92586764958feb759151fc80bfde6be786eb6f13596c38bf93d4')]


def pin(path):
    data = path.read_bytes()
    return {'path': str(path), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def write(path, data):
    with path.open('x') as stream:
        stream.write(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
    return pin(path)


sources, frozen_rows = {}, 0
for path, expected in FREEZES:
    actual = pin(path)
    if actual['sha256'] != expected:
        raise ValueError('frozen proof manifest changed')
    sources[str(path)] = actual
    for row in json.loads(path.read_bytes())['files']:
        actual = pin(Path(row['path']))
        if any(actual[key] != row[key] for key in ('bytes', 'sha256')):
            raise ValueError('basis or paper changed: ' + row['path'])
        sources[row['path']] = actual
        frozen_rows += 1
old_name = 'CONDITIONAL_CALIBRATION_V1_ZH.md'
new_name = 'CONDITIONAL_CALIBRATION_V2_ZH.md'
old = (V1 / old_name).read_text()
new = (V2 / new_name).read_text()
patch = ''.join(difflib.unified_diff(old.splitlines(True), new.splitlines(True),
                                   fromfile=old_name, tofile=new_name)).encode()
if patch != (V2 / 'REVISION_V2.patch').read_bytes():
    raise ValueError('independently regenerated exact delta differs')
zero = {'candidate_imports': 0, 'candidate_calls': 0, 'probability_optimizations': 0,
        'numerical_roots': 0, 'sampling_runs': 0, 'model_calls': 0, 'native_calls': 0,
        'training_updates': 0, 'provider_calls': 0}

checks = [
 ('M01', 'Fixed operator and clock', 'PASS',
  'Equation (1) uses the supplied one-step unscaled moment operator, fixed preference and parent fee. It does not reinterpret the existing eight generation slots plus setup or a different small-step risk family.'),
 ('M02', 'Global inverse and contraction', 'PASS',
  "h'(u)=1+rho+lambda*tanh(u) is at least 1+rho-lambda>1 for every real u. Thus h is onto, strictly increasing, and its inverse is C-Lipschitz. Projection on [-M,0] is increasing and nonexpansive."),
 ('M03', 'Closed-box coordinate order', 'PASS',
  'For fixed p, the derivative of Phi with respect to v_j is p_j[1-beta(v_j-mu)/sqrt(1+Var)]. The condition beta*M<=1 and v in [-M,0]^K makes every derivative nonnegative; their sum is one. Convex-segment integration gives the sup-norm Lipschitz constant one.'),
 ('M04', 'Mean and variance TV constants', 'PASS',
  'For a function with range length A, the expectation difference is at most A*TV, with TV=half L1. Mean uses A=M. Variance is min over c in [-M,0] of E(v-c)^2; comparing at the other mean and reversing the roles gives M^2*TV, without an extra factor two.'),
 ('M05', 'One-step conditional-model error', 'PASS',
  'The square-root derivative on [0,infinity) is at most 1/2. Add the fixed-value probability error, deterministic fee difference and child-value perturbation, then apply inverse and projection. This gives exactly C*(sup child error+K_M*TV+fee error). Both child arrays and compared leaf estimates must satisfy the same box contract.'),
 ('M06', 'Predictable visits and fixed conditional law', 'PASS_WITH_CLARIFICATION_C01',
  'The visit identity must be predictable for an analysis filtration containing the past actual outcome variables. Equation (3), not membership in a fitted encoder cell, supplies the homogeneous conditional Bernoulli mean. A controller cannot read missing labels merely because they occur in the analysis filtration.'),
 ('M07', 'Conditional Bernoulli exponential moment', 'PASS',
  'The centered log moment-generating function has value and derivative zero at zero. Its second derivative is a tilted Bernoulli variance at most 1/4, for either sign of eta. Integrating twice yields eta^2/8; no inter-visit independence is required beyond (3).'),
 ('M08', 'Selected-visit supermartingale', 'PASS',
  'At a nonselected step the exponential factor is one; at a selected step the conditional exponential expectation is at most one. Therefore exp(eta*S-eta^2*N/8) is a nonnegative supermartingale for the full analysis history.'),
 ('M09', 'Possibly unattained nth visit', 'PASS',
  'Stop first at min(tau_n,T). On the event tau_n is finite, the stopped variables eventually equal Z_tau_n. Nonnegativity and Fatou give E[Z_tau_n*1(tau_n<infinity)]<=1. No assumption that every context is visited forever is needed.'),
 ('M10', 'Two tails and exact union allocation', 'PASS',
  'On S_tau_n/n>x, eta=4*x gives exponent at least 2*n*x^2; eta=-4*x gives the other tail. The resulting 2*exp(-2*n*x^2), multiplied by at most 2^K subsets, is delta/[m*n*(n+1)] at the stated b_i(n). The series over n sums to one and the finite context sum gives delta.'),
 ('M11', 'Radius clipping and zero visits', 'PASS_WITH_CLARIFICATION_C02',
  'When b>=1, TV<=1 is deterministic, so clipping to one is valid. The uncertainty set at zero visits is the full simplex. The point-center path also needs H_i,0 defined, rather than only U_i,0.'),
 ('M12', 'Arbitrary missingness without denominator deletion', 'PASS',
  'The true complete empirical histogram belongs to o/n+(r/n)*simplex even if missingness depends on the hidden outcome. Keeping every actually defined visit in n is essential. Unknown occurrence of a trial or undefined physical outcome is outside this result.'),
 ('M13', 'Compact uncertainty set', 'PASS',
  'H is a nonempty compact convex image of the simplex. U is the projection of the compact convex set of pairs (q,z) with q in simplex, z in H and half-L1 distance at most epsilon. It is nonempty and contains the true p on the common event.'),
 ('M14', 'Data-selected completion center', 'PASS',
  'Any two completions in H are separated by TV at most r/n. The triangle inequality gives min(1,epsilon+r/n) for every completion center at once, so selecting the center after the data causes no additional event selection.'),
 ('M15', 'Attained robust backups', 'PASS_IN_FINITE_NONEMPTY_ACTION_SCOPE',
  'Finite nonempty legal action sets and compact U, together with continuity of B in q, give both extrema. These are mathematical exact extrema; the existing P256 point solver does not implement their probability-set optimization.'),
 ('M16', 'One complete feasible lower policy', 'PASS',
  'Choose at every history a maximizing lower action and continue the same rule at all observable successors. By backward induction, coordinate monotonicity and p in U give V^pi_L>=L. The lower bound is for this one feedback policy, not a combination of policies after observing their values.'),
 ('M17', 'Optimal upper and gap', 'PASS',
  'The true value of every action is no greater than its upper uncertainty backup. Maximizing over the same legal actions gives V*<=U. All compared values lie in [-M,0], hence regret<=U-L<=M.'),
 ('M18', 'Repeated-context relaxation', 'PASS_WITH_SCOPE',
  'Allowing distinct extrema at different histories sharing the same real p enlarges the uncertainty choices. Containment remains valid but this recursion is not asserted to solve an exactly coupled robust parameter problem.'),
 ('M19', 'Same-data policy selection', 'PASS',
  'The event is simultaneous for all fixed contexts and reached counts. Subsequent choices of complete feedback policies, stopping point and completion centers do not require fresh events. Altering the context, outcome alphabet or actual probability law does require a new justification.'),
 ('M20', 'Layerwise point-model error on a general tree', 'BLOCKED_R1_IN_V1',
  'V1 section 5 admits arbitrary finite-depth trees, then equation (13) discounts a uniform leaf error H times. An early leaf need not pass through those extra inverse layers. The declared equal-horizon basis does not justify silently padding a general tree.'),
 ('M21', 'Two model errors plus a selected-policy gap', 'CONDITIONAL_ON_VALID_NODE_ERROR',
  'Inserting the estimated optimum and the value of the same estimated selected policy gives two uniform model errors plus its verified solve gap. The algebra is valid, but V1 cannot use its incorrect general-tree E_k to supply those errors.'),
 ('M22', 'Adaptive version freezing', 'PASS_WITH_SCOPE',
  'Condition on the version-start history, freeze the definitions and use future visits satisfying that version of (3). Applying the theorem conditionally and summing a predetermined summable delta_nu gives simultaneous version coverage; re-labeling or re-binning old records is not this argument.'),
 ('M23', 'Strict-update comparison and full costs', 'PASS_WITH_SCOPE',
  'L_new-U_old-E_new-E_old>0 compares actual complete policies only when both numerical intervals, errors, target task, information timing and complete fee model align. Paired records are allowed; independence of the two confidence events is not needed. Unknown failed or host costs cannot be replaced by zero.'),
 ('M24', 'Same terminal table, different information time', 'PASS',
  'If Y is observed before choosing between (0,-1) and (-1,0), the selected payoff is always zero. Without Y, either pure action or an independent mixture has the fair {0,-1} law. Its Phi is strictly negative, and finite identical inverse/projection layers preserve strict separation from zero.'),
 ('M25', 'Actual B07 identification boundary', 'PASS_SCOPE_ONLY',
  'A fixed 1/30 finite-population weighting does not establish the conditional repeated-visit assumption. Related profile runs and 450 derived plans are not independent capture counts or an identified history/action kernel. Missing state, opportunity counts, fees and version coverage remain unknown.'),
 ('M26', 'Numerical and statistical claims separated', 'PASS_SCOPE_ONLY',
  'A proof of a confidence event does not itself produce observed counts, outward numerical extrema, an executed policy or a learned critic. The review performs none of those operations; the bibliography is not independently audited here because the proof used is self-contained.')
]
counterexample = {
    'type': 'exact paper counterexample, no numerical execution',
    'profile': {'M': '1', 'rho': '1', 'lambda': '0', 'beta': '0', 'C': '1/2'},
    'tree': 'Root A is a direct terminal; root B goes through one internal deterministic node to a terminal. All fees are zero and all successor alphabets are singletons.',
    'A_true_terminal': '-1/4', 'A_estimated_terminal': '-1/8',
    'B_both_terminals': '-1', 'max_depth': 2, 'uniform_terminal_error': '1/8',
    'A_true_root': '-1/8', 'A_estimated_root': '-1/16', 'B_both_root': '-1/4',
    'both_optima_select': 'A', 'exact_optimal_value_difference': '1/16 = 16/256',
    'radius_condition': 'Use fixed sufficiently large visit counts so the specified radius of every singleton context is at most 1/64; b_i(n) tends to zero, so such finite counts exist. No sample was generated.',
    'old_layer_bound': ['E_2=1/8', 'E_1<=1/2*(1/8+1/64)=9/128',
                        'E_0<=1/2*(9/128+1/64)=11/256'],
    'contradiction': '11/256 < 16/256',
    'minimal_fix': 'Use leaf-specific node errors on general trees, or explicitly restrict the layer formula to every leaf at the same depth.'
}
findings = [
    {'id': 'R1', 'severity': 'BLOCKING_FOR_V1_GENERAL_POINT_MODEL_CLAIM',
     'location': 'section 5, V1 lines 155-167, equations (13)-(14)',
     'issue': 'Uniform maximum depth is insufficient for multiplying every terminal error by that many contractions.',
     'paper_counterexample': counterexample,
     'unaffected': 'The arbitrary-tree robust lower/upper proof (11)-(12) does not use the defective layerwise error.'},
    {'id': 'C01', 'severity': 'ASSUMPTION_CLARIFICATION', 'location': 'V1 line 33, equation (3)',
     'issue': 'Complete empirical missing labels must be adapted for the proof; distinguish the complete analysis filtration from the controller-observed filtration.',
     'required_scope': 'Equation (3) holds conditionally on the full analysis past; the actual policy only sees its observed subfiltration.'},
    {'id': 'C02', 'severity': 'ZERO_VISIT_DEFINITION', 'location': 'V1 line 99 and point-center interface',
     'issue': 'U_i,0 was defined, while the optional estimator later selects a center from H_i with no H_i,0 definition.',
     'required_definition': 'Set H_i,0=U_i,0=the complete finite simplex, with point radius one.'}
]
OUT1.mkdir(exist_ok=False)
review1 = {
    'schema': 'hepta.conditional-calibration-independent-math-review.v1',
    'status': 'BLOCKED_V1_POINT_MODEL_SCOPE', 'author': 'general_ndu_solver',
    'source_only': True, 'independent_of_paper_author': True,
    'record_timing': 'Finalized after the author made V2 available; this record judges immutable V1 and does not relabel V1 as passing.',
    'paper': pin(V1 / old_name), 'freeze': pin(V1 / 'SOURCE_FREEZE_V1.json'),
    'manual_check_count': len(checks),
    'checks': [{'id': a, 'subject': b, 'status': c, 'verification': d} for a, b, c, d in checks],
    'findings': findings, 'execution': zero,
    'read_scope': {'full_read': ['V1 main paper 234 lines', 'V2 main paper 246 lines',
        'MODEL_ERROR_AND_SOLVER_V1_ZH.md 88 lines', 'V2 exact delta and revision note',
        'ROOT encoder-control acceptance metadata'],
        'targeted_excerpts': ['encoder-control theorem: sufficient state, action feasibility, uniform error and same-table lifting'],
        'identity_only_for_this_review': ['encoder-control peer JSON', 'B07 transition design basis']},
    'remaining_actual_unknowns': ['real homogeneous conditional kernels', 'actual missing-trial counts',
        'uniform natural encoder error', 'complete host/failure price', 'numerical probability-set extrema']
}
pin1 = write(OUT1 / 'INDEPENDENT_MATH_REVIEW_V1.json', review1)

delta_checks = [
 ('D01', 'Exact immutable input identity', 'All six V1 frozen rows and ten V2 frozen rows match their declared original bytes. The supplied 63-line difference is regenerated byte-for-byte with difflib; no paper or basis is modified.'),
 ('D02', 'Full versus observed filtration', 'V2 explicitly makes F contain past actual outcomes even when their labels are missing, O a subfiltration used by the controller, and I O-measurable. This supplies the adaptation needed by the full-empirical martingale proof without granting hidden labels to the policy.'),
 ('D03', 'No-data completion center', 'H_i,0 and U_i,0 are both the complete simplex; the radius remains one. There is no zero denominator evaluation or falsely informative zero-sample estimate.'),
 ('D04', 'General-tree leaf initialization', 'Each early leaf now has E(h)=min(M,e(h)). Both exact and estimated leaf inputs must satisfy the common [-M,0] contract; capping by M then preserves validity. No extra artificial backup is inserted.'),
 ('D05', 'General-tree internal induction', 'For each common legal action, equation (2) bounds the child-vector perturbation by max_y E(hy), then adds that action-context TV radius and fee error. Taking the maximum over actions bounds both any fixed shared feedback and the two optimal values. Closed-box diameter permits the outer min with M.'),
 ('D06', 'Equal-depth formula retained only as a special case', 'When every leaf lies exactly at H, the layer supremum of nodewise errors is no greater than the revised E_k. A mere maximum depth is no longer claimed sufficient.'),
 ('D07', 'Transferred regret uses the right node', 'Equation (14) now uses E(h) for a general tree and only permits E_k on equal-depth trees. Inserting the estimated optimum and the same feasible selected policy gives 2E(h)+solve_gap, capped by M.'),
 ('D08', 'Counterexample and original status preserved', 'The exact unequal-depth example and 1/16 versus 11/256 inequality are recorded in the revision note. V1 is unchanged and remains BLOCKED in its recorded scope; V2 does not claim an earlier execution failure.'),
 ('D09', 'No statistical or execution scope expansion', 'The adaptive-visit concentration constants, arbitrary-missingness completion, robust complete-policy bound and version/WSP requirements are unchanged. Unknown calibration, prices and physical authority remain unknown; no numerical or actual B07 guarantee is added.')
]
after = {path: pin(Path(path)) for path in sources}
if after != sources:
    raise ValueError('proof inputs changed during review serialization')
review2 = {
    'schema': 'hepta.conditional-calibration-independent-delta-review.v2',
    'status': 'PASS_SOURCE_WITH_DECLARED_MATHEMATICAL_SCOPE',
    'author': 'general_ndu_solver', 'source_only': True, 'independent_of_paper_author': True,
    'original_v1_review': pin1, 'original_v1_status_remains': 'BLOCKED_V1_POINT_MODEL_SCOPE',
    'paper': pin(V2 / new_name), 'freeze': pin(V2 / 'SOURCE_FREEZE_V2.json'),
    'exact_delta': pin(V2 / 'REVISION_V2.patch'), 'exact_delta_regenerated_equal': True,
    'manual_delta_check_count': len(delta_checks),
    'checks': [{'id': a, 'subject': b, 'status': 'PASS', 'verification': c} for a, b, c in delta_checks],
    'closed_findings': ['R1', 'C01', 'C02'], 'remaining_blockers_in_reviewed_mathematics': [],
    'necessary_scope': ['A nonempty finite closed value box and nonempty finite legal action sets.',
        'The same observable history, legal actions, preference and fee timing for compared models.',
        'Both exact and estimated child and terminal values obey the common box contract.',
        'The fixed-version conditional-law hypothesis holds for the complete analysis history.',
        'Numerical lower values correspond to the same complete actually feasible policy.',
        'Fee and terminal error bounds, if estimated, hold on a separately budgeted joint event.'],
    'frozen_rows_checked_each_pass': frozen_rows, 'unique_identity_files_each_pass': len(sources),
    'all_sources_before_after_equal': True, 'source_identities': list(sources.values()),
    'execution': zero, 'actual_conditional_model_identified': False,
    'probability_set_solver_implemented_by_this_review': False, 'authority': 'DENY_ALL',
    'external_bibliography_verification': 'not performed; the reviewed concentration argument is self-contained'
}
pin2 = write(OUT2 / 'DELTA_REVIEW_V2.json', review2)
for directory, record in [(OUT1, pin1), (OUT2, pin2)]:
    write(directory / 'REVIEW_MANIFEST_V1.json', {
        'schema': 'hepta.math-review-manifest.v1', 'review': record,
        'author_script': pin(Path(__file__).resolve()), 'execution': zero})
print(json.dumps({'v1': pin1, 'v2': pin2, 'source_identity_files': len(sources),
                  'frozen_rows_each_pass': frozen_rows, 'all_before_after_same': True}))
