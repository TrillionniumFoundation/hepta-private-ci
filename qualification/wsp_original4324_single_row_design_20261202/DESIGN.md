# Original4324 analytic single-row repair with one common Q bias

Status: DESIGN_ONLY. No candidate, partial neural evaluation, new value calculation, optimizer call or new world has been executed for this family. This is a proposed original-architecture weight edit, separate from the4373 appended-head experiment and the structural terminal-permutation program.

## 1. Problem and information boundary

The original85→48 tanh→4 readout has no exact unused Q column, unused all-head column, duplicate/sign-opposite affine pair, constant unit or exact canceling pair among its48 hidden units. Its output ranks3 and4 give abstract activation nullspaces, not a freely realizable change of basis through tanh. The completed static certificate therefore supplies no zero-cost hidden slot.

This proposal deliberately replaces one existing affine row and measures the resulting Q interference. The new row uses zero-based feature83, which the original encoder already computes: public43, filtered mass33, then9 bank entries. Bank7 is the deadline6 event with strict coordinate>0. It uses the current public schedule, fixed physical model and completed State observations. No future outcome, external posterior label, fresh512 state or new sensor is supplied to the candidate.

This raw mass event and the native normalized posterior are distinct quantities. NormalizedLaw::endpoint applies authenticated error and row-sum factors before intersecting with[0,1]. A raw feature sign is not automatically a certified normalized posterior sign. This proposal cannot claim better external financial calibration from an own-law repair.

The existing128 worlds/59256 decision states are disclosed development data. The future planning input is the complete source-bound terminal-permutation qualification trace, including actual current native H49, bank9, scores, State keys, all legal-action branches and independent normalized endpoint Bands. Historical08 lacks bank9. It must not be patched with a guessed bank7 or an old NumPy feature. If the new native baseline differs from08, keep that earlier parity failure; the new planning protocol must explicitly bind the current baseline rather than silently transferring earlier H/Farkas/value certificates.

## 2. Exact parameter family

Let a_j∈R85,b_j be the old body row; v∈R48,c the old Belief head; W_Q∈R3×48 and b_Q the old Q heads. For one j∈{0,…,47}, positive κ and common represented scalar β, define

a'_j=κ e83, b'_j=−κ/2;
v'=(4/κ)e_j, c'=+0;
b'_{Q,i}=RN64(b_{Q,i}+β).

All other47 body rows and biases, every Q output coefficient, all physical parameters, State/legal logic and the85→48→4 architecture remain unchanged. The candidate still uses the original4-head readout and original6-action decoder.

The primary proposed study fixes κ=2 and A=4/κ=2 before any new native outcome. Thus the inserted circuit is h'_j=tanh(2X83−1), Belief logit2h'_j. Among powers of two, κ=2 minimizes the isolated replacement circuit's squared parameter norm5κ²/4+16/κ²: the values atκ=1,2,4 are17.25,9,21, and the two tails are monotone away from this minimum. This is a scale choice for the canonical feature/output coordinates, not an invariant theorem about arbitrary network reparameterizations or a data-selected quality optimum. There is no κ/A grid and no second κ after failure.

At most138 stored words can change:86 in one affine body row,49 in the Belief head including bias, and3 Q biases. Actual changed-word count is measured from the full serialized4324 words, including signed-zero changes. Zero coefficients are explicitly positive zero. No tail, additional layer or new semantic decoder is introduced.

The original layout is W1[0,4080), b1[4080,4128), Q weights[4128,4272), Belief weights[4272,4320), Q biases[4320,4323), Belief bias4323.

## 3. Ideal circuit theorem and the actual floating program

For t=X83−1/2, the ideal positive terminal signal is

q(t)=tanh((2/κ)tanh(κt)).

For every finite real t and κ>0, q is odd, has the same strict sign as nonzero t, and |q(t)|≤2|t|. Its derivative at zero is2. In particular, replacing the learned head by this circuit does not create ideal raw confidence greater than the raw event margin. It does not prove calibration to the normalized law.

A useful quantitative bound is
0≤2|t|−|q(t)|≤(2κ²+8)|t|³/3.
It follows by integrating sech²(x)≥1−x² to obtain x−tanh(x)≤x³/3 and applying this twice. The bound is loose for large|t|; it is not a quality certificate.

