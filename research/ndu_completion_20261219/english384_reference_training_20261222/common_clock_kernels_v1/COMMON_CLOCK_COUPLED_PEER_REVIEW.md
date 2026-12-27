# Independent peer review: common-clock and coupled affine kernels

Reviewer: kernel_peer. Scope: the four pinned source/document originals in DELIVERY_INDEX c19a6bcd5901649ef1f77ef29c8d1079a0f3fbb3, manifest f2a755150c67e131f3af748999e4aac760946838, and REVIEW_BUNDLE 020ce5fdda6ce80ba0d90fb8d392dc1365eabe96.

## Verdict and limits

No definite mathematical or reachable-program correctness defect was found in the reviewed kernels. This is a source-review conclusion with explicit preconditions, not a Python execution result or scientific qualification. The package is not yet a complete runnable experiment: graph/teacher adapter, actual fit/projection loop, original constraint/ridge bindings, typed readout and outer materializer are absent.

All 402 lines of common_clock_reference.py, 299 lines of affine_coupled_objective.py, 166 lines of COUPLED_OBJECTIVE_PROOF.md and 440 lines of IMPLEMENTATION_SPEC.md were read in full. Three immutable entry objects and all four embedded originals passed independent UTF-8 byte-length and SHA256 checks. Original source bytes total 64,034. No candidate source was parsed, imported, compiled or executed. No H, host command, model, fit, data read, ordinary branch or ref write occurred in this review. Nine independent BigInt rational arithmetic assertions passed; their receipt is included separately. One reviewer-only helper invocation was rejected for JavaScript syntax before evaluation and was corrected; it did not execute candidate code.

The conclusion assumes states come from new_state and the specified transition primitives, and objective problems come from prepare. Public Python dictionaries are mutable and are not authenticated artifacts.

## 1. Exact interval and common-clock mathematics

1. Coefficient conversion is exact: a=(4*Q32-P_L-P_R)/(256*Q32), with a in [1/128,3/128]. Duration h in [0,9] gives u=4ah <=27/32.
2. exp_enclosure sums terms 0 through 48. The first omitted term is term49. Every subsequent positive-term ratio is at most u/50, so term49/(1-u/50) is a valid remainder upper bound. At the worst admitted u=27/32 the independent rational comparison confirms tail<2^-192 and total+tail<3. At u=0 the enclosure is exactly [1,1]. This is a proved enclosure of exp, not a finite exact representation of exp.
3. For E>=1 and y in [-4,0], d=4+(1-E)y>=4. F_E(y)=4Ey/d preserves the box, increases in y and decreases in E. Therefore [F_Ehi(ylo),F_Elo(yhi)] is the correct enclosure orientation.
4. Q96 outward uses Python floor division correctly on negative rationals and ceil(x)=-floor(-x). Because the endpoints -4 and 0 lie on the grid, outward rounding cannot escape the invariant box.
5. The stated stage-width upper bound Ehi*input_width+(Ehi-Elo)+2*2^-96 is valid: derivative in y is at most Ehi and the absolute derivative in E is at most 1 on this forward-flow box.
6. conditional_mean uses the same finite positive multiplicity law before flow; late_backup does not move flow inside expectation. This arithmetic helper does not independently establish that supplied multiplicities are the correct observable conditional law; that is a graph-adapter obligation.
7. The secant 16E/([4+(1-E)x][4+(1-E)y]) and inverse F_(1/E) are correct for E>0 on the box. The source checks the exact secant identity.
8. The common-prefix counterexample is correct: an unweighted post-prefix gain 1/200 becomes -160/11011 after the two stated F_(3/2) branch transports. Thus prefix encoder fees alone do not complete the pre-prefix Episode theorem.

Relevant source: common-clock lines 65-166; specification sections 1, 5-7.

## 2. Reachable service grammar and accounting

The root replaces the first original query; action 0 keeps that query charge and schedules fixed L,R,head0,head1. It does not grant a free baseline after observing a score. Root actions 1/2 schedule refine, preference, critic; child action 0 emits the pair; unseen-refine mask and terminal Abstain remain explicit.

The successful queried grammar has ten terminal action paths:
- root Abstain: one path, t=1;
- root charged compiled LR: one path, t=5;
- first-refine then Abstain: two paths, t=4;
- first-refine then Emit: two paths, t=6;
- both-refines then Abstain: two paths, t=7;
- both-refines then Emit: two paths, t=9.

The ten independent fixed programs B(h,end), h in {(),L,R,LR,RL}, end in {Emit,Abstain}, are separately precommitted. Their service counts are len(h)+2 for Emit and len(h) for Abstain. At learned query start, t=3*len(history), prior query count=len(history), paid=completed=0. These properties hold for this grammar; they do not establish a general-history sufficient statistic.

