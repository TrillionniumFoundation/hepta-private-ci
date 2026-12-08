# Q32 NDU certificate kernel — source-only profile v1

## 1. What this package certifies

This is a new, isolated, standard-library-only Rust verifier and allowed-action compiler. It does not load a checkpoint, propose weights, train a model, run a neural forward pass, solve a Bellman system, or modify any evaluation law. Its typed inputs contain an independently registered reference problem and a separate proposal. The result is a complete list of local residuals and permitted actions, together with any specifically requested policy certificate.

There are four deliberately distinct profiles:

| Profile | Evaluation operator | Certificate conclusion |
|---|---|---|
| `ClippedSingleSuccessorDagV1` | Original Q32 nearest-even multiplication, integer addition, then clipping; at most one discounted successor per action | Any policy choosing every allowed action dominates the registered floor. Complete proposed value vectors are independently checked, and strict root improvement uses the resulting Q32 values. |
| `ExactDyadicRatioV1` | Exact cross-products of registered Q32 numerator/denominator quantities | Each admitted positive-denominator ratio reaches the registered threshold. |
| `ExactDyadicTransientV1` | Exact dyadic linear operator, possibly with reset edges and row sums other than one | A common positive weight vector and strict contraction plus a reward residual certify transience and a value floor for every complete allowed policy. |
| `ExactDyadicIrreducibleRateV1` | Exact row-stochastic dyadic transition matrix; deterministic positive holding times | Potential inequalities and a separately checked selected-policy strong-connectivity witness certify a reward/time lower bound and additive resource/time upper bounds. |

Only the first profile transcribes the existing clipped Q32 utility arithmetic. The other profiles use exact mathematical products and sums of dyadic inputs. They are **not** an undocumented stochastic extension of the old rounded backup. No F64 input is accepted or silently rounded into a Q32 law.

All four profiles are sufficient-certificate interfaces. Failure of a particular floor, potential, weight vector, or allowed-action intersection does not establish that all beneficial policies or all weight edits are impossible.

## 2. Source authority and the exact scope of reuse

The existing reference files were read in full from the recovered source tree:

| Original path within the source snapshot | Bytes | SHA-256 |
|---|---:|---|
| `codex-rs/hepta-ndu/src/fixed.rs` | 935 | `f400db811f757422339f5800de2451a7250bc582726c70c617138461ea52ead2` |
| `codex-rs/hepta-ndu/src/recursive.rs` | 5,219 | `8f5b71cbbc217d4b07a0d4797944eedf5d3c3bd3884cd6fbcb304a48318102fb` |

`fixed.rs::mul_q32_ties_even` forms the signed i128 product, takes its magnitude, divides by `2^32`, rounds a half case to an even quotient, restores the sign, and rejects a result outside i64. `recursive.rs::evaluate_recursive_utility` uses

\[
U_k=\operatorname{clip}_{[\ell,u]}
\left(r_k+\operatorname{RNE}_{Q32}(\gamma_k U_{k+1})\right),
\qquad 0\le\gamma_k\le1.
\]

It requires the instantaneous reward and terminal value to be within the registered clipping interval. Its implementation is a finite scalar path, not a stochastic multi-successor Bellman backup and not a learned FBSDE.

The new `mul_q32_nearest_even` is an arithmetic transcription with additional checked arithmetic. The DAG profile extends the **same single-successor operation** to a finite collection of alternative actions and checks the complete legal-action graph for acyclicity. It does not inherit the old path receipt schema, its evidence digest, its event-sequence authority, or its qualification result. The new maximum state count is its own declared resource bound; it is not the old path horizon of 512.

The exact original paths and pins are included as source authority; repository-backed original files are not duplicated in the deliverable archive. The qualification owner reads their complete bytes only for pre/post identity checks. This package neither imports nor runs their old tests. All actual model and financial-objective bindings remain outside this source-only deliverable.

## 3. Authority, identity and data types

`Q32` is a signed i64 raw word. A raw word `x` represents `x / 2^32`. This format has one zero: it does not have an IEEE signed-zero distinction, NaN, or infinity. Conversion from a floating probability, utility, or time is outside the API and requires an independently justified new input profile.

`Binding` contains a profile tag; nonzero objective, reference-law, units, source-profile and external-outcome digests; a complete ordered vector of nonzero, distinct state digests; and an optional parent-checkpoint digest. `ProposalBinding.reference` must equal this entire object. The candidate-checkpoint ID is separate. Consequently a model-side proposal cannot change the reference object through the proposal API.

