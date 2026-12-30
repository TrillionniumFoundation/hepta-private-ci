# HCSN renewal: exact Q56 HIA arithmetic and bounded native experiments

This continuation implements positive Q56 multiplication and both components of
the affine uniformization `P` map used by the new Rust local renewal kernel. It
contains actual HIA Core, emitted object/shared ELF bytes, service receipts and
independent-process native observations. It does not qualify the full HCSN flow
or a production HIA implementation.

## Results

| Module | Core operations | Core admission | Encoding check | Actual native calls | Mismatches | Independent native refinement |
| --- | ---: | --- | --- | ---: | ---: | --- |
| `mul` | 24 | proved | proved | 256 | 0 | unsupported |
| `ready` | 39 | proved | proved | 256 | 0 | unsupported |
| `boundary` | 52 | proved | proved | 256 | 0 | unsupported |

All three native experiments exited with code zero. Their independent reference
uses Python unbounded integers and the original wide formulas, rather than the
28-bit limb implementation. The frozen workloads include legal endpoints,
limb transitions, state corners, invalid u64-domain inputs and cases where
dropping a product remainder changes the final state. Before native emission,
the generated Core also passed 256 fixed plus 4,096 random interpreter cases per
module: 13,056 finite offline observations in total. These observations are not
an all-input machine-code theorem.

The exact arithmetic derivation and intermediate bounds are in
[NUMERICS.md](NUMERICS.md). The frozen pre-format Rust source is
[RUST_MATH_REFERENCE.rs](RUST_MATH_REFERENCE.rs), SHA-256
`171347c04bf5f66552fad78733cb18a7f766913f742f060bdf981b55608061fc`.
The production flow, continuous ODE approximation bound and persistent state
integration are described in
[the persistent renewal continuation](../persistent_hcsn/README.md).

## Exact scope

Set `S = 2^56`. Every valid argument lies in the inclusive interval `[0,S]`.
Each entry returns `u64::MAX` if an argument exceeds that interval.

| Entry | Exact result on the declared domain |
| --- | --- |
| `hcsn_renewal_mul_q56(x,y)` | `floor(x*y/S)` |
| `hcsn_renewal_ready_q56(a,h)` | `floor((2*(S-h)*a+S*S)/(3*S))` |
| `hcsn_renewal_boundary_q56(b,a,c,p,h)` | `floor((16*S*b+(3*c+9*p)*S+4*h*a)/(32*S))` |

Both state components consume the same pre-step ready value `a`. A caller must
retain that value until both results have been computed. Each multiplication
retains its complete quotient and low remainder using 28-bit limbs. The ready
and boundary formulas preserve the low remainder when multiplying by two and
four. They therefore agree exactly with the positive Rust `i128` expressions.

The modules omit signed channel construction, exponentiation, Poisson weights,
weight caps, weighted accumulation, clocks, checkpoints and journals. They are
not the separate legacy `x/v/b` profile, a dense trained foundation model, a
whole HIA flow implementation, or evidence of RSI.

## Native proof boundary remains open

All three original `NATIVE_VERIFY.json`, `NATIVE_VERIFICATION_RECEIPT.json` and
`LOWERING_EVIDENCE.json` retain `lowering_refinement = unsupported`. The actual
checker reason is:

```
E_HIA_SAFE_CORE: operation lies outside Safe Core: int.shr.checked
```

The discovered validation guide also excludes integer division from its current
independent Safe Core subset. Replacing a right shift with constant division
would not resolve the qualification gap; ready already divides by three. No
validator, installed profile, capability or proof requirement was changed. No
candidate was adopted.

The bounded experiments were authorized separately as research runs of exact
ELF bytes with Core admission and encoding receipts. The existing qualified
small-gain execution guard was not reused or weakened. This separate runner
retains unsupported refinement, validates the complete frozen bundle, and runs
the shared ELF in a disposable process under CPU, memory, stack, file-size and
descriptor bounds. A HIA context remains data, not execution authority. Every
result records `native_refinement_qualified = false` and `adopted = false`.

