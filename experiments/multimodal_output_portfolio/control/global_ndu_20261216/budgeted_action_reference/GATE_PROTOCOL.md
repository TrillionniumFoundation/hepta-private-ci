# Frozen engineering gate for the budgeted four-neuron actor

## Status and identity

This is a candidate execution protocol. The verifier sources have passed a
standard-library AST parse only. No Torch import, rollout, replay, backward,
likelihood-ratio evaluation, training, random sampling, or new gate execution
has occurred for this candidate. The earlier three-step graph has a separate
passing receipt; that receipt does not validate this 147-parameter actor.

The existing model, original README and fixtures remain unchanged:

| File | Git blob |
| --- | --- |
| budgeted_four_neuron.py | 39a098712a83959c9484a92588299a60b7d1aa37 |
| README.md | c38c51dc38e53723b7971ba2fa0385043e271b71 |
| fixtures.json | 52fbc425165c81c91a213c2ae9b6fb0bf3778cad |

New verifier sources, frozen before any Torch execution:

| File | Lines / bytes | Git blob | SHA-256 |
| --- | --- | --- | --- |
| actor_verifier_checks.py | 300 / 18457 | 5a332d4596fff3d702c4f49743a30a72b00cbf33 | ca3adf01e0e8757217cd0dbd92e235e84f3d31bb41c99b9ec25daf90317af524 |
| verify_budgeted_actor.py | 198 / 11647 | f8317f91415daedb304cf758210f00db0bc82428 | 52c7b7a2706130c5a3c5d64fc25323932b253140d92efa29401d718b2f939254 |

The 498 source lines are split between numerical checks and the driver/rejection
stage. Neither file modifies the model or the earlier primitive implementations.
The driver also pins the initial-gap bridge/kernel, partition utility and both
polynomial files by their reviewed Git blobs before importing the checks.
It records all eight pinned inputs plus the two new sources and this protocol
before and after execution. An external workflow manifest must freeze the new
verifier and protocol identities as well; a before/after equality check alone
does not establish which implementation was approved.

Place the three new files alongside the unchanged actor and fixtures in
global_ndu_20261216/budgeted_action_reference under the control directory.

This pre-execution v2 adds failed-stage trace and latest VJP/FD context, safe
labels for nonfinite diagnostic numbers, and an explicit package import after
inserting CONTROL so an isolated Python -I launch does not need the script
directory on sys.path. No fixtures, formulas, tolerances or case counts changed.
The earlier verifier candidate never imported Torch or executed a gate.

## Root, profiles and deterministic inputs

There is one fixed prompt [-0.4, 0.7], 147 parameters from the original arithmetic
initializer, and no RNG. All eight action/N/U histories and both supplied-base
profiles are those in the unchanged fixtures. Complete histories are engineering
inputs, not IID observations or a population-performance experiment.

The four replay cohorts are kept separate:

| Cohort | Histories | Profile |
| --- | --- | --- |
| Default | STOP; T,STOP; T,T,T; A,I; V,STOP | B=14, H=4 |
| Horizon only | T,T,T,T | B=20, H=4 |
| Zero horizon | Empty | B=14, H=0 |
| Init/decoder budget only | Empty | B=4, H=4 |

The root center is fixed at zero for every check. Each cohort uses its own
profile.reward_bounds(): [-0.24,1] for H=4 and [-0.04,1] for H=0, subject only
to represented F64 evaluation of those formulas. No LR average mixes different
budget profiles or action classes. The static STOP comparison uses the default
profile and the same center. Etas are fixed at 0, 0.7 and 3.

The two supplied-base profiles are the original default two-path case and the
B20 four-T case. They test deterministic sample/replay agreement. The selected
bases are not claimed to be IID draws and do not test Monte Carlo unbiasedness.

## Eight execution stages

The driver emits one completed stage per replay cohort (four), one per supplied
base profile (two), one static STOP comparison, and one rejection stage.

### Budget, fees, calls and state

The ledger checks reconstruct every integer debit independently from fixed
costs, with a decoder reserve transferred to spent once. They verify all
before/after policy/action/decoder ledgers, legal masks, policy features,
fee discounts, terminal discount, physical-duration sum and terminal reason.
STOP includes its real policy call and fee. Forced horizon/budget termination
has neither a policy call nor an invented selected STOP factor.

The four terminal heads are checked against the declared mean/product surrogate.
The scalar return is reconstructed from that quality and the full fee timeline.
Actual cached encoder calls are separated from per-trajectory deployment
accounting. The default five-history batch has one cached encoder call and five
modeled deployment encoders, ten policy evaluations and seven resets.
The B20 path finishes at H with four remaining units, enough to afford another
policy plus TEXT refinement; this isolates the horizon guard.

State snapshots must retain unselected tensor identities. First visits use the
parameterized initial gap, whose physical Jacobian is nonzero in the fixture.
A visited gap is the fixed observed U, with zero later direct gap Jacobian.
The same barrier tensor is shared across visits. Last counts are observations,
not cumulative totals. These tests do not assert sufficient-state structure for
a general external task.

### Independent score and payoff reconstruction

For every replay cohort, every eta and all 147 parameter coordinates, compare

    mean(exp(-eta*R) * partial_R
         + u_eta(R) * (policy_score + selected_reset_score))

against the public degree-one partition-utility VJP. Here u_0(R)=R and
u_eta(R)=-expm1(-eta*R)/eta. The forward is also compared with the mean of the
independently evaluated transformed rewards.