Digest equality does not authenticate a caller. The caller that constructs `Reference` must verify the full original input bytes, law, units, objective, rewards, costs, complete state identity and policy measurement source independently. None of the pure functions implements a hash or checks a filesystem. A candidate is never permitted to provide replacement rewards or transitions in its proposal fields.

Every report explicitly says either `Unbound` or `OwnerSuppliedIdentitiesOnly`. Even two nonzero checkpoint IDs do not imply that a checkpoint was parsed, that a weight budget was met, or that any native policy agreed with the submitted action vector. There is no stronger model-attestation enum in this version.

The fixed caps are 16,384 states, 16 actions per state, 262,144 total actions, 1,048,576 total edges, and eight additive rate or per-action guard axes. The typed caller is responsible for bounded decoding before constructing potentially large vectors. The kernel checks dimensions and aggregate caps before the corresponding numerical work, but it is not a hostile-input binary parser.

Action IDs are u32 and are unique within a state. Repeated edges to the same child are allowed and are counted separately. Input order is retained in residuals and allowed-action lists. Terminal boundary states have no actions. In linear profiles, a state has at least one declared action; an empty transition row is allowed in the transient profile but not in the exactly stochastic rate profile.

## 4. Arithmetic, residual scales and failure semantics

All numerical i128 multiplication, addition and subtraction go through checked helpers. Absolute value, negation and narrowing also reject overflow. No wrapping or saturating result is used as evidence. Counter additions and graph extent arithmetic are checked too.

For raw Q32 words `a,b`, an exact product `a*b` represents a value with denominator `2^64`. Adding a Q32 reward to such a sum requires the exact raw lift `reward * 2^32`. The code never accidentally adds quantities at different scales.

| Output | Raw denominator |
|---|---:|
| Clipped DAG floor slack, actual gain, hard per-action guard slack | `2^32` |
| Ratio cross-product slack | `2^64` |
| Transient contraction and reward residual | `2^64` |
| Rate reward and additive-cost potential residual | `2^64` |

Public verification functions return `Result<Verified<T>, Failure>`. `Ok` means the reference is well-formed and the requested computations were checked; it does **not** mean every reported inequality or policy passed. A divergent reset may therefore produce a successful verification call containing a negative contraction residual, an empty allowed set and `selected_policy_certified = Some(false)`.

Malformed inputs, value-equation mismatches, identity substitutions and arithmetic overflow return `Err`. A failure contains `observed_work_prefix`. Arithmetic counters include an attempted checked operation that refuses overflow; equation counters count evaluated equations even if equality then fails. These are operation observations, not elapsed CPU or a claim that every operation succeeded. Process termination before a receipt is complete must be reported by the outer owner as incomplete work.

## 5. Rounded clipped DAG proof

Write `B_a(v)` for the exact declared operation. For a nonterminal action with successor `j`,

\[
B_a(v)=\operatorname{clip}_{[\ell,u]}
\{r_a+\operatorname{RNE}_{Q32}(\gamma_a v_j)\}.
\]

For a stopping action without a successor, the continuation is zero. True terminal boundary states instead have a fixed registered value and no action. Instantaneous rewards, floors and supplied values must lie within the fixed clipping range, matching the admitted domain of the original recursive implementation.

Multiplication by nonnegative `gamma`, nearest-even rounding on an ordered integer lattice, addition of a fixed reward, and clipping to an ordered interval are each monotone. Their composition is monotone, even though it need not be strictly monotone. In particular, a strictly positive reward change can disappear under rounding or clipping.

The verifier builds the directed graph of **every declared successor**, including a zero-discount edge, and uses Kahn's algorithm to prove a DAG. This rejects some semantically harmless zero-weight cycles conservatively. It never treats a potentially cyclic graph as a DAG merely because the submitted policy avoids the cycle.

For a registered floor `L`, it reports every `B_a(L)-L_s`. An action is allowed exactly when this residual is nonnegative and every registered hard per-action gate passes. A terminal boundary is admissible exactly when its fixed value is at least its floor. If a complete policy chooses allowed actions, reverse induction on the independently checked DAG gives

\[
V^\pi_s\ge L_s\quad\text{for every state.}
\]

This is a sufficient actionwise certificate. It is not necessary: a policy may have a negative local floor residual but obtain compensating improvements at descendants. No necessity or global no-go is inferred from a negative residual.

The baseline and optional candidate supply full action and value vectors. The verifier checks every local equation using the complete supplied vector, the same original backup and the fixed terminal values. Acyclicity implies these equations have a unique solution, so a second reverse dynamic program is unnecessary. Every state is checked, including states unreachable from the registered roots.

Actual retention is compared against the independently checked baseline values. `actual_all_states_at_least_floor` and `floor_actions_realized` are separate flags. A candidate outside the sufficient floor-action family can still receive a valid exact retention and root-improvement result. The latter also requires all selected hard guards.

