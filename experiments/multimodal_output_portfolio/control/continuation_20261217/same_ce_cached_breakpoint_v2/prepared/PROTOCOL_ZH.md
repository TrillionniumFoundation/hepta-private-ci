# Fixed-677d SAME-CE cached breakpoint closure plan v2

Status: proof and source plan only. No new DP, exponential, logarithm, optimizer, model, H or CI task has been run. The completed v1 source and fourteen originals remain unchanged.

## 1. Frozen problem and completed evidence

The fixed generator is SHA256 677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8. The 32 conditional quality floors remain those frozen from 95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2. Each root has mass one; the objective averages eight partition costs before taking minus-log.

Both the public-history and actor-feature domains retain all original flow, alias, nonnegative and minimum-mass constraints. The feature domain contains the already verified additional sibling aliases. Neither domain is identified with the shared 115-parameter neural actor.

Completed originals: DELIVERY 8cd3dd92f3f66b178073d06d63d9e30c14e9a5ec; manifest f2c668326b3e9a2bfec1513f1c52133187d82e05. Fourteen files, 1,285,835 bytes, were individually created and fetched in full through normal Git. Independent saved-data mathematical review: f575018d37cd2b733e2db3f3d62fee10589ed415.

The completed finite menu reports Q32 actor-gain upper bounds about 0.04820445681993986 for actor-feature and 0.04879330001275851 for public-history, versus 0.05075936335191295 at zero multipliers. These are upper bounds, not achieved policy gains.

In each domain, roots 0,4,6,7 have lambda=0 with a fully floor-feasible saved witness. The other four roots have at most one nonzero multiplier: video for roots 1,2 and image for roots 3,5. Feature-root multipliers are respectively 16384,4096,4096,16384. Feature roots 1,3,5 violate the selected floor at their final witness; root 2 has positive selected-floor slack. This supports a bounded one-active-row attempt, not a theorem that one row suffices.

## 2. Cached inputs and same-objective scope

Mandatory immutable inputs:
- old operator source 3b0171e0e2e7536327334c4da1776d69988c61f4 (45,549 B; SHA256 5c45b94074d1b2373ec11c6770affab137776a301ab3c4430681c352f6e53535);
- interval core e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40;
- mapping 65a2eaf2c33de1966550cf7c0e3637001e1339d6;
- EXP_INTERVALS 9de0a1078bb964144a2847a7a8aad533f489e164 (79,338 B; SHA256 d4a1d088e9751f9e53cab7303b76308c65e41ad3ebb3a58ea6b2ae8cbb99fc5c);
- ZERO_CERTIFICATES 0142eee8a2a46ae415ae7014723ed4184d942abc;
- FINAL_CERTIFICATES 99471c2eb558cfd25eef3725c7a4e2d4f409363e;
- current interval ea858d5db9ee87d40e69c72cdadef427bd39c784;
- original INPUT c62fe40373b6dd983e73793d1b15dd303e6ebcc2, RESULT ab3483a1c1107abb223f66c26fdd06ad0343da0f, RECEIPT 20a2dc1c611301d2b23f3fdafcee898e87df8bd2 and the actual manifest.

Admission checks the full bytes/SHA, completed status, source/input identity, 408 unique reward keys, GRID=2^192, center 2662452046/2^32 and positive ordered cache endpoints. Original chance-weighted finite sums assemble coefficient vectors c^- and c^+, with c^- <= c_true <= c^+ componentwise.

The caller never invokes exp_negative, enclose, the old coefficients(), old run/main, model, codec or actor. It reads no new WAV, raw media, development tree or target. A parallel weight change cannot silently replace this fixed decoder.

## 3. One-root LP and exact dual oracle

Let P0 contain one root's original flow, alias, nonnegativity and minimum-mass constraints, without quality floors. Let Q_k(u) be its exact linear quality mean and kappa_k its original floor. The rational lower-coefficient LP minimizes C^-(u)=c^- dot u over P0 with Q_k(u)>=kappa_k for all four k.

For the single permitted row m define
  g(u)=kappa_m-Q_m(u),
  D(lambda)=min_{u in P0}[C^-(u)+lambda*g(u)], lambda>=0.