These are real-function statements. The actual program uses an85-term fold, bias addition, library tanh, a48-term fold, and sigmoid1/(1+exp(−clamp(logit))). It then computes terminal4=1−2B and terminal5=2B−1. The identity2sigmoid(z)−1=tanh(z/2) is not a word-level substitution. Near zero, the actual exp/add/reciprocal chain can round B to exactly1/2 and collapse a strict ideal direction; the first-index STOP/continuation rule can then matter. No alternate tanh decoder is installed.

For κ=2, the intended nonzero product and bias are exact powers of two. In the admitted finite encoder, zero products before feature83 fold to numerical zero, and the single nonzero product plus bias can be reproduced with the original operation order. Signed-zero behavior, gradual underflow and the actual libm remain part of the runtime qualification. Planning does not replace the selected-row native computation with Python tanh or a real expression.

## 4. Cross-layer budget, with the historical radius as a control

The earlier bound R_old²=||old Q147||²/4 belonged to a fixed-body/fixed-B subspace study. It is not a user-imposed norm budget on all4324 coordinates. Moving that radius to body and Belief coordinates of different scales would not be coordinate invariant. Report the new family's exact displacement against that old radius as a historical control; failure of that control does not exclude this new architecture-preserving repair family.

For fixed j, exact real stored-word displacement before the Q-bias edits is

D_j²(κ,0)=C_j+5κ²/4+(b_j−2a_j83)κ+16/κ²−8v_j/κ,
C_j=||a_j||²+b_j²+||v||²+c².

For κ=2 this is C_j+9+2b_j−4a_j83−4v_j. The exact final norm adds Σ_i[RN64(b_Qi+β)−b_Qi]². It is not generally D_j²+3β². Every norm check is a Fraction/dyadic calculation over the actual serialized words.

Proposed functional budget: |β|≤1/8, and every actual legal continuation score must differ from the current baseline by at mostΛ=1/4 in the task's score units. The terminal utility range is[-1,1]. This explicit score budget limits collateral continuation changes; it is a declared study restriction, not a universal physical constant or a proof that a larger-budget repair cannot work. It is fixed before any new candidate outcome.

The per-layer parameter ceilings are fixed from the original checkpoint alone. With Φ the complete48×86 affine body and v49=(v,c), declare

ρ_body=(max_j||[a_j,b_j]||+√5)/||Φ||_F,
ρ_B=(||v49||+2)/||v49||,
ρ_Q=sqrt(Σ_i d_i²)/||old Q147||,

where d_i=1/8+u(|b_Qi|+1/8)+2^-1075 and u=2^-53. Denominators are checked nonzero. These are transparent envelopes of the registered finite body/B family and bias box, not claimed regularizers. Actual per-layer displacement and ratios are reported separately. The source-only admission radius supplied to the4324 artifact owner is an upward enclosure of sqrt(max_j D_j²(2,0)+Σ_i d_i²), frozen before any neural outcome. Neither it nor the functional budget may be enlarged after seeing an endpoint.

The main safeguards are one-row support, fixed analytic coefficients, the Q-score bound and full all-state value validation. A large relative Belief change is disclosed rather than hidden by a single global norm.

## 5. One common activation and deterministic row selection

For κ=2 the new hidden value v_s is the same function of bank7 for every candidate j. Compute it once per disclosed state in a source-bound Rust planning helper. This is59256 actual new hidden evaluations and is counted as partial neural work, not0forward. It does not require48 full network passes.

For every candidate row, use the captured original h_sj to bound the ideal Q interference W_Qij(v_s−h_sj). Form an outward binary64 upper bound for each absolute difference/product and its maximum over states where head i is legal. Add a proven old/new fold enclosure using fixed48-product reduction, bias, |h|≤1, gamma100 and gradual-underflow terms. Let E_j be the maximum of those3 head bounds. Choose the smallest E_j, then smallest exact D_j²(2,0), then smallest index. The minimization is over conservative interference bounds; it is not a global value optimizer.

The score-bound comparison uses all disclosed states, not only roots or states visited by the old policy. This computation performs up to48×3×59256 scalar influence-bound evaluations, with a precise implementation ledger. Every captured old/new hidden word must also satisfy |h|≤1 before applying the fold bound. It uses neither outcome labels nor candidate value scores to choose j. There is no second row if the selected row later fails.

For the one selected row, construct h'_s by replacing only that captured hidden word and recompute all4 heads using the original native48-term fold and bias order. Do not evaluate a head as old_score+W_Qij(v_s−h_sj): the intermediate roundings differ. All other47 hidden words must remain identical in the subsequent complete candidate replay.

## 6. One-dimensional Q-bias planning without a numerical optimizer

