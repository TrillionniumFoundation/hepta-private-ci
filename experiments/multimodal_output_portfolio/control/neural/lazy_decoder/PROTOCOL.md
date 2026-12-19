# Lazy decoder: final-only four-output equivalence, round 1

Prospective protocol; commit this file and the runner before execution. This separate
experiment does not modify frozen v1/v2/specialization, their data or policies.
No training, gate, route reselection or new budget policy is performed.

## Contract and proof boundary

The service delivers all four outputs once, after STOP or two refinements. There is
no intermediate emission, streaming requirement, decoder-based acceptance test or
feedback from decoded y. The heads are exactly Linear(12,24), Tanh, Linear(24,D),
followed by source-defined identity/tanh/sigmoid. They are deterministic pure
functions without dropout, RNG, mutable buffers or writes to transition state.

The residual transition reads latent/core/count/anchor but never y. The three v2
policies read only their frozen60/72-dimensional latent features. The old critic
and specialized old critic read decoded summaries and are excluded.

Let s=(z,core,count,anchor), y_m=d_m(z_m). Equal initial s and equal frozen policy
weights imply equal features, queries and actions, hence equal next s under the same
feasibility convention. Induction proves equal terminal mathematical outputs if
d_m is deferred until termination. The lazy wrapper copies the source-bound
initialization and transition while omitting decoder calls. It uses shape-(N,0)
y placeholders during control. Frozen v2 execute() supplies the unchanged decisions,
ties, virtual budget checks and traces; emission happens only after it returns.

This real-arithmetic identity is not all-input GPU bitwise equivalence. Eager heads
may decode an active subbatch while lazy heads decode the final full batch. Every
nonzero rounding difference is retained, even below the predeclared tolerance.

## Frozen inputs and fresh data

Twelve generators: seeds11/23/37, core hepta/ordinary, adapter latest/initial_only.
Source, result, manifest, checkpoint and tensor hashes are checked.

V2 result SHA256:
457e990f38d91118b4a546a53080439dfe3d7fb6876c4c4484ec20a8494f7365
V2 manifest SHA256:
e6aac12e0ef8afef95ed52dba046281960d365ed1b812d7c1e74b4a08a45187c

Fresh IID64 seed960101 and OOD64 seed960202 use the original60/four clean factors
with new observation noise. They support equivalence/accounting diagnostics only,
not training, tuning, gate selection or path reselection. Old810404/810505 remain
sealed;970xxx belongs to a different prospective decoder-repair experiment.

Compare STOP, the v2 strong fixed path, text_open, all_open and text_feedback. Fixed
path and selected-deployment method are inherited from frozen v2 select. Both fixed
and learned policies receive the same deferral optimization. all_open remains an
input-conditioned open-loop path choice; text_feedback is two-stage text-only feedback.

## Exact ledgers and final-output reserve

Dense Linear MAC uses the v2 convention: bias, activations, normalization, indexing,
memory and special functions are excluded. Their time is not claimed zero.
Synchronized durations and dense MACs are separate measurements.

Initial eager cost10368 = encoder/fusion/core4224 + heads6144.
Head MACs are[1056,1056,1152,2880].
Eager action MACs are[3504,3504,3600,5328].
Each lazy latent action costs2448.
Query MACs: text_open180; all_open1260; feedback root60 and terminal72.
Budget25184 and kappa0.01/18336 are unchanged.

Round1 keeps the old virtual ledger and feasibility masks. Reduced physical cost
does not open new actions. Physical cost is4224 +2448 per executed refinement +
queries, followed by6144 for final emission. Before emission,6144 is reserved at
every stage. Physical spent plus reserve is no greater than virtual cost.

Same-trajectory saving is the sum of head costs for executed refinements; STOP saves
zero. The net difference is measured utility difference plus kappa times MAC saved.
This applies equally to fixed and learned policies. It does not mean the old policy
is optimal under the new costs. A later cost-aware policy experiment requires new
data, training/selection and a distinct protocol.

## Raw evidence and checks

For every model/split:
1. Construct eager/lazy all21 latent paths and emit four outputs for every lazy
   terminal path. Save both full latent/core/count/anchor arrays, decoded arrays,
   losses, utility and path costs. This is offline validation work, not deployment.
2. Execute both implementations cold for all five policies. Save raw scores/features,
   query masks, traces, full states/outputs, losses/utility, virtual/physical ledgers,
   and stagewise final-head reserves. The frozen selected-deployment report only
   references an existing candidate; it involves no new execution or selection.

Actual Linear hooks count all work and each head separately. Lazy control/latent-tree
phases execute zero head MAC; each final emission executes N*6144 head MAC with two
Linear calls per head. The all21 offline emission costs21*N*6144. Eager all21 tree
cost is N*(10368+5*sum(old actions))=N*90048; lazy latent tree costsN*53184 followed
by terminal emissionN*129024. The more expensive exhaustive lazy validation workload
is never presented as a deployment saving.

Cold eager hook totals equal summed virtual costs; cold lazy hook totals equal
summed physical costs. Queries and latent state must agree exactly. Decoded and
utility maximum absolute differences must be at most3e-6. Every difference remains
in the raw evidence, not rounded away. Same-trajectory quality differences must
satisfy the exact saved-value net decomposition within1e-12.

Module geometry, zero gradient work, unchanged parameter/buffer hashes, and phasewise
CPU/CUDA RNG equality are checked. Structural/hash/accounting errors fail explicitly.
Numerical equivalence failures are preserved and distinguished from experiment
completion; tolerances, weights, routes and data are not changed to manufacture a pass.

## Bounds and interpretation

CUDA is required, deterministic algorithms enabled, TF32 disabled and gradients
disabled. Cooperative source limit is at most180 seconds on one T4. Source elapsed
time includes output serialization; external setup/transport/audit time is separate.
All complete NPZ evidence, JSON, source/protocol/checkpoint hashes and manifest persist.
A failure leaves partial results explicitly incomplete.

A pass supports a lower physical-cost implementation for these frozen policies and
this final-only four-output interface. It does not prove global NDU optimality,
risk-sensitive training, joint semantic usefulness, throughput speedup, absence of
historical generator backpropagation or correctness for streaming/random/stateful
decoders. Future optimization of the new cost policy remains a separate experiment.