The pinned DP returns a P0-feasible extreme occupancy, complete original-matrix dual and exact D(lambda). Its extreme menus have counts 12,1,1,1,1 in an order; this does not assert neural representability.

For every fully floor-feasible u,
  D(lambda) <= C^-(u)+lambda*g(u) <= C^-(u).
Thus an independently checked dual bounds the full four-floor LP even if its own witness violates quality.

Each fixed extreme occupancy gives a line A+lambda*g, with A=C^-(u). D is a finite lower envelope, hence concave piecewise affine. A minimizing witness's g is a supergradient of D, not a convex-objective subgradient.

## 4. Intersection, mixing and the exact closure test

Take oracle minimizers u_L,u_H at 0<=lambda_L<=lambda_H<=65536, with g_L>0>g_H. Set
  lambda_I=(A_H-A_L)/(g_L-g_H).
Endpoint optimality gives
  A_L+lambda_L*g_L <= A_H+lambda_L*g_H,
  A_H+lambda_H*g_H <= A_L+lambda_H*g_L,
so lambda_L<=lambda_I<=lambda_H. The caller checks this exactly.

The two saved lines meet at V. A new oracle call gives D(lambda_I)<=V. Mere intersection is insufficient.

If D(lambda_I)=V, both saved occupancies are global modified-objective minimizers at that same lambda_I. With
  theta=-g_H/(g_L-g_H),
  u_mix=theta*u_L+(1-theta)*u_H,
one has 0<theta<1, g(u_mix)=0 and
  C^-(u_mix)=theta*(A_L+lambda_I*g_L)+(1-theta)*(A_H+lambda_I*g_H)=D(lambda_I).

Convexity preserves P0. The other three floors are NOT implied. Check all original primal rows and all dual columns, multiplier signs, and c^- primal=dual exactly. Only when all pass is the full rational c^- LP solved globally for this root. An extra-floor violation preserves a valid bound but returns UNKNOWN_ONE_ACTIVE_CLOSURE.

A queried g=0 witness can close directly only after those same checks. At lambda=0, a fully floor-feasible oracle witness closes without an active-row equality requirement.

If D(lambda_I)<V, replace the lower endpoint for g_new>0 or the upper for g_new<0. The new active line is strictly below the previous pair at their intersection. Stable tie order is unchanged; equality, repeated-point and finite-stop guards are explicit. No finite completion guarantee is inferred.

## 5. Bounded scheduling proposal

Recheck the sixteen stored zero certificates from their full occupancies and duals, without new DP. Roots 0,4,6,7 in each domain close only if independent original-row/equality checks pass.

For the other eight domain/root tasks, freeze root1->video3, root2->video3, root3->image1, root5->image1. No audio/text multiplier, new row selection or development signal is introduced.

Use the saved zero witness as the lower endpoint when its selected g is positive. Query once at lambda_H=65536, all other multipliers zero. A zero-slope high witness receives the direct closure test. A negative slope gives a bracket. Failure to bracket preserves the prior valid bound and returns UNKNOWN; the upper endpoint is not expanded.

Then make at most 32 exact intersection queries per task, in public-domain/root order followed by feature-domain/root order. Every call verifies all original dual columns and complete P0 witness; it retains the best valid lower bound. A proposed mixture is checked independently on every original row. An endpoint is always an extreme oracle witness, never a previous mixture, preserving the finite denominator bounds below.

Maximum new oracle entries are 2*4*(1+32)=264, including calls entered before a failure. All saved-record checking, rational arithmetic and publication consume the same total work and clock budgets. Zero/final revalidation is not a new oracle query.

Record endpoint policy identities and exact A,g,lambda; intersection; returned value and slope; exact two-line equality; tie/branch choice; every stop reason; any final mixed occupancy and its complete original-row residuals. The 32-step limit, unbracketed case, extra-floor failure or resource limit is not evidence of LP infeasibility. Internal identity failures remain distinct from a valid bounded UNKNOWN prefix.

## 6. Occupancy mixture and policy-class boundary

Mix the full 45-dimensional occupancy vectors. Mixing local count tables with theta generally changes child reach and yields a different law.