For every reachable launch and return:
- all five resource coordinates conserve used+held+remaining;
- full nominal service cost moves remaining to held before launch;
- successful or declared known-complete settlement moves that reservation to used;
- call counters match used+held, including the two common prefix encoders;
- a head sets its paid bit at start and its completed bit/prediction only after success;
- unknown settlement leaves resources held, records failed_unsettled, and cannot pass terminal_reference;
- no later failure clears a completed first output;
- completion at t=9 is processed before deadline termination, so a returned complete pair is delivered;
- a new service extending beyond t=9 is rejected;
- router+critic<=3 shares the original 24-reader/12-control limits.

The original unique-max-else-Abstain selector is retained. A top tie that excludes Abstain still chooses Abstain; this is intentional and can incur a positive selector gap. Illegal child scores are excluded by the mask.

Fee arithmetic is consistent. Independent cheap LR has zero-error G=-65/512; queried compiled LR has G=-521/4096; fully queried two-refine Emit has G=-525/4096. Their differences against identical cheap outputs are -1/4096 and -5/4096. The global terminal bound -8717/4096 follows from E<=4,H<=2,queries<=3,P<=2 and two unit errors. Missing outputs contribute error 1 without invented labels.

Relevant source: common-clock lines 169-402; specification sections 2-5 and 10.

## 3. Coupled affine loss, exact implementation and theory bridge

The code evaluates the real, unclipped affine prediction at the supplied finite binary64 parameters. Features are exact Q24 and targets are exact supplied binary64 dyadics. The target conversion/enclosure error and eventual typed readout error remain separate.

For each legal menu of size m,
B=D-(1-kappa)vv^T/m, kappa=1/4.
The legal contrast eigenvalue is 1, common-direction eigenvalue kappa, and absent-action eigenvalues are 0. For m=1 its only nonzero eigenvalue is kappa.

The implemented loss is
F=(1/N) sum_i e_i^T B_i e_i + lambda*||Theta_nonbias||_F^2.
Its gradient is (2/N) sum_i z_i(B_i e_i)^T+2 lambda R Theta, and its Hessian entries are (2/N) sum_i B_i[a,b]z_ir z_is+2 lambda*1[a=b,r=s,r nonbias]. Exact integer error alignment, the factor 12=lcm(1,2,3,4), gradient denominator and Q24 factors all match these formulas. Ridge is added once and excludes bias.

The general theory-bridge mapping is:
omega_i=2/N; tau_i=kappa; beta_i=(1-kappa)/m_i; lambda_theory=2*lambda_runtime.
This yields K_i=B_i. The new uniform-row normalization is not the old per-column normalization.

Both joint step bounds are valid:
- sum of operator norms uses kappa for m=1 and 1 otherwise, plus 2 lambda;
- the Gershgorin upper bound sums absolute contributions before signed cancellation, with legal B-row absolute sums 1/4,1,5/4,11/8 for m=1,2,3,4.
Taking their minimum is valid. The exact Hessian trace is separately computed; the source does not mislabel the operator bound as a trace. Positivity follows from the appended bias and positive kappa, even with zero ridge.

The exact dyadic decoder correctly checks canonical reduced pairs, a power-of-two denominator, at most 53 significant numerator bits, denominator <=2^1074, and magnitude <2^1024. Raw binary64 word identity still needs the external binding stated in the source.

The constraint verifier checks all four columns against the declared disjoint L1/L2 product and bias box using exact arithmetic. It does not bind that declared profile to the parent artifact; that join is absent, expressly pending.

The acceptance checker evaluates one whole-matrix F, requires feasible previous parameters, and returns acceptance only if the actual rounded proposed parameters are feasible and globally nonincreasing. It does not accept columns independently. It explicitly returns proposal_generation_verified=False, f64_projection_is_exact=False and convergence_rate_certified=False. The eventual loop must implement the all-four-column commit/retain decision; the checker itself performs no parameter mutation.

The hand fixture N=1,d=1,x=1,all legal,lambda=0 gives H=2B tensor zz^T, L_op=4,Gershgorin=11/2,trace=13,eta_max=1/4; same-action entries=13/8 and cross-action entries=-3/8. Initial weight 0,bias 1/32 has F=1/1024; the exact step gives weight -1/256,bias 7/256 and F=9/16384. These numbers are consistent.

Relevant source: all affine lines 25-299; all coupled proof; specification sections 8-9.

## 4. One interface limitation to keep explicit

check_state is an invariant check for kernel-produced states, not a complete validator for arbitrary external dictionaries or restored state. It does not fully connect pending.kind/side/start/duration/cost to the queued operation, status, exact phase, or program provenance. Likewise prepared objective dictionaries are trusted after prepare. This is not a demonstrated bug along the admitted transition grammar; it becomes a real boundary blocker if an adapter accepts untrusted/deserialized state and treats check_state as full validation.

