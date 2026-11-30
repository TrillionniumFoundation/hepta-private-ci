# ScaleNet representation repair: expressible edits, causal limits, and a fixed small family

Status: source-level mathematical analysis. The original proposal was written before the four-arm run; its earlier version is preserved as Git blob ee45313abd8439fd25266220369ac37ce6142ea4. This documentation update records the already frozen actual four-arm contract, without adding an arm, criterion or model call. Prior historical DEV/held outcomes had been observed and motivate exploratory follow-up; they are not fresh confirmation. The source/algebra qualification below reads no actual checkpoint and runs no model.

## 1. Source and model identity

The inspected public source is qualification/wsp_pocket4_current_scalenet_20261130/ARCHITECTURE_EXCERPT.py at hepta-private-ci commit 2276725fe26a443ccc592c04f1f5c448228f0173. Its 5,293 bytes have SHA256 ea507144a8a10db71fe2692d9845c966a297f8ff6cff0801dc450a226f0faec6. The selected actual full-source snapshot has SHA256 434c0cab40491d6049b44ee74d3b7ab57b07bd2676d2a6e365a7f2caf96ae3bb.

The actual model layout has 30 F32 state tensors and 1,047,612 stored words: 17 learned parameter tensors plus 13 buffers. Three input maps feed two physical cells of width 346. The final 692-dimensional concatenation of mean and last marks is multiplied by a 692 by 64 projection. Each of three modality heads maps 64 features to 16 normalized coordinates. This is a retrieval representation model; its three modality heads are not three financial action heads.

The original actual asset loader calls strict_same_wall_option(fin.make(64)). The second price buffer therefore holds the matched perpetual American put, rather than the older finite-horizon loss channel. We call its aggregate P below, although the source variable is L and the state key is loss. E is the equity-side aggregate. These are analytic financial channels, not independently learned Call/Put logits or a calibrated posterior. The strict option function has SHA256 6aeecf6d2687b665bd7b1b2473942ce39d01ab1f9cd7c348047b4d37a394e60a.

The earlier complete zero-forward diagnostic verified both actual parents and their saved causal journals. Full and noprice parent checkpoint SHA256 values are 79afa01977a492080f97022849071cdb5af9e29abea5445a7a51301a3de1fdd3 and b454fc2115e0be1b5df7e2ac0d7a2ad2e638a178fcad989e7b7601261e267a19. Their selected steps are 2638 and 2666. No model bytes or private paths are included here.

Observed cell0 endpoint fractions across the three fixed diagnostic views were approximately 36.59%, 56.82%, 27.81% for full, and 20.60%, 50.72%, 20.17% for noprice. Cell1 had no exact endpoint words in those arrays. Every feedback signal-half entry was nonzero. Earlier PHYSICAL_FIRST interventions changed cell1 marks at the next tick. These finite observations rule out an explanation that all feedback weights are zero or all physical pathways are inactive. They do not establish that every saturated unit is harmful, that cell1 is universally unsaturated, or that attenuation will improve retrieval.

## 2. Exact source-level causal order

Let ell_t be live mass over 12 bins, r_t refractory mass, m_{t-1} the previous mark, and f_{t-1} the previous first-passage mass. For each cell the eager source computes, in this order,

E_t = exp(m_{t-1}) <ell_t,equity>,
P_t = exp(m_{t-1}) <ell_t,put>,

v_t = m_{t-1} + 0.2 f_{t-1},
p_t = 0.15 E_t/(1+E_t) - 0.25 P_t/(1+P_t),

(s_t,q_t) = inp(x_t) + fb(v_t+p_t),
m_t = 0.085 tanh(s_t),

mu_t = <ell_t,at>/max(sum ell_t,1e-8),

d_t = -0.025 + 0.04 tanh(q_t)
      + 0.08 E_t/(1+E_t)(0.45-mu_t)
      - 0.12 P_t/(0.1+P_t) + (m_{t-1}-m_t)/0.25,

f_t = <ell_t,hit(d_t)>,
ell_{t+1} = ell_t K(d_t) + 0.27 r_t reset,
r_{t+1} = r_t + f_t - 0.27 r_t.

Only m_t is appended to the output sequence. Mix.forward returns that sequence, not the final physical state. ScaleNet.feat pools the sequence and returns the fixed linear projection of those pooled marks. The actual text mask is a prefix mask; padding states after the last selected tick do not enter the pooled output.

### The terminal physical-state limit

