# N10: finite union of guarded Hamilton cells, preserving the original task

## Frozen question and scope

The new proposal is the unique common exact-mean/NDU winner among the 117 necessary-screened original catalogue entries: root_8_child_4, root action 1 -> stop and child action 0 -> stop. The full original 441 catalogue is retained. This is a finite-catalogue ordering, not a continuous-controller global optimality result. The remaining 117 count tables are not declared reachable.

The old actual N8 J/A/B/R numerical failures are preserved. A subsequent exact-real necessary bound excludes their count-1 requests in the frozen-generator original-ball chart. This does not prove a uniform F32 kernel bound, and does not exclude changed-generator or broader model families.

## Complete guarded-cell union

The original five-action Hamilton construction assigns one mandatory count to each action, then apportions eleven further counts. For a desired vector k with sum k = 16 and a subset M of awarded actions, put m=|M| and f_a=k_a-1-1[a in M]. A guarded cell is defined by f_a >= 0 and

  11 p_a - f_a >= gamma
  f_a + 1 - 11 p_a >= gamma
  11(p_a-p_b) - (f_a-f_b) >= gamma, for a in M and b outside M,

with the original gamma=1/4096 and p in the positive unit simplex. The first ten rows place every remainder r_a=11p_a-f_a strictly inside (0,1). Summing gives sum r_a=m. Therefore an empty mask would require a positive sum to equal zero; a full mask would require five remainders each below one to sum to five. Neither mask can satisfy gamma>0. Masks 1 through 30 exhaust the possible guarded cells.

The crossing inequalities strictly order all awarded remainders above all unawarded remainders. Thus the native deterministic lower-action-index tie rule is immaterial within any admitted guarded cell: exactly M receives the remaining m units, yielding k. Conversely, any outcome satisfying the original floor and cross-order guard belongs to its own mask's cell. This is an equivalence for the guarded region; the unrestricted count region also contains points near floor or tie boundaries and is not being declared identical.

For each of the 30 legal masks the checker constructs a rational interior witness:
  r_awarded=(3m+5)/20,
  r_unawarded=3m/20,
  p_a=(f_a+r_a)/11.
The remainders sum exactly to m, their crossing gap is 1/4, and every floor, upper and crossing row has the original guard. All 72 x 30 = 2160 witnesses reproduce the intended Hamilton counts exactly. This is probability-simplex feasibility, not shared-policy reachability.

## Why exactly three real-chart masks remain

The independently proved actual-input theorem gives p_a >= 16/175 for every non-stop action in the original exact-real frozen-generator ball. Its hypotheses are rechecked from every actual original23 feature vector and the exact original115 policy words:
  remaining_policy_radius_squared * ||feature23||^2 <= 49/625;
  origin non-stop preactivations in [-7/1000,-1/200];
  origin stop preactivation in [1023/1000,513/500].

The new count vector at every node has one non-stop count 3, three non-stop counts 2, and stop count 7. Awarding a count-2 non-stop action would give floor zero, hence p_a <= (1-gamma)/11 < 16/175, a contradiction. Therefore those three actions cannot be awarded. The award mask is a nonempty subset of the unique count-3 non-stop action and stop. Exactly three remain:
  high action0: masks 1,16,17;
  high action1: masks 2,16,18;
  high action3: masks 8,16,24.

The implementation nevertheless enumerates all 30 masks and records each discarded mask with its contradictory non-stop actions; it does not assume the three masks in advance. All aliases must agree on the entire target and union. This pruning is confined to the exact-real surrogate. Native F32 verification must consider all 30 legal masks because no uniform bridge from exact-real tanh/softmax to the original F32 kernel has been proved.

## Geometry and finite-union objective

The 23 original features per action are (h16,t,1-t,1,1,1,1,1). Each 23-word policy row has only 18 effective coordinates: a16, d=u-v, e=v+sum(c5). Relative to the exact original theta0 row, a desired effective change (delta_a,D,E) has the unique minimum-norm lift

  delta_u=(6D+E)/11,
  delta_v=(-5D+E)/11,
  delta_c_j=(D+2E)/11 for all five constants,

with squared original distance
  ||delta_a||^2 + (6D^2+2DE+2E^2)/11.

Whitening uses q_d=sqrt(6/11)D+E/sqrt(66), q_e=E/sqrt(6). Its inverse is D=sqrt(11/6)q_d-q_e/sqrt(6), E=sqrt(6)q_e. The whitened feature is (h16,sqrt(11/6)t,sqrt(6)-t/sqrt(6)). The 90 effective coordinates retain exactly the original minimum-lift metric. Every evaluated iterate and every derivative probe is admitted by the exact represented effective-coordinate metric relative to theta0, after a bounded inward repair for projection roundoff if needed. The original remaining radius and full theta0 radius 1/8 are never enlarged.