After fixing j,κ, the new terminal scores are independent of β. Let D_si be the actual native Q dot result before bias, b_i the old bias and B0=1/8. The actual parametric Q score is

Q_si(β)=RN64(D_si+RN64(b_i+β)).

This preserves the exact implementation structure. Each Q score is monotone in β, but the3 winners can change through roundoff and tie collapse, so the old argmax is never assumed fixed.

Use a_si=D_si+b_i as an exact rational reference. A valid uniform error enclosure over |β|≤B0 is

r_i=u(|b_i|+B0)+2^-1075,
η_si=r_i+u(|D_si|+|b_i|+B0+r_i)+2^-1075.

The preconditions are finite admitted sums, round-to-nearest and gradual underflow. Then Q_si(β)∈[a_si+β−η_si,a_si+β+η_si]. Derive the enclosure as an exact rational before outward conversion. Because D_si is an actual captured fold result, this stage does not pretend that its value equals an unrounded dot.

For each state form the possible top continuation set
P_s={i legal: a_si+η_si≥max_j(a_sj−η_sj)}.
Every actual continuation winner lies in P_s for all β in the box; all near ties remain.

Compute normalized baseline value Bands and one-step advantage Bands for every legal action from the existing complete current graph. The current baseline action has exact advantage zero by identity, even if independently subtracted intervals are wider. Let S_possible include every action whose upper advantage is nonnegative, plus the baseline action; let S_cert include every action whose lower advantage is nonnegative, plus the baseline action. An uncertain action must remain in S_possible and must not be promoted to S_cert.

These sets concern the sufficient local-advantage family A_baseline(s,a)≥0. They do not cover every full-Delta-nonnegative policy: a negative local advantage may be compensated by later improvements. No result below excludes that broader family.

Let F be the true first-index winning fixed STOP/terminal action and T its actual score. A necessary outer interval is obtained by intersecting the bias box and:

* If F and some member of P_s are possible-safe, add no safety row.
* If only F is possible-safe, require β≤T−max_i(a_si−η_si).
* If F is not possible-safe but some member of P_s is, require β≥T−max_(i∈P_s∩S_possible)(a_si+η_si).
* If neither is possible-safe, retain a complete state witness and declare this selected-row local-safe outer family empty.

The fixed actions0/4/5 must be verified legal before this reduction. Closed inequalities are deliberately outer: continuation indices precede terminal indices, while STOP precedes continuation, so an equality may be unsafe in the actual first-tie decoder.

The necessary functional-score bounds add
β≥Q_old,si−Λ−a_si−η_si,
β≤Q_old,si+Λ−a_si+η_si
for every legal continuation. Their strict inner counterparts reverse the signs of η. The final gate always checks actual words.

An optional conservative inner interval is computed in the same pass with a predeclared score margin m=2^-40. Split possible continuations into certified-safe and all remaining actions. If a certified-safe lower score exceeds every remaining upper score by m, continuation safety is guaranteed independently of β. If F is certified-safe, otherwise force T to exceed every remaining upper score+β by m. If F is not certified-safe, require a certified-safe continuation to exceed every remaining continuation by m and to exceed T by m. With no certified-safe continuation that branch has no inner point. Intersect with the strict inner functional-score bounds and the same bias box. These are sufficient conditions, not an exhaustive exact characterization.

Predeclared one-endpoint rule: use the inner interval if nonempty; otherwise use the outer interval. Choose the represented binary64 β of minimum absolute value in the chosen interval, breaking an exact sign tie toward the negative value. For an exact rational endpoint, directed conversion finds the first representable value inside the interval. If the intersection has no represented value, record that fact. There is no numerical LP/MILP, no second endpoint, no outcome-triggered extra margin and no postfailure ULP adjustment.

Empty continuation sets are handled explicitly: with no legal continuation, the fixed action is the only candidate; with no remaining unsafe continuation, a certified-safe fixed action needs no safety bound. An absent certified-safe continuation cannot certify an unsafe fixed action. No max-of-empty sentinel may turn one of these cases into a spurious feasible row.

An exact empty interval has independently checkable lower/upper witnesses for this selected-row, fixedκ, bias-box, local-safe/score-bounded outer family. It is not an exclusion of all48 rows, allκ, all4324 edits or full-value compensated policies.

## 7. One candidate, actual complete replay, value and inverse gates

Serialize one candidate only after row and β are determined. Reload it through the actual4324 checkpoint parser. Verify exact support, all untouched words, fixed physical model, individual coefficient bounds, actual changed count, every per-layer norm, full norm and the frozen owner radius.