Condition on the incoming state and the signal s_T at the last tick used by the final pooling. Change q_T only after the split into signal and physical coordinates. The emitted mark m_T is unchanged, as are all previous marks. Later ell, r, and f can change, but none is returned to the pool. Therefore the final embedding is invariant to this particular intervention for every assignment of the existing tensors, assuming finite ordinary execution.

This remains true when the intervention is in cell0: cell1 receives the unchanged cell0 mark sequence. It is not remedied by changing head, center, projection, input-map, or feedback tensor values. A direct sensitivity to this post-split final physical state requires a different graph: for example, expose a final-state statistic to the readout, emit a post-update mark, or process an explicitly defined extra step.

The quantified intervention is essential. This theorem does not prove that all physically relevant information is absent from the original input, that another set of weights cannot predict a useful proxy earlier, or that a graph change improves the actual task. The last-tick causal probe is an expected consequence of the source order, not itself a numerical bug.

### Reset timing and tied reset uses

The source uses the same reset buffer for initial live mass and for later reinjection. A reset-buffer-only edit cannot keep initial live words unchanged and change reinjection distribution: equality of the initial words forces equality of that buffer. An intervention that changes reinjection while holding initial live fixed is a distinct diagnostic graph intervention, not a standalone checkpoint edit.

For such a release-only intervention, initial r_0=0 implies no effect on ell_1. It first can change ell_2, because r_1 can contain f_0. Full can therefore first expose the change in mark_2 through E_2 and P_2. Noprice has both price buffers zero; its mark_2 still sees the unchanged f_1, so the earliest possible mark change is mark_3 through f_2. The bounds are earliest possible times, not promises of a nonzero change. Saturation or cancellation can delay visibility further.

The coefficient 0.27 is a Python constant, not one of the 30 tensors. In the pointwise block contract on states with ell=0 and r>0, first-passage mass is zero and r' = 0.73 r independently of the learned matrices. A different refractory release coefficient cannot be implemented on all such states by changing those matrices. This is a block-level, specified-domain impossibility result, not a proof that no alternate network can approximate the task on its reachable data.


### First-Passage requires a path convention, not only wall endpoints

The source includes (last-mark)/0.25 in drift and fixes the transport interval T=0.25 and volatility sigma=0.25. Interpreted in relative log coordinates, that correction is consistent with a wall whose log position moves linearly over the interval: subtracting its constant speed gives a constant relative drift. It does not establish that this is the intended observation-time semantics of the project.

If instead the new mark denotes an instantaneous wall jump at the observation time, mass must first be translated to the new relative coordinates and any mass already across the wall absorbed immediately. Diffusion then acts on the surviving mass. Equal initial and final wall positions do not imply equal First-Passage probabilities.

For a hypothetical single initial distance x=0.05, upward wall change Delta=0.1, exogenous drift zero, T=0.25 and sigma=0.25, an immediate jump absorbs all the mass: p_hit=1. A linear wall path has relative drift -Delta/T=-0.4. Substituting into the same analytic hitting formula gives

h_linear = Phi(2/5) + exp(16/25) Phi(-6/5),

approximately 0.874, strictly below one. This is an illustrative mathematical counterexample between two path conventions, not a measured error at an actual checkpoint state. The checker evaluates that scalar formula only.

The next scientific step is to establish the intended time convention from the actual model/data contract. If the linear-wall convention is intended, this example identifies no defect. If an unobserved instantaneous-jump convention is required, the graph needs an explicit jump/absorption operator or enough path information to choose the operator. When two path conventions yield the same complete visible input but require different outputs, no deterministic change of weights can satisfy both at that input. If other visible features distinguish the paths, that indistinguishability premise no longer holds.

## 3. What existing tensors can change

### Signal attenuation is a real weight edit

Partition the first 346 rows of inp and fb as signal rows and the last 346 as physical rows. Multiply the signal rows of both weights and both biases by the same kappa. At an identical incoming state and input, exact real arithmetic gives

s'_t = kappa s_t,       q'_t = q_t.

This edit touches at most 240,124 words in four existing parameter tensors. All other 807,488 words remain protected. Binary-power scales kappa=1/2 and kappa=2 are fixed in the proposed family; materialized F32 words and all protected words must still be checked, and overflow must reject the candidate.

For kappa=1/2, the magnitude of the ideal mark weakly decreases at every fixed s. This does not imply uniformly increased sensitivity. Relative to the original s, the derivative ratio is

(1/2) sech^2(s/2) / sech^2(s)
= (1/2) cosh^2(s)/cosh^2(s/2).

It exceeds one only when cosh^2(s/2) > (3+sqrt(5))/4. Near zero, halving the gain decreases sensitivity. This is why saturation counts alone cannot certify a useful edit.