The adapter should keep raw-state construction private and retain complete observed events. Any future restore/deserialization path needs its own explicit typed validation. Do not merge conditional states using the compact phase dictionary or expose hidden true-P/labels as free actor registers.

## 5. Minimal once-only pure regression matrix (proposed, NOT RUN)

The following checks are sufficient to cover the source's main independent branches without a scientific fit, model replay or benchmark. A runner should use tiny deterministic protocol tokens and independent expected rational formulas. Report source pins, all attempted checks and failures. Do not turn this into repeated optional testing.

| Group | Cases and exact expected result |
|---|---|
| R1: outward interval | Endpoints -4,0; nongrid -1/3; -4+2^-98. Verify floor/ceil outward and width <=1/Q96 for point intervals. duration=0 must enclose its input; do not demand equality for a nongrid point. |
| R2: exponential/flow | u=0 and 27/32; all P-box corners and durations 0,1,9; endpoint fixed points, invalid P/duration/value rejection. Confirm exact tail inequality, E interval and flow order. |
| R3: filtration/transport | Equal children 0,-2: atomic early-late gap 1/64 and exact E=3/2 gap 2/15. Composition -20/13, inverse -1, positive secants, common-prefix counterexample -160/11011. |
| R4: full successful grammar | Enumerate all ten fixed and ten queried terminal action paths above. After every transition assert time, history, true-P/P_hat age, counters, ledger, paid/completed masks and status. Assert costs -65/512,-521/4096,-525/4096 on the three stated zero-error paths. |
| R5: selector/ticket | Select before query return rejects; select twice rejects. Unique legal maximum, tie including Abstain, tie excluding Abstain, illegal child score higher than legal scores. Preserve the original tie-to-Abstain result and child masks. |
| R6: six fault positions x two settlements | Use a successful full-LR prefix to fail root router, refine, preference, critic, first head or second head. For each use known-complete and unknown settlement. The last case ends at t=9, retains first output, paid=3,completed=1; with left correct known-settled G=-4621/4096. Unknown settlement must reject terminal assessment. A separate cheap-LR second-head fixture gives -577/512 if included to mirror spec F. |
| R7: reservation/deadline negatives | Launch extending past9, a fourth query, repeated refine, repeated head payment, missing/mismatched held reservation, invalid prediction/score payload. Some are deliberately constructed malformed-boundary fixtures, not reachable nominal paths; label them accordingly. |
| R8: binary64 and targets | Canonical 0,1/2,2^-1074 and largest finite binary64; reject 1/3,2^-1075,2^1024,noncanonical(2,4),53-bit-significand overflow, target in an illegal slot and missing positive column support. |
| R9: joint analytic fixture | The N1,d1 fixture above checks full F, exact gradient, selected Hessian entries, both L bounds, trace and accepted rounded dyadic step. Add nonzero ridge to ensure bias is unpenalized. |
| R10: uneven legal menus | Four tiny rows with menu sizes 1,2,3,4 and unequal action supports; include positive/negative/zero Q24 features. Compare F and gradient to an independently expanded rational polynomial, check Hessian symmetry and bilinear identity. This guards against accidentally reverting to per-column normalization. |
| R11: product constraints | Use two-coordinate L1 boundary and two-coordinate L2 boundary (e.g. radii 1/2 and 5/8 with L2 vector 3/8,1/2), bias endpoints, and one dyadic step outside each. Reject overlapping/uncovered blocks and bias box excluding zero. |
| R12: actual candidate gate | Feasible decrease accepts; identical proposal accepts but gains no convergence claim; feasible increase rejects; lower-loss but infeasible proposal rejects. Verify one returned whole-four-column decision and all four guarantee flags stay false. |

The right-only completed mask is an offline terminal-algebra fixture only; the ordered head0->head1 program cannot produce it. Do not label such a fixture as a successful reachable trajectory.

## 6. Remaining implementation gates

1. Full joint-law/observable-history phase graph, complete target menu, no unseen fields and correct same-law conditionals.
2. Frozen source/data/action-map identities, actual target representative and binary64-conversion receipts, and original complete constraint/ridge binding.
3. One chosen finite proposal/projection routine and full 200-update loop with actual all-four-column acceptance and retained rejection/failure history.
4. Typed head/control export, original clip/scale/Q32 order, actual readout/selector gap and physical-vs-nominal work accounting.
5. Once-only pure boundary runner and actual execution qualification; none exists in this review.
6. Actual common prefix operator before claiming a complete Episode value, and real latency/failure/service evidence before any physical or population claim.

These are acknowledged missing components rather than hidden numerical qualifications. This review approves neither a new scientific fit nor a model adoption. Existing source, weights and negative results are unchanged.