Recover a continuous conditional policy, if needed, by dividing action occupancy by its own incoming reach. Root legal masses are at least 1/16 and child reaches at least 1/32, so every division is defined. Equal alias reach and occupancy imply equal conditional policies. Every original quality mean is evaluated on this same mixed physical law.

The mixed probabilities need not be D16. Even an extreme D16 menu need not be realizable by the clipped shared neural actor. A relaxed feasible primal is not a new NN lower bound, neural checkpoint or accepted policy.

## 7. New denominator derivation

Pure data inspection of the pinned matrix/cache gives:
  D=lcm(all leaf-quality, matrix-quality and original-floor denominators)
   =3377596642099200000 < 2^62;
  H=1024D=3458658961509580800000 < 2^72;
  S=1024*2^192=2^202.
All 408 saved interval endpoints are positive, ordered and at most GRID. Leaf chance denominators are 1 or 2.

Every extreme H2 D16 law has terminal masses on the 1/1024 grid. Therefore C^±(u) lie on 1/S and each Q_k(u), kappa_k and g(u) lies on 1/H. Costs are in (0,1], qualities/floors in [0,1], and |g|<=1.

Write endpoint lines A_j=a_j/S and g_j=b_j/H. Then
  lambda_I=(a_H-a_L)H/[S(b_L-b_H)],
  0<b_L-b_H<=2H<2^73.
The unreduced numerator magnitude is below 2^274 and denominator below 2^275. lambda_I<=65536 is separately checked.

The mixing weight is -b_H/(b_L-b_H). Mixed occupancy denominators divide 1024*(b_L-b_H), below 2^83; mixed quality means admit denominator H*(b_L-b_H), below 2^145; mixed lower/upper costs admit S*(b_L-b_H), below 2^275.

A queried quality coefficient has denominator dividing D. In lambda times that coefficient, H/D=1024 cancels its extra denominator. Thus all modified costs share a denominator dividing S*(b_L-b_H); cached dyadic coefficients also fit that denominator. Two DP levels add at most ten powers of two. Node and dual arithmetic has a conservative common denominator below 2^285. With lambda<=65536, four bounded quality rows and at most 45-column finite sums, a conservative normalized numerator bound is below 2^320. The direct witness identity A+lambda*g reduces the final root objective back to a denominator dividing S*(b_L-b_H).

Each domain has at most four nonzero-multiplier roots. Each retained root bound or mixed feasible cost admits denominator S*t_c for some integer 1<=t_c<2^73. A retained old dyadic-menu bound admits the same form, for example t_c=H. Averaging eight roots admits denominator
  8S * product_of_at_most_four(t_c) < 2^497.
Retain positive old bounds and a feasible upper cost<=1; both aggregate endpoint numerators and denominators fit 497 bits.

This explicitly accounts for new non-dyadic breakpoint denominators. It does not reuse the old 243-bit grid argument, and is not a bound for arbitrary continuous policies or additional active rows. New nonzero modalities or repeated mixing as an oracle endpoint would require a different proof.

Keep a 512-bit normalized rational guard. Binary Fraction arithmetic on such operands has bounded pre-reduction products; a conservative 2048-bit temporary guard is sufficient for staged operations. A guard failure returns a saved valid bound/UNKNOWN, never rounded equality. Old log-core guards remain intact.

## 8. True exp objective and five bounded logs

Exact c^- primal-dual equality solves the rational lower-coefficient LP. It does not identify c^- with the transcendental true coefficient vector.

For each root retain a verified dual lower L_c and a fully floor-feasible occupancy u_c. The existing 677d occupancy is the feasible fallback. Set U_c=c^+ dot u_c. For the true shifted exp-cost LP,
  L_c <= optimum_true_cost_c <= U_c.

Combine L=(sum L_c)/8 and U=(sum U_c)/8 separately for each domain. If all roots close c^- and use a c^- minimizing feasible occupancy, U-L is at most the coefficient widths evaluated on those occupancies. Otherwise the interval still includes the unclosed dual/relaxation gap.

For center c0=2662452046/2^32:
  c0-log_upper(U) <= optimum_true_Q32_CE <= c0-log_lower(L).