The fixed-input identity is not a trajectory identity. Changed marks alter the following recurrent state, and even the current drift changes through (m_{t-1}-m_t)/0.25. Keeping the physical weight rows unchanged does not keep the realized First-Passage distribution unchanged. Any proposed benefit must retain and inspect both the mark and physical traces.

### A genuine negative control

The pos buffer is read only in the attention branch. Both actual parents use full cells, with noprice selecting full cells and zero price buffers. Negating pos changes stored tensor words but no executed mathematical expression in those branches. It is therefore a structural negative control under the same fixed eager implementation and inputs.

This is stronger than calling cell1 attenuation a negative control. Cell1 attenuation would change an active signal path and can affect retrieval even though its saved marks did not reach an endpoint. A cell1 edit would be a separate mechanism comparison, not an expected-null arm.

### The joint price projection

At the current mark readout, both price channels enter fb through one scalar coordinate per unit:

p(E,P) = 3E/[20(1+E)] - P/[4(1+P)].

Holding the other incoming coordinates fixed, any two pairs with the same p are indistinguishable to that immediate affine block. For example, p(0,0)=p(1,3/7)=0, whereas their explicit drift terms can differ. Thus the complete future state is not generally indistinguishable.

Changing only fb weights and bias cannot recover both independent price coordinates from that one projected coordinate on a domain containing such collisions. Equally, if v and p can vary independently with full span, preserving Wv for every v while eliminating Wp for every p requires W'=W and W'=0, except in restricted annihilated subspaces. Bias cancellation removes only a specified constant component.

These are conditional algebraic statements. This document has not proved that the particular example is reachable under the fixed financial bank. A real reachable-state alias certificate must bind the actual mass states and tables. Replacing the analytic equity or put buffers changes the physical model contract; it must not be disguised as a neutral readout repair.

## 4. A fixed four-condition trunk experiment

The original text proposed this family before execution. A subsequent independently reviewed owner froze exactly the four parameter conditions below before its unique actual run; the narrower observation/evaluation contract is stated here. The mathematical proof and pure checker are not evidence of the actual run's outcome.

For each original parent, retain these four conditions:

1. KEEP: complete original state.
2. SIGNAL_HALF: cell0 signal slices of inp/fb weights and biases multiplied by 1/2.
3. SIGNAL_DOUBLE: exactly the same slices multiplied by 2.
4. POS_NEGATIVE_CONTROL: negate only the pos buffer.

No head, center, physical row, price table, reset buffer, projection, input map, or other state is refitted. SIGNAL_HALF is the primary proposed repair; SIGNAL_DOUBLE is its fixed opposite log-scale comparison, not a candidate to select after DEV. POS is an engineering negative control, not a quality candidate. Every condition is restored from the original complete parent, never from the preceding edited state.

### Fixed mechanism sample and retained measurements

Use the first 32 rows, in original order, of each view's already sealed paired TRAIN cache identities. This is an explicit future sample definition; do not assume that an older 32-row causal journal uses those rows unless its full input identity is checked. Recompute actual encoders because the trunk changed. Capture incoming state, both preactivations, E/P, mark, drift, hit, live/refractory/fire and pooled features in the same pass. An instrumented KEEP pass must reproduce the qualified ordinary path before instrumented results receive a causal interpretation.

Report endpoint fractions, preactivation distributions, all raw changed-word counts, local finite responses, physical mass conservation/range checks inherited from the original source, and complete state hashes. The hypothesis is that half gain reduces observed closed-loop saturation and improves the predeclared retrieval criteria with the original readout; these are separate claims. Passing the former while failing the latter does not establish a task repair.

The opposite log-scale comparison is allowed to have unexpected behavior because its recurrent trajectory differs. Do not convert a merely local monotonicity theorem into a global trajectory or quality guarantee.

### Equity/put paired probes

At frozen incoming states from the three effective signal conditions, use paired multiplicative perturbations E -> (1 +/- 1/8)E and P -> (1 +/- 1/8)P, one channel at a time. Probe tick 0 and the last selected tick, recording coincident selections rather than silently choosing a different tick. Keep the other channel, previous mark, previous fire, physical mass, and drive identical for each local comparison.

These are local diagnostic activation interventions, not extra checkpoint candidates and not altered payoff tables. Evaluate the original rec/mark/drift expressions with complete work accounting. Because feedback rows have mixed signs, do not require the mark change to have the same sign as E or the opposite sign as P. In exact arithmetic dp/dE>0 and dp/dP<0 for nonnegative E and P, but multiplication by W and recurrent continuation do not preserve a universal scalar ordering. Noprice E=P=0 gives a useful exact zero-direction control for these multiplicative probes.

