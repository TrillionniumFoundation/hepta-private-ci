# Preserve PFT representation and close the complete regression path

This forward repair follows published draft #7311, exact head
`36d357eab9639089420e988c38fc385f03b68fdd`. Its earlier zero-pin observations
remain unchanged in `pft_nonzero_pins_20261128/`.

## Actual failure and correction

The original GitHub regression, run `46204036523`, job `141162474670`, checked
out that exact head and stopped before any suite: its explicit ledger count
was still eight, while the patch added three methods. Updating the count to
eleven exposed a second issue in the local original driver. All eleven ledger
controls passed, but the first untouched codec control failed because the
representation fixture contains a syntactically valid all-zero sample digest.
The published shared predicate had incorrectly imposed admission semantics on
the separate lossless codec. Both failures and their exact sources are retained.

The correction restores `valid_digest` to its original 64-character lowercase
hexadecimal syntax. `valid_pin` adds the nonzero requirement, and the existing
contract and packet admission sites use it. The codec remains an exact binary
representation; decoding confers no ledger authority. The zero-contribution
control now also proves exact round-trip followed by refusal of both the JSON
and decoded representations, with the complete existing ledger state unchanged.
All five contract bindings, source and sample bindings remain nonzero before
database creation/admission. Nonzero values with leading zeroes still work.

No original fixture or test method was edited. The prospective driver now
requires exactly 27 controls: 11 ledger, five codec, four JSON peer, four binary
peer and three admission. All other counts, explicit class selection, skip
refusal, fail-fast behavior, fixed numerical baseline, source checks and time
limits remain unchanged. A larger expected count does not remove a gate.

## Evidence

The second local driver invocation passed all 27 controls in 7.387338 seconds
inside the driver, 7.605147 seconds for the full bounded subprocess. It used
CPython 3.12.14, NumPy 2.3.5 and one BLAS thread. Its actual clean local Git
head was `0b30efc8ac08306fb6be7bf86dab5a23ae97d722`. This was a sixteen-file
source capsule: every original byte was verified against the hosted failure's
SHA256 and the published Git tree. It is not a full repository checkout or a
hosted result. The original exact admission baseline identity passed unchanged.

The original repository formatter resources were restored by exact Git blob;
`just fmt` and Ruff 0.15.13 passed after execution. All three published Python
files remained byte-identical to those executed, and ASTs were checked. No test
was rerun solely for formatting. Independent source review is recorded
separately when available.

`RAW_OBSERVATIONS.zip` retains the complete original hosted ZIP (45,086 bytes,
SHA256 `b578844eb72f42f8ca37124d9b8e9e5390e092646eb4d549f6bc2c78372072ad`),
both local driver outcomes, source snapshots, command receipts, formatter
observations and a per-member SHA256 index. `OBSERVATION.json` summarizes the
same raw evidence. `PROTOCOL.md` and `PROTOCOL-V2.md` preserve the prospective
count-only attempt and subsequent semantic correction as separate records.

The new exact remote head still requires its own hosted CI. This engineering
regression does not authenticate an external producer, certify the transitive
runtime, establish a learned-model improvement, authorize FinalUse or award
useful-work credit. The draft remains unmerged.