For group g, mask M and its row residual vector R, define
  L_gM(q) = 1/2 sum_r max(0,2^-24-R_gMr(q))^2.
The objective is
  L(q) = (1/1152) sum_g multiplicity_g min_M L_gM(q).
The denominator is the original 72*16; 14-row cells are padded with inactive rows. The 59 alias-group multiplicities sum to the full original72 nodes. The additional 2^-24 is a proposal buffer; final native guard remains exactly 1/4096.

Ties in the minimum loss use the smallest integer mask. A projected step uses the gradient of the selected active smooth branch; Armijo acceptance evaluates the true finite-union minimum. A finite minimum is generally nonsmooth at mask changes. Finite differences therefore freeze the center's branch at both unprojected probes. They do not mislabel a central difference through a mask switch as the analytic derivative of the union. The squared hinge is continuously differentiable at its own zero boundary.

Every entered chart, including rejected trials and fixed-branch probes, receives a complete mask-journal entry. Successful entries contain the59 mask bytes, changes from the previous chart, branch and true-union losses, chosen and best-union margins, and acceptance decision. A failed entered chart remains explicitly incomplete. The ordinary short numerical trace is not presented as this complete journal.

Final F64 validation uses the original115-word minimum lift and original23 features. It selects, for each group, the legal real mask maximizing the minimum original row residual; a nonnegative optimum is precisely membership in that group's retained guarded union. This validation rule differs deliberately from the optimization's minimum-loss tie rule. It separately verifies the exact represented F64 policy ball, the once-rounded F32 parameter ball, and nonzero parameters. These are parameter and analytic checks, not actual F32 actor acceptance.

## Independent functional evidence

The completed independent JavaScript checker uses the actual72 private states and original policy words, exact BigInt rationals for all cell/witness and ball checks, and scalar binary64 only for derivative comparisons. It reconstructs all72 target vectors, all30 masks per node, all59 aliases and all original row coefficients.

It compares the selected-branch analytic gradient in whitened90 coordinates and weighted59 groups against central differences of a separately implemented original115 minimum lift, original23 dot products, and expanded72-node loss. Four strictly interior centers are used: origin, half the actual start, and two deterministic interior algebra probes. Each center checks all90 coordinate directions plus one mixed direction. No optimizer is invoked.

Results: 113659 checks; 364 finite differences; maximum absolute derivative error 2.5897372440963906e-10; maximum weighted59 versus expanded72 loss difference 3.469446951953614e-17. The eight complete independently reconstructed tensor byte strings X, X23, A, b, valid, masks, weights and node_groups are now pinned inside the solver and must match at runtime. This closes array reconstruction ambiguity before any numerical trajectory.

## Private invocation and remaining native gates

The zero-argv caller uses existing NumPy without installation, forces single-thread numerical environment variables before import, and verifies the unchanged v17 private CPU profile: wall60, CPUsoft45/hard46, AS1GiB, FSIZE4MiB, NOFILE64, CORE0, one CPU and nice>=15. Scientific work stops at total process CPU38 seconds or caller wall48 seconds; a post-solver check precedes reporting success. It does not use the incompatible public600 profile.

The four private whole-file inputs total385841 bytes. Result publication creates only N10_RESULT.json with O_EXCL and mode0600 in the existing work directory identified by HEPTA_PRIVATE_INPUT_ATTESTATION. It does not recreate the work directory or modify the two protocol attestations. The outer caller must retain and independently bind the actual input attestation, process-resource receipt, payload/router identity and original N8 native evidence. There is one preregistered trajectory, no random restart, no new target search and no model/encoder/VJP call.

As of this source delivery, there has been no N10 Python compile or numerical optimizer invocation by this agent. ROOT owns qualification, actual private execution and publication.

A positive proposal still requires one original native warm candidate: all827008 generator words frozen; only115 policy words permitted; original exact global ball; 72 actual F32 cached actors; all30 guarded masks; 8 full trees and72 target-free paths; all original96 quality gates, full media and fee limits. Only after warm acceptance may an independent clean-process cold verification run. Timing fields must remain measured evidence, not falsely required to be byte-identical. A local optimizer failure is not a proof of count infeasibility. No complete-model global optimum or closure of all project blockers is asserted.