A matched pair means identical states, coefficients, timing, and measurement rules. It does not mean that the two channels have equal magnitudes or interchangeable financial meanings.

### Reset and terminal timing controls

Use two fixed reinjection-only distributions

reset_minus = (7/8)e_4 + (1/8)e_3,
reset_plus  = (7/8)e_4 + (1/8)e_5,

while holding the original initial live=e_4. Both are nonnegative unit-mass distributions. They are opposite adjacent-location interventions, rather than an invalid signed perturbation of a one-hot vector.

For each signal condition and each view, compare the reset trajectories with that condition's original reinjection trajectory. All full marks before tick 2 must be identical; all noprice marks before tick 3 must be identical, subject to a qualified implementation preserving the unchanged operations. Differences at the bound are recorded, not forced. A separate post-split final-physical probe q_T plus or minus (1/8) times the all-ones vector is an expected-null readout control even if the final physical state changes. These hooks must not be represented as checkpoint-only operations.

### End-to-end evaluation and acceptance

The actual frozen four-arm owner uses the same original 2048 TRAIN pairs only for feature/embedding capture and mechanism diagnostics. It computes no TRAIN loss, rank metric or selection. It evaluates every fixed arm on both DEV and historically observed held with the unchanged original collect/six functions. KEEP and POS recompute the entire encoder and head on all three splits and must match the original complete index/feature/embedding words. All planned conditions and failures remain in the report; no best attenuation direction, center or head is selected.

Both historical DEV/held sets are evaluated for all science arms under their predeclared names. The previously used DEV gate may be recorded for SIGNAL_HALF, but these reused sets provide descriptive evidence, not fresh confirmation. An engineering-negative-control mismatch invalidates the affected implementation qualification; it cannot be treated as a scientific improvement. A quality failure does not authorize a new scale, layer, row subset, or readout refit within this family.

The actual owner does not execute the additional equity/put, reset or terminal-physical diagnostic interventions described above. Those remain separate proposals. Its only observational hooks retain already occurring TRAIN cell inputs and marks for each view's first32 rows; they do not expose E/P, preactivations, drift, hit or live state. The four-condition family has no optimizer. Actual encoder, transport, head and diagnostic calls, unsuccessful prefixes, host CPU/wall and all materialization costs must be counted. This proposal does not invent a runtime estimate or claim a resource admission that has not occurred.

## 5. Closed-form cross-modal residual distillation

The failed CCA edits motivate a distinct prospective method, not an amendment to the frozen thirty-program study. CCA optimizes a regularized correlation/Rayleigh construction. The original objective is normalized six-direction InfoNCE, with three pairwise score matrices and six cross-entropies. Those objectives are different.

Let X_j be the fixed original TRAIN hidden features minus the original center, W_j the original 16 by 64 head, and Z_j = X_j W_j^T its raw outputs. Let O_j = N_epsilon(Z_j) be the already source-bound normalized outputs. Define the frozen cross-modal teacher

Y_j = (O_k + O_l)/2,      {j,k,l}={0,1,2}.

The average is not renormalized: opposing teacher rows legitimately produce a small or zero target. No external labels or better teacher have been introduced.

A safer scale-aware residual target than direct unit-target replacement is

R_j = gamma a_j (Y_j-O_j),

where gamma is predeclared and a_j is a predeclared positive TRAIN-only raw-output scale, for example the root mean square of the original row norms. Its computation is additional readout work unless exact raw outputs are already retained. A zero/nonfinite scale must fail, not trigger a tuned fallback.

With the old center fixed, solve

min_D  ||X_j D - R_j||_F^2/n + lambda ||D||_F^2,

where D is 64 by 16 and lambda>0 is fixed before outcomes. The unique exact solution is

D* = (X_j^T X_j/n + lambda I)^(-1) X_j^T R_j/n,
W'_j = W_j + D*^T.

The inverse notation denotes a solve, not a requirement to form a numerical inverse. The chosen quadratic objective at D* is no larger than at D=0. This certifies that surrogate only. It does not certify InfoNCE, ranking, generalized NDU, or any unseen data.

If all three original normalized views already agree on every paired row, then every R_j is zero and D*=0. This residual construction therefore does not invent a unit-scale shrinkage merely because the original head norm is large. More generally it can denoise disagreements, reinforce shared errors, or discard useful distinctions. There is no guaranteed benefit from calling the target a teacher.

