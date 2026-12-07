# Independent Rust verification of the declared Reset scalar certificate

This qualification executable independently verifies a global objective-gap
certificate for one fixed, unitless stochastic Reset fixture. It has no model,
MCP owner, process-launch, market-data or parameter-write capability. It does
not run the producer's search or trust its interval labels and upper bounds.

The producer/theorem and prospective plan are separate inputs. The physical
law is drift `-1/2`, volatility `1`, discount `1`, running reward `x`, recurring
reset cost `1/20 + r²/4`, no delay, and reset height `r in [1/4,3]`. The two-point
initial belief is equally weighted at `1/4` and `3/4`. The one-time edit fee is
`1/100` in declared fixture utility. These assumptions are checked against a
fixed typed contract; they are not authenticated as a production model.

## What the verifier establishes

For this profile, the scalar objective is

`K(r) = (r - 1/20 - r²/4) / (1 - exp(-r))`.

The renewal value is `V_r(x) = x - 1/2 + exp(-x) K(r)`. The executable:

- Recomputes a positive Taylor sum of order 32 and its geometric-tail bound
  with reduced integer fractions, then takes reciprocal bounds for `exp(-r)`.
- Computes the concave quadratic numerator's endpoint extrema and interior
  vertex. It recomputes the derivative-numerator interval before using an
  increasing/decreasing endpoint bound; otherwise it uses interval division.
- Verifies a sorted, contiguous partition of the entire original domain.
  Every leaf must independently establish an upper bound within `1e-8` of the
  candidate's independently computed lower bound. Claimed leaf, global and
  gap fractions must exactly match this computation.
- Decodes the submitted four F32 bytes using integer sign/exponent/mantissa
  arithmetic. The rational candidate, its byte digest and the certificate's
  byte declaration must agree. There is no floating exp or F32 evaluation in
  acceptance arithmetic.
- Recomputes the baseline objective, belief Laplace mass, gross improvement,
  declared edit fee and net improvement over the no-edit choice.
- Checks the exact certificate/plan byte digests and the two frozen producer
  source byte sequences. It does not execute those source files or attest
  their prior execution. Its own identity covers nine named implementation,
  dependency and contract files with length-delimited hashing.

The verifier accepts dyadic partition endpoints with denominator at most
`2^60` and bounded numerators. This is an explicit allocation/work limit of
this verifier, not an added theorem assumption or a claim that other valid
partitions are mathematically impossible. Certificate input is capped at
4 MiB, the entire envelope at 6 MiB, leaves at 4097, individual rational
integers at 4096 decimal digits, and arithmetic has a cooperative 30-second
deadline. Deployment must provide any required hard process deadline.

All outputs retain `effect_authority=false`, `production_admission=false`,
`actual_market_or_model_semantics_authenticated=false`, and
`source_execution_attested=false`. A positive gross gain at each finite state
does not imply a uniform net gain over unbounded states after a positive
fixed edit fee; the output explicitly denies that claim.

## Actual qualification on December 4, 2026

ROG Linux job `1a2405492ef-e37d-8a8e` completed with exit zero and a durable,
complete terminal receipt. The fixed producer certificate was read back,
not regenerated:

| Item | Observed result |
| --- | --- |
| Certificate SHA256 | `c1ceb52331b086d438691ebc7c02c70070424908a29819ae9b0fa5466c2b4a55` |
| Serialized candidate | bytes `3767bd3f`; exact `12412727/8388608` |
| Candidate display | `1.4797123670578003` |
| Complete partition | 108 leaves; 58 increasing, 46 decreasing, 4 general interval |
| Verified global gap upper, display | `6.901636853874578e-9` |
| Belief gross gain lower, display | `0.0986170461479097` |
| Net gain lower after declared fixture fee, display | `0.0886170461479097` |
| Positive verification wall time | `0.19315853499574587` seconds |
| Native arithmetic unit tests | 10 passed; none failed or ignored |
| Actual certificate controls | 1 original positive and 29 deliberately corrupted negative cases passed |
| Format/build/test/clippy and certificate-control wall time | `31.22156148502836` seconds |
| Release executable | 878472 bytes, SHA256 `3cfd6206506252d513530f6bd6c3822b121606212682bf63379bba08687887f6` |
| Named checker source identity | `d6f25b3298f3871aaaa3bd2d83148d06e8a685a11f2e2ba574fda95fa9a52589` |

The displayed decimals are explanatory projections of the exact fractions in
`evidence/positive.stdout`. The acceptance computation does not use them.
The 29 negative controls cover altered physics/profile, Taylor order, forged
leaf/global/gap bounds, missing and overlapping coverage, unsupported endpoint
geometry, unreduced and oversized fractions, a neighboring F32 word, infinity
and negative zero, changed baseline, belief, fee and net gain, falsely claimed
production/all-state-net authority, source mismatch, unknown and duplicate
fields, and a changed plan work contract. Mutation tests rebind their byte
digests so arithmetic and semantic failures are exercised rather than merely
failing an unchanged certificate checksum.

`evidence/QUALIFICATION.json` retains each actual result and the input/source
hashes. `BUILD_RESULT.json`, `SOURCE_MANIFEST.json`, `unit-tests.stdout` and
`JOB_TERMINAL.json` bind the build and terminal outcome. All 12 formatted
source/test/harness files and the six qualification inputs were unchanged
after compilation and verification. No producer search, model forward,
backward pass, training step or production parameter modification occurred.

## Reproduction

Use the repository's pinned Rust 1.95.0 toolchain and the included lockfile:

```sh
cargo +1.95.0 fmt --all -- --check
cargo +1.95.0 build --locked --release
cargo +1.95.0 test --locked --release -- --test-threads=1
cargo +1.95.0 clippy --locked --release --all-targets -- -D warnings
```

Then run `qualify.py` with `--source` pointing to this package, `--binary` to
the built executable, `--inputs` to the sibling producer qualification
containing `PLAN.json`, `CERTIFICATE.json`, `candidate.f32`, `baseline.f32`,
`generate.py` and `THEOREM.md`, and `--output` to a new evidence directory.
The harness pins the original certificate and source input identities and
does not import or execute the producer. For a single verification, feed a
strict envelope matching `src/schema.rs` to the executable's standard input.
`--source-identity` reports the named checker source digest.

These results establish a checkable optimum-gap and serialized scalar for the
declared compact fixture. They do not qualify a floating implementation of
the stochastic kernel, an arbitrary reward/cost law, a neural architecture,
trading returns, or real compute prices.

## Source organization revision

This v2 factors byte-identity helpers into a separate module. The largest Rust
implementation file has 473 lines, following the repository source-organization
target. No acceptance arithmetic, fixed contract, or producer search changed.
The original v1 source, binary and 31.6767-second qualification remain in their
original snapshot; its evidence was not rewritten. The complete v2 exact result
equals v1 field-for-field except for the newly bound checker source identity.
These are actual standalone qualification commands outside the private-ci Rust
workspace, not a claim that workspace integration or its `just test` gate ran.
