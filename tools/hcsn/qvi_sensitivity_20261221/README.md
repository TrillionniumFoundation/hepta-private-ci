# Native sensitivities of the retained HCSNQ001 law

This additive research tool differentiates the unchanged native model at
`codex-rs/hepta-neuron/src/hcsn_qvi.rs`, audited at
`95db28a351a65fe6b274d38c3eac8ad2213c71f8`. It includes the probability transport,
moving boundary, absolute reset position, refractory queue, initial deposit,
phase observations, cross-layer boundary messages and the readout. It does not
replace the model's discretization or its runtime wire format.

## Forward sensitivities

`tangent.rs` exposes `Linearization::new(model, inputs)` and
`jvp(parameter_direction, input_directions)`. One call propagates a direction
through all 166 parameters and all time-indexed inputs, and returns derivatives
of the complete final state, features, logits and cumulative event count.
The stored primal trajectory is created by the original model. This version
retains that trajectory; it does not claim constant-memory forward training.

The native validation ran on `desktop`, Linux x86_64, rustc 1.95.0. It compared
four models against central differences of the unchanged original forward:
teacher, trained raw, trained anchored, and a teacher with an initial B3 knot.
The directions cover all 166 parameters, 15 selected input coordinates, and a
joint direction. Both difference steps are fixed in `PROTOCOL.json`.

| Check | Observed result |
|---|---:|
| Direction/step comparisons | 1,456 |
| Final-state and output scalar comparisons | 620,256 |
| Failed comparisons | 0 |
| Maximum scaled error | 5.578317988637665e-8 |
| Maximum total-mass tangent | 6.175615574477433e-16 |
| Maximum B3 knot derivative error | 1.752477274408193e-9 |
| Verification process CPU / wall | 2.726475 / 2.727890 seconds |

The scaled error is `abs(analytic - reference) /
(1 + abs(analytic) + abs(reference))`, with a preregistered limit of `5e-6`.
The test checks 426 scalar outputs per comparison, including every final
probability bin, every refractory slot and the escape ledger.

## Reproduce

From the repository root, with a Rust toolchain:

```sh
rustc --edition=2024 -O tools/hcsn/qvi_sensitivity_20261221/verify.rs -o /tmp/hcsn-qvi-jvp
/tmp/hcsn-qvi-jvp codex-rs/hepta-neuron/fixtures/hcsn_qvi /tmp/hcsn-qvi-jvp-directions.csv
```

Use a fresh output path. `JVP_VALIDATION.json` contains the measured summary.
`JVP_OBSERVATIONS.json.gz` retains every direction's maximum error, the full
build/execution record, and the exact tangent/verifier source used for that
native observation. Delivery subsequently removed one unused `HIGH` import
and applied rustfmt. The frozen primal and numerical algorithm are unchanged;
the raw archive preserves the actual compiled source rather than retroactively
assigning the measurement to a different source hash.

## Scientific scope

This is a derivative of the particular Euler/FIFO/B3 finite-dimensional model.
It establishes neither a continuum convergence theorem nor a task-quality or
training-speed advantage. In addition to automatic differentiation and other
HCSN variants, commit
[`c3a090dc`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3a090dc05ece8a6c821cd9fc39fd489ec33d38b/research/hcsn_continuous_boundary/mathematics/fv_adjoint/full_network_adjoint.py)
already contains a hand-written NumPy reverse sweep for this same FV/B3/FIFO
model, with all 76 hidden and 90 head coordinates. Its
[`FULL_FEEDBACK_ADJOINT.md`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3a090dc05ece8a6c821cd9fc39fd489ec33d38b/research/hcsn_continuous_boundary/mathematics/fv_adjoint/FULL_FEEDBACK_ADJOINT.md)
also develops a conditional full-horizon continuum gradient argument. The new
contribution is the std-only native Rust implementation, qualification of the
retained binary format, and actual fixed-head training comparison. It is not
the first complete derivative of the project model. The older
R19 max-QVI model and its failed nonsmooth gradient gate remain separate.

Detailed source review, the reverse sweep and a fixed-readout body training
comparison are maintained as additional stages in this research directory.

## Reverse sensitivities and actual training

`reverse.rs` implements one backward sweep of the retained primal trajectory.
It returns derivatives of all 166 parameters and every input frame for a logit
cotangent. It does not call `jvp` once per coordinate. The reset, refractory,
transport and observation terms are derived in
[REVERSE_DERIVATION.md](REVERSE_DERIVATION.md).

The completed real-data pilot checked its CE gradient at original fit example
17, against all 166 parameter coordinates and two central-difference steps.
All 332 checks passed; maximum scaled error was `4.311203900466541e-9`.
`training_preflight.rs` executes this check and stops before training on a
failure. `training_common.rs` supplies the unchanged input and CE conventions.
The same pilot compared reverse, four JVP directions and central differences
through 25 equal-SGD updates; see [TRAINING_REPORT.md](TRAINING_REPORT.md).

An earlier, separate synthetic reverse-verifier launch has no confirmed
terminal result. Its intended four-model validation is not counted as passed.
The successful pilot's real-data gradient and update-path checks have their
own execution and saved-observation records. All methods retain the primal
history; this implementation makes no constant-memory claim.