The ordinary raw payoff Jacobian and logit/physical Jacobians use Torch's
standard differentiable operations. Categorical scores are independently
assembled as J(logit_selected)-sum_j p_j J(logit_j), with a separate stable
NumPy softmax. Reset scores come from the pinned NumPy five-coordinate formula,
pulled back through the five physical Jacobian rows. The bridge's custom VJP
is not used to construct that expected reset pullback.

This is an independent assembly check of the Torch bridge and complete graph;
it is not another independent derivation of the NumPy law. The earlier Decimal
reflection-density gate supplies that separate kernel evidence.

The complete conditional joint score is also compared directly. Each selected
policy factor, including voluntary STOP, appears once; only the selected
channel's reset density appears once. No law term is multiplied by four heads.
All 147 coordinates are compared, allowing structurally valid zeros.

One fixed N=0 TEXT event additionally checks direct S_b at fixed (g,mu,sigma,t)
equals zero. The full derivative with respect to its shared barrier tensor is
compared with

    S_mu * .015 * (1-(mu/.3)^2)
    + S_t * .0025 * s_t * (1-s_t),
    s_t=(t-.8)/.05.

This nonzero chain proceeds through drift and interval duration; it does not
contradict the zero direct coordinate partial.

### Fixed-history LR central differences

For each of the four cohorts and each eta, freeze all action/N/U coordinates
and the original joint log density ell0. Recompute the complete graph at each
parameter perturbation and evaluate

    mean(exp(ell(theta)-ell0) * u_eta(R(theta))).

Its central finite difference is compared with the full VJP dotted with each
of three normalized deterministic directions: all positive, alternating signs,
and signs from index.bit_count() parity. Every direction contains all 147
coordinates. This is directional coverage, not 147 separate coordinate finite
differences or a basis spanning the parameter space.

Both h=1e-5 and h=5e-6 must satisfy the fixed tolerance, giving 72 central
difference pairs. Both values are reported; improvement when halving h is not
required because roundoff can dominate. The checks never use ordinary
sample-forward finite differences, resample categorical decisions, or treat
a changed stopping history as the same common-coordinate path.

### Supplied-base replay and deterministic STOP

Each supplied-base run is frozen to canonical action/N/U histories and replayed
at the same parameters. The expected action sequences and terminal reasons,
rewards, complete log densities, terminal heads/gaps, timing/ledgers and full
utility gradients at all three etas must agree. Replay has zero sampling calls;
all observed count/gap tensors are detached.
The categorical inverse-CDF comparison uses represented F64 weights. These
gradient checks concern the declared smooth real-law log density, not an exact
derivative of the quantized sampling program itself.

The independent static STOP API has init/decode only, zero policy/reset calls
and zero joint log density. Its raw reward exceeds the learned STOP path by the
fixed policy fee, and their raw payoff Jacobians are equal. For eta>0, transformed
path derivatives differ with weight ratio exp(eta*fee_policy); equality of raw
payoff derivatives is not equality after the exponential transform. The full
law gradients are separately evaluated and differ in the fixed fixture.
Float comparisons use declared tolerances, not a bitwise equality claim for
subtracting a decimal policy fee.

### Domain and first-order contract

The rejection stage has 44 domain cases and two create_graph=True cases.
It covers unfunded reserve; nonpositive init/policy/refine/decoder costs;
negative/nonfinite prices; invalid discount, horizon and boolean budget;
noncanonical/illegal/missing/extra actions; bad count and gap; STOP extra fields;
uniform endpoints; nonfinite normal and nonpositive exponential; gradients on
each base; malformed or empty M/H shapes; parameter/prompt shapes and dtypes;
and a gradient-bearing prompt.

The two higher-order cases require the declared first-order error from the
reset-density bridge and the full public partition utility. Raw static neural
operations are not claimed to reject every possible Hessian request by
themselves. The driver rejects Python -O, which would disable assertion checks.

## Numerical acceptance and execution record

Raw values, replay agreement and independent full-vector VJPs use absolute
tolerance 2e-11 and relative tolerance 2e-9. LR finite differences use absolute
3e-6 and relative 3e-4. The N=0 full barrier derivative and the static/full-law
differences have explicit nonzero fixture thresholds in the source.
No all-147-nonzero condition is imposed.

The intended environment is exactly Python 3.12.16, NumPy 2.4.6 and
Torch 2.14.1+cpu; the driver rejects a different version tuple. Torch threads
are set to one. The reviewed workflow must also impose its CPU/wall/memory
limits and standard BLAS thread environment before running. This candidate
does not claim those external supervisor limits have already been exercised.

Invocation after workflow approval, from the frozen checkout:

    python experiments/multimodal_output_portfolio/control/global_ndu_20261216/budgeted_action_reference/verify_budgeted_actor.py --output /fresh/task/path/verification.json

The output must be new. The driver saves running metadata, each successful
stage, complete detached traces, physical Jacobians, analytic scores, 147-vector
gradients, directions and both finite-difference steps. On error it retains
earlier stages and available current-stage trace/latest VJP/FD context, exception
type/message/traceback and final source identities. Nonfinite diagnostic numbers
are explicitly tagged instead of causing the failure JSON itself to be lost.
The driver exits nonzero. No failed receipt is overwritten or silently retried.
Stdout gives a small summary; the complete JSON is the deliverable.

Passing would establish this bounded engineering contract only. It would not
establish learned improvement, natural text/audio/image/video generation,
unbiasedness of the scripted histories, native HIA integration, measured
compute efficiency, a uniform floating-point error bound, or global optimality
of the bounded categorical policy class.