Qualification requires independent Core and x86 semantics for unsigned checked
shifts and integer division, exact trap/ABI/flag treatment, negative controls,
and an identified qualified worker release. Finite replay cannot replace these
obligations. A full renewal flow must also preserve every signed rounding rule,
accumulator, Poisson cap and time/state identity in the Rust profile.

[The installed Safe Core audit](SAFE_CORE_GAP_AUDIT.md) identifies the precise
source, checker, decoder and owner boundaries. Its read-only seven-check probe
uses the exact installed decoder against the frozen ELF text, distinguishing
supported immediate shifts from the unsupported actual CL-shift and DIV forms.
It executes no candidate native code and changes no validation gate.

The subsequent [explicit checked-SHR research profile](checked_shr_profile/README.md)
implements the missing u64 source and CL-shift machine semantics in an isolated
copy. It completed the original five all-input obligations for the unchanged
`mul` and `boundary` bytes, with actual adversarial counterexamples. This new
research result does not replace the installed service's original unsupported
receipts or qualify `ready` division.

## Retained identities

| Module | Canonical Core SHA-256 | Shared ELF SHA-256 |
| --- | --- | --- |
| `mul` | `50ab338fb091eb263d9c6dc5c2a080590aa340c553ab32b8b1929555f72b5115` | `26af682c2eb48bf77f183dece26dc5e5e2408ba244ae55d0077cae443d4c2dbd` |
| `ready` | `89f48c777d244bf4b2ec14e798c492af6f1d71e361179db68d6c6033b1ba1ae3` | `30191cb35f0fcfb24d32abdbf9f1a1eb2df21a0ac37752c7f7b7782cc057867f` |
| `boundary` | `9688a06782b24ec36383b10c91e9514825acffe5026c59f721ab50e984a7f9c0` | `1ba7f7cfbd791112104fdb32dba8741fe328ef97cd111eb30d8afade2e6e78ea` |

Each module retains its source, canonical Core, 256-case workload, context,
original requests, compilation/validation responses, raw receipts, object and
ELF. `BUNDLE.json` fixes the complete 25-file experiment input set.
`native_experiment_run_01/inputs` contains actual captured inputs and the runner;
`CALLS.jsonl` records arguments, expected values and actual native returns;
`RESULT.json` records the child outcome and call-stream digest. JSON integers
require exact integer support: binary64 conversion would discard Q56 low bits.

`PREPARATION.json` is the historical pre-emission record, where native calls are
correctly zero. This directory's `RESULT.json` aggregates completed experiments.
Native loop timings include Python ABI marshaling and reporting; they are not
isolated kernel benchmarks or a measured cost/gain claim.

## Reproduction and recovery

`prepare.py` generates exact Core and independent workloads. `workflow.js`
records context/admission/emit/verify through the tools orchestration runtime.
`fetch.js` obtains retained bytes and checks their issued digests. These are
orchestration scripts, not Node programs or remote shell commands. Pending work
is recovered with its original host/job/request identity.

`run_native_experiment.py` requires a module, a new output directory, an explicit
expected ELF SHA and an explicit expected frozen bundle SHA. For example, from
the repository root, the observed `mul` bundle can be replayed into a new path:

```sh
python3 research/cell_system_review_20261230/continuation/hia_q56/run_native_experiment.py \
  --module mul \
  --inputs research/cell_system_review_20261230/continuation/hia_q56/mul \
  --output research/cell_system_review_20261230/continuation/hia_q56/mul/native_experiment_run_02 \
  --expected-native-sha256 26af682c2eb48bf77f183dece26dc5e5e2408ba244ae55d0077cae443d4c2dbd \
  --expected-bundle-sha256 eab24a63862d24f0744008af7cca7d1f66a88d88edec35c164239ac01661619f
```

This is a reproduction recipe; no second experiment is claimed here.

