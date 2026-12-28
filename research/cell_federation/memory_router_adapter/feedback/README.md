# State-dependent Memory feedback

This directory extends the fixed-drive Memory/router analysis to a proposed
state-dependent readout. It does not modify the existing cold-query owner.
The first version contains source-mapped proofs and a prospective finite
kernel protocol. No new feedback model call or control has run.

## Deliverables

- DERIVATION_V1.md gives the actual HMCELL3 integer mapping, continuous proxy,
  input/hidden perturbations, three-input asynchronous bound, functional
  edit budget, actual-source high-gain counterexample and owner obligations.
- SOURCE_MAP_V1.json binds the compiled Memory API, the current factored API,
  router/projection sources and existing original local-coefficient records.
- PROTOCOL_V1.json fixes eight controls and a maximum of eight real Rust raw
  readouts, using the existing immutable builder binary. Complete new host
  sources and a precise launch command still need review before execution.

For S=4096, Q=S^2, centered state input and selected head k, define
R_j=sum_a|w1_aj|, G_k=sum_j|w2_jk|R_j and
J_k=sum_j|w2_jk|(R_j+S). Checking lambda*G_k<=Q and lambda*J_k<=2Q
is a conservative exact-integer sufficient gate. It gives common ideal gain
15/16 and one-step physical error 773/67108864. Both quantities matter:
a contractive continuous proxy does not make its quantized staircase
contractive or ensure a unique integer fixed point.

The current query path uses a fixed drive within each context.
It therefore retains its old alpha=27/32, error, execution results and
78/52 fallback. Those constants cannot be relabeled as feedback results.
The new profile's source-bound residual/fallback must include the actual
Memory input and its independently aged materialization.

## Finite protocol and work accounting

| Control | Purpose | Registered new raw predictions |
|---|---|---:|
| F01 | Actual input rounding staircase and four real heads | 2 |
| F02 | Joint gain/noise gate and strict contraction boundary | 0 |
| F03 | High-gain artifact and actual-coefficient counterexample | 2 |
| F04 | Bounded external coupling, same Memory weights | 0 |
| F05 | Nonlinear four-head function within both budgets | 4 |
| F06 | Uniform head drift, active anchor and current-point alias | 0 |
| F07 | Scalar quantization two-cycle illustration | 0 |
| F08 | Domain, coupling, head coverage and provenance refusal | 0 |

All eight predicted readouts use actual Rust. Pure checks do not substitute
for those outputs. No new Cell pair, HIA call, owner publication, head-edit
API call, statistical trial, or training update is registered.

There are 24 separately journalled outer API requests if every readout runs:
8 explicit artifact constructors, 8 port constructors and 8 raw predictions.
This is not a count of every nested Rust function invocation. The successful
source path decodes each artifact again inside its port constructor, so it
has 16 internal artifact decodes; the retained binary has no separate counter
for those nested decodes. Complete per-child cost includes them.
A raw port-to-artifact delegation remains one model prediction.

Expected refusals are explicit controls. Any unexpected failure stops later
cases, and unresolved requests retain unknown completion. No retry, extra
inputs or replacement of the old query evidence is authorized by this plan.
The common protocol uses conservative bounds fixed before execution.

## Remaining implementation and scientific work

The outer state encoder and coupling need their own complete version binding.
The retained Rust identity-i16le input profile remains unchanged. Its receipt
must not be rewritten to claim a different encoder or coupling.

A future feedback owner needs three materialized input clocks, whole-artifact
parameter history, original readout provenance, authority guards, complete
batch publication, and confirmed quiescence on failure. It cannot reuse a
fixed-drive one-point alias to infer equality of feedback functions.

Constrained head edits can retain nonlinear features and permit useful
function classes. These controls do not measure task utility, semantic
learning, network growth or faster training. No production feedback path or
new HIA Memory/routing kernel is claimed.