Root strictness is based on the final checked Q32 values. Supported owner-frozen policies are `ReportOnly`, strict improvement at every registered root, or nondecrease at every root with at least one strict increase. `ReportOnly` alone makes no improvement claim. The package does not silently replace one of these policies by a weighted root average.

## 6. Exact ratio proof

Let the measured candidate ratio be `N/D` and the registered threshold be `N_t/D_t`. Both `D` and `D_t` must be strictly positive. Then

\[
\frac ND\ge\frac{N_t}{D_t}
\iff ND_t-N_tD\ge0.
\]

The verifier performs exactly those two i128 products and their checked difference. Negative numerators are legal. Zero or negative denominators reject the entire call rather than introducing an arbitrary sign convention.

A Q32 threshold `rho` is represented by `(rho_raw, ONE)`; a comparison against an existing dyadic ratio uses its numerator and denominator directly. A larger numerator need not mean a larger ratio when the resource or time denominator also changes. The qualification fixes such a reversal explicitly.

This profile proves a ratio of the registered aggregate quantities. It does not identify `E[R/T]` with `E[R]/E[T]`, prove positivity of a random denominator from its mean, or authenticate the measurement process. If renewals change both reward and cycle length, both quantities and their evidence must be supplied by the independent evaluation law.

## 7. Exact transient/reset proof

The input is an exact nonnegative dyadic linear system

\[
V^\pi=r^\pi+P^\pi V^\pi.
\]

Rows may sum to less than, equal to, or more than one. An individual edge lies in `[0,1]`, but no row normalization is inferred or performed. A row with no outgoing edges is permitted. Reset edges may return to earlier states, so the graph is not required to be a DAG.

The proposal supplies a common vector `w>0` and `0<=kappa<1`. For each state/action, the compiler checks

\[
P_a w\le\kappa w_s,
\qquad r_a+P_aL-L_s\ge0.
\]

For any complete policy choosing allowed actions, the weighted sup norm satisfies `||P^pi||_w<=kappa<1`. Therefore `I-P^pi` has the convergent nonnegative inverse `sum_{k>=0}(P^pi)^k`, and

\[
V^\pi-L=(I-P^\pi)^{-1}(r^\pi+P^\pi L-L)\ge0.
\]

These statements remain valid for a reset cycle. They do not follow from a positive reward residual alone: `P=[1],r=[1],L=[0]` has a positive residual but no finite fixed point and cannot satisfy the strict contraction certificate. A failed chosen `w,kappa` proves only that this certificate was not obtained, not that the chain is necessarily divergent or that another policy is impossible.

The kernel does not solve for `V`, `w`, `kappa` or `L`. The registered floor is not editable through the proposal. Hard guards are additional per-action tests. They are not automatically certificates of accumulated lifetime cost; that would require a separately registered cost operator/potential profile.

## 8. Exact irreducible reward/resource rate proof

This optional profile uses a finite row-stochastic Q32 chain. For every declared action, the sum of all edge weights is checked to equal exactly `ONE`. No tolerance and no renormalization are allowed. The holding time `tau(s,a)` is a deterministic, strictly positive Q32 quantity per visit. The finite state/action set then bounds times away from zero and above. More general random holding-time laws are outside this minimal profile.

The reward is the registered deterministic per-visit value `r`. For target rate `rho` and a proposed bias potential `h`, allowed actions satisfy

\[
r-\rho\tau+Ph-h\ge0.
\]

For an additive nonnegative resource or risk cost `c_j`, ceiling `B_j` and potential `k_j`, they also satisfy

\[
B_j\tau-c_j-Pk_j+k_j\ge0.
\]

All products are exact dyadic values, with no rounded Bellman iteration. The `Risk` label is admitted only for a registered additive long-run risk rate. It cannot stand for CVaR, a probability of ruin, an adversarial uncertainty set or a nonlinear tail-risk constraint without a different theorem and profile.

For the **selected** complete policy, the verifier builds its positive-edge graph. A forward traversal and a traversal of the reversed graph from state zero must both reach every state. The report retains the full reached vectors and original directed edge/edge-index witnesses for each traversal parent. This is a constructive proof of strong connectivity and hence irreducibility. Periodicity is permitted; no false aperiodicity assumption is made.

Let `nu` be the unique stationary distribution of that selected finite irreducible chain. Multiplying the reward inequalities by `nu` cancels the potential terms because `nu P=nu`. Strictly positive holding times give `nu tau>0`, so

\[
\frac{\nu r}{\nu\tau}\ge\rho,
\qquad
\frac{\nu c_j}{\nu\tau}\le B_j.
\]