Use unchanged original interval routines: log_unit(2) once, then four log_positive calls for the two domains' lower/upper costs. At most five calls and 480 log terms; zero exp calls.

Aggregate cost endpoints are checked positive, at least the original log-domain lower threshold, and at most one. With at most 497-bit endpoint fractions, the binary reduction adds at most fourteen bits and (z-1)/(z+1) at most one more; these inputs remain within the existing interval core's 4096-bit guard. The series itself stays on the 192-bit directed grid. No exact transcendental evaluation or floating solver success is substituted for the intervals.

Subtract the old achieved 677d neural CE lower endpoint from the actor-only upper endpoint. If reporting an unquantized-reward comparison, keep the old two-rounding allowance 2^-32. Never average root CEs, substitute a different decoder's CE, or count a relaxed primal as an implemented NN gain.

## 9. Minimal source and resource design

Use a small new versioned caller plus the pinned unchanged operator module. Reuse split_matrix, minimal, propose_dual, verify_dual_and_witness and finite arithmetic helpers. Bind one shared Budget and explicitly reduce the call cap to 264; the old source file stays intact. Do not call its main/run/admit/coefficients path.

Only the following new code is needed: strict pinned-cache admission and coefficient assembly; stored-certificate checks; exact two-line/bracket bookkeeping; convex occupancy construction and independent full primal checks; five-log cost enclosure; bounded output publication. No generic tableau/simplex is added.

Proposed one-process limits are unchanged: Python 3.12.16; AS256MiB; softCPU150, RLIMIT_CPU160/161; softwall165, interrupt170, self-hard-exit175; affinity one allowed CPU; nice>=15; NOFILE32, CORE0 and FSIZE4MiB. All post-import setup, cached-data processing, verification, DP, mixing, logs and publication share one clock and 8,000,000 work units. There is no installed external watchdog or cgroup claim.

New exponential calls=0, new DP entries<=264, new logs<=5, normalized rational bits<=512. These bounds do not promise that the source will complete merely because v1 took about 33 CPU seconds.

Propose at most twenty output files, four MiB total, each no more than four MiB. Preserve pinned original inputs or explicit existing-object identity references, all intersection/stop records, final full primal/dual witnesses, exact cost/CE intervals, resource receipt and manifest. The complete union-shaped output cap, exact new SOURCE/INPUT/PROCESS identities and reader token limits must be checked at source freeze. They are not claimed complete by this source plan.

The preferred cloud route's private-input/resource gaps remain unchanged. A separately authorized local stdlib process may use these honest source-level limits. This is not a Colab/Torch/cgroup equivalence claim. ROOT alone approves and launches a new scientific task.

## 10. Required output semantics

Distinguish RATIONAL_LOWER_LP_CLOSED from VALID_DUAL_BOUND_ONLY, UNKNOWN_BRACKET, UNKNOWN_ITERATION_CAP, UNKNOWN_OTHER_FLOOR, resource stops and integrity errors. A closed root must save original primal rows, original dual columns/signs, exact c^- objective equality and four exact quality residuals.

Aggregate output retains both domains, true-exp cost/CE enclosures, the actual old neural lower bound and actor-only upper gap. Shared-parameter realization, new F32 execution, learned-policy adoption and production adoption remain null/false.

The fixed problem remains useful even if all c^- roots close: a nonzero continuous-policy gap need not be attainable by D16 counts or shared neural weights. Conversely an unclosed root is not a proof of impossibility. This protocol asserts no new breakpoint, mixed occupancy or improved numerical bound.

## 11. Preserved provenance

Final v1 source package: fb15ef3b62be1aa0dae3b897b554e0893ada24e0. Actual14 delivery: 8cd3dd92f3f66b178073d06d63d9e30c14e9a5ec. Source math peer: 455b89fb617e855aa250b2343332a9a3fe9d679a. Actual saved-data peer: f8dcd8788d71ffacb07ee841e487f1250121fe8d.

The actual single v1 execution used ROOT's python3 -B and actual_local_one, not the prepared PROCESS flags/output path. This distinction and no external watchdog are preserved. No completed original or failed/historical record is relabeled or rerun for this plan.