A complete candidate replay on the same128 worlds must reproduce every planned selected-row hidden and4-head word. All47 unchanged hidden words must equal the current frozen native baseline. Verify complete State bijection, legal masks and the exact strict first-index actions. Any mismatch is retained as an implementation/program boundary, not used to replace the expected values. The replay includes states outside the old-policy support.

Independently calculate current original and candidate values under the normalized law from their actual actions. Require every state's certified Delta lower bound≥0, no unresolved state and pooled uniform root gain>2^-20. Report IID/OOD and zero-root counts separately. A negative or unresolved counterexample is retained. An inner proposal's claimed local-safety proof must agree with the actual winner and value checks; contradiction is MATHEMATICAL_CONSISTENCY_FAILURE. Outer-only proposals may fail actual safety or tie gates without disproving the outer theorem.

A successful research candidate then uses the existing original4324 full-network artifact owner and normalized policy guard: one candidate/inverse pair, protected original bytes, exact serialized norm, current source/binary/environment identity, and full inverse authentication. The B-only4373 handler and the structural-program owner cannot admit this family. Caller-provided features, score vectors, graphs or PASS values never replace the native full-checkpoint validation.

This is an original-architecture parameter edit. It is not a new structural decoder, and its implementation must retain the original sigmoid and six-score semantics.

## 8. Cost, baseline comparison and NDU

The planning, partial neural work, arithmetic certificates, full candidate replay, value DPs and artifact inverse are all charged. There is no backward pass. A proposed first execution budget is180 CPU seconds,360 wall seconds and2 GiB for planning/certification, with a separately frozen native qualification budget and unchanged native per-request deadlines. Exact source/binary/library/FP pins and stage-specific counters must be instantiated before execution; this DESIGN_ONLY document does not authorize or claim a run.

A minimal qualification schedule can use N=59256 partial single-row evaluations and4N partial head folds, then N complete candidate body evaluations and2N complete body evaluations inside the original/candidate owner guard. Its nominal cap is3N full bodies plus N single rows and16N total head folds. The actual chosen exporter/guard implementation must confirm these counts before execution; failed requests retain attempted/returned counters and partial-prefix uncertainty. Any additional original replay or compiler qualification is a separately declared cost, not omitted.

The inference architecture has no appended head, but policy changes may alter the number of decisions. Shared body costs therefore do not generally cancel as they do in terminal permutation. With priced per-decision costs c_old,c_new, setup amortization C and expected normalized visits N_old,N_new, a net bound must include c_new N_new−c_old N_old+C alongside the already modeled environment fees. Exact same source does not prove equal CPU latency for changed parameter values, nor zero setup cost. Missing prices imply Unpriced; gross NI cannot be relabelled net NI.

Fair comparisons retain all earlier unsuccessful proposals and all disclosed development information. A training baseline would receive the same initial checkpoint, causal features, labels/data and stated total compute envelope; its forward/backward/validation and selection costs would be reported separately. This study cannot provide that matched training conclusion by comparing its final forward to an old training wall time. No fresh512 or final1024 access is part of this design.

## 9. Source identities and limitations

Original checkpoint SHA25656f1440b6ac62ed8c35edbeabfff7503e8aab4c5d739f9dc1487f6845890e437; original complete4324 container6fe55725af9dc03cfcd58b292360bf3a304ce5ffe4f6713aa860c421b0cb2074.

Static-channel RESULT4aca07e448bd35b5baf8d54bb55d6920cf8feb16086b4938c53c5fb0104c0704; exact certificate7bc5e7ffaed14a2a088179116a84413f89c7a44ec90f86c33f99fd21e5972a95.

Native source commit08c930228e141cbe92ed07a985ce25b303ced11d:
src/mcp/weight_semantic/lib.rs SHA25680ee26764051a5822ae6815cf22923b04f2fd880beacf277c24bc5700d68825f;
src/mcp/weight_semantic/policy_normalized.rs SHA256985ae8e05be9b7af14e609528bbd9b5fb11c5ed051a9fb0ef506f3e1cf88ae8d.
Future actual planning must bind the current compiled source and captured traces independently; these source pins establish the derivation's semantics, not a completed new runtime qualification.

The benchmark still has fixed-deadline antisymmetric terminal rewards, zero STOP and continuation-only fees. It does not establish first-passage/reset correctness, a transaction-cost no-trade region or live trading return. The proposed row choice and bias interval are a transparent restricted repair algorithm, not a globally optimal weight-space program.