For this finite deterministic-reward/time Markov model, the usual empirical visit-frequency limit gives the same long-run reward/time and resource/time rates from any initial state, even for a periodic chain. No stationary vector is computed by this implementation.

Nonempty local allowed sets alone do not imply that every policy assembled from them is irreducible. The compiler therefore reports local compatibility separately from `selected_policy_certified`, which requires both all selected inequalities and strong connectivity. A disconnected selected policy remains uncertified by this profile even if its particular rates would happen to satisfy the bound.

## 9. Connecting to a shared-head edit without changing the theorem

The compiler supplies per-state action IDs and exact residuals. A shared `(H, legal_mask)` policy may choose a common action only from the intersection over **all** members of its equivalence class. Additional cross-mask score compatibility, linear-head feasibility, stored-word radius constraints and typed model protection are separate checks. The current kernel does not claim any of them.

A Gamma or typed-edit controller may use these sets as a sufficient target family. It must then independently derive actual actions from the stored edited checkpoint and reverify the selected actions under the same frozen reference law. A failed Gamma or a negative local certificate does not establish that every return-improving or NDU-improving policy is impossible.

The parent checkpoint, external reference law, objective, state identity, units and observed outcome must remain frozen. Updating a learned first-passage law or belief table cannot simultaneously redefine the evaluator to that edited law without being reported as a different study. The same restriction applies when a model proposes reward, cost, renewal or holding-time estimates.

None of these four profiles is a general FBSDE or the entire production NDU policy. A sixteen-root average of a finite graph is not thereby a global NDU objective. Nonlinear scalarization, changing risk exposure, reset laws, observation semantics and production model binding need explicit additional contracts.

## 10. Fixed new qualification and its limits

The eight methods in `qualification_cases.rs` use handwritten binary-exact constants and complete manufactured references. They do not load actual checkpoint/world files. There are exactly 25 verifier calls: eleven successful well-formed computations and fourteen deliberate malformed-input rejections. Some successful computations intentionally contain failed policy certificates. There are also seven direct RNE helper calls and three deliberate checked-i128 overflow calls. These helper calls are separately counted, not hidden in the 25.

| Method | Fixed distinguishing cases | Expected result |
|---|---|---|
| 1. Q32 rounding | Signed half-ulp ties with even/odd quotient; exact negative endpoint; overflowing result | Six exact results, one narrowing rejection; seven helper calls |
| 2. DAG subsolution | Two-state graph with strict gain; three-state example with root floor residual `-1/4` and descendant gain `1/2` | Both full value certificates pass. In the second, the root gain is `1/4` although the sufficient actionwise floor test fails. |
| 3. Plateaus | Clipping erases a reward increase; separate no-clipping-change example has child raw value `0→1` and root discount `1/2` | Neither root strictly improves. The second is a true RNE half-ulp plateau. A forged full vector is rejected. |
| 4. Ratio | `1/1`, `(11/8)/2`, `(3/2)/1` against 1; nonpositive denominators | Allowed IDs 0,2; reversal preserved; three malformed denominators rejected |
| 5. Reset | Two-state weighted contraction with reset; self-loop `P=1,r=1`; invalid kappa/w | Stable certificate passes; divergent example is well-formed but uncertified; two malformed certificates rejected |
| 6. Long-run rate | Alternating chain; costly action; locally allowed disconnected self-loops; zero time; wrong row mass | Only full irreducible, resource-safe selection is certified; two malformed inputs rejected |
| 7. Authority | Law/objective/state-order replacement; duplicate identity; fake parent/candidate IDs | Four rejections; fake nonzero IDs remain only owner-supplied IDs, never actual model verification |
| 8. Arithmetic/graph | i128 add/sub/mul overflow; cycle; duplicate action ID | All deliberately invalid operations/graphs refuse |

The fixtures distinguish numerical facts from well-formedness. In particular, the self-loop divergence and disconnected chain are not expected to crash or return a malformed-input error: their full negative/failed certificate reports are the evidence under test.

The qualification CLI exposes only these fixed methods. It writes a complete Debug trace, an exact-count result, performs full readback and fsync, and uses a create-only output directory. It does not expose an actual-data execution command. The outer one-shot owner is responsible for resource limits, compiler/source identity, full child exit/receipt, output extent and cost accounting. Qualification PASS cannot be asserted until that owner and its original terminal receipt also pass.

This is a new qualification. It does not rerun or inherit the old 48 readout controls, 58 bias controls, synthetic Q24/CAS tests, original model studies or prior F64 policy sweeps. At this source-only stage all eight methods and all 25 verifier calls remain unexecuted.