A small independent future comparison could predeclare gamma=+1/8 and gamma=-1/8 with the same positive lambda and KEEP, where the negative sign is an anti-alignment comparison. Those choices are suggestions for a separately frozen family; no actual matrix or quality result has selected them. No such solve has been run here.

### Affine heads and the center representability condition

For a desired affine readout z = W h + a, the existing bias-free head plus center realizes it exactly in real arithmetic if and only if

W c = -a.

The output bias a must lie in the column image of W, a subspace of R^16. It is not a condition that a belong to the row space in R^64. If W has full row rank, every 16-dimensional a is representable. Among centers nearest to c_0, the minimum-norm correction is

c* = c_0 - W^+ (a + W c_0),

provided the residual lies in the image. A rank-deficient W can reject an otherwise legitimate affine target. Near-singular heads may require huge center corrections. Casting both W and c to F32 and computing W(h-c) can introduce cancellation; exact real representability is not F32 word equivalence.

An augmented regression can fit a residual affine offset d using [X,1]. After materializing W', one must still solve W'(c'-c_0)=-d and verify the actual stored forward. A fixed-center residual regression avoids that extra representability and cancellation problem, and is the simpler first comparison.

### Head scale and normalization

The actual heads have large Frobenius norms. A unit-scale regression target must not silently receive an arbitrary unit convention while its anchor is thousands in Frobenius norm. The residual target above declares its scale explicitly; this is not proof that a particular scale is best.

In ideal arithmetic a common orthogonal rotation of all modality outputs preserves epsilon-clamped normalized similarities, including zero vectors. Positive scaling preserves a nonzero normalized vector when both its original and scaled norms are at least epsilon. Neither property promises F32 identity after new matrix materialization. A real candidate must retain raw output norms, epsilon cases and exact stored parameters. Finite candidate or convex-surrogate optimality is not global neural-network optimality.


### Why a common gauge must be aligned before interpolating heads

Let all three heads be W_j, and consider the jointly sign-flipped family -W_j with unchanged centers and trunks. In exact arithmetic every output is negated, so every cross-view dot product after epsilon-clamped normalization is unchanged. Yet the unaligned midpoint (W_j + (-W_j))/2 is the zero head in all views.

For two paired rows represented by e_1 and e_2 in every view, the original cross-view score matrix is the identity. At positive temperature tau its per-query contrastive loss is log(1+exp(-1/tau)), while the zero-head midpoint gives log(2) and loses all instance separation. Thus interpolation between two equivalent parameter gauges need not preserve the function or quality.

A common Procrustes alignment removes this particular global orientation ambiguity before interpolation; it is not a guarantee that every aligned midpoint is useful. The actual common16-dimensional rotation and F32 head materialization remain approximate operations requiring evaluation. Consistent hidden-unit permutations also give familiar exact-real symmetries under appropriate transformations of every incident tensor, but changed F32 reduction order need not be bit-identical. No additional hidden-permutation experiment is proposed or executed here.

## 6. Relation to state representation, Belief, Q and NDU

The earlier Renewal graph family has explicit state features, a Belief readout, continuation actions and exact finite-graph utility. Its fixed-graph native B/Q repairs and oracle certificates do not make the current ScaleNet retrieval heads acquire those semantics.

The source analysis here identifies two distinct representation questions: can an existing path carry a more discriminating signal, and is the target quantity downstream of an unobserved physical update? A gain edit addresses the first. Exposing final live/refractory/first-passage state addresses the second by changing the graph. Neither an equity price nor an option price is automatically a calibrated Belief state.

For a claim about continuation Q or global NDU in this model, one must first specify its actual actions, transition law, costs, terminal utility and admissible state/readout contract. Retrieval R10, MRR, correlation and InfoNCE cannot substitute for that objective. The useful present result is an explicit set of possible edits and scoped impossibility statements, with a falsifiable experiment rather than a claim that all requested scientific blockers have closed.

## 7. Verification scope

The accompanying checker only parses the hash-bound public class excerpt and verifies finite rational/algebraic consequences: source order and discarded final state, inactive pos branch, signal-row scaling, a price-projection collision with different drift, the moving-wall versus instantaneous-jump distinction, the fixed release coefficient, reset dependency timing, an affine-bias obstruction and a tiny anchored-ridge certificate. It executes no model definition, imports no NumPy or Torch, reads no actual checkpoint and creates no random sample.

A PASS of those checks is evidence for those stated structural and algebraic claims. It is not an execution of the proposed four conditions, a model-quality result, a library-function proof, or a certificate that an abstract example is reachable in the actual physical model.
