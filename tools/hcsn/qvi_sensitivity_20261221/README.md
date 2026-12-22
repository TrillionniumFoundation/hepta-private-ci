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
training-speed advantage. Earlier project branches already contain automatic
differentiation and other HCSN variants; the new implementation is specifically
a hand-written native sensitivity of this retained inference law. The older
R19 max-QVI model and its failed nonsmooth gradient gate remain separate.

Detailed source review, the reverse sweep and a fixed-readout body training
comparison are maintained as additional stages in this research directory.
