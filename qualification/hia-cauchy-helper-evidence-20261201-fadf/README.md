# Actual same-compiler Cauchy helper result

The fixed comparison in [#7801](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7801)
ran once as [46590718196](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46590718196),
job 142447611636, at source `3c3de2b65f1fa309e693c32fe3f6ee81f5494c6c`.
Both real HIA implementations passed complete numerical and refusal checks against
the original Rust implementation. This observation supports a narrower kernel
improvement; it does not establish a training or statistical speed advantage.

## Observed warm costs

FFI and Rust columns are microseconds per measured row. Outer columns are
milliseconds for the whole native process, including one warmup and five measured
repetitions. The two scopes must not be treated as interchangeable.

| Batch       | HIA baseline | HIA helper | Rust Driver | Rust owner | Baseline outer | Helper outer |
| ----------- | -----------: | ---------: | ----------: | ---------: | -------------: | -----------: |
| Training 1  |       86.635 |     60.468 |      11.804 |     13.408 |         77.823 |       80.710 |
| Training 8  |       82.141 |     64.247 |      12.352 |     14.369 |         81.864 |       81.280 |
| Training 32 |       81.550 |     59.202 |      13.917 |     15.912 |         94.136 |       89.774 |
| Training 64 |       81.447 |     59.235 |      11.896 |     13.764 |        109.869 |      101.083 |
| Synthetic 4 |       81.946 |     61.944 |      12.642 |     14.430 |         79.158 |       77.737 |

Training-64 FFI time decreased 27.271%, while outer time decreased 7.997% and
child CPU decreased from 107.076 to 98.383 ms. Training-1 outer time increased
3.710%. Every cold and warm wall/CPU/readback measurement is retained in
`RECOVERY_RESULT.json`; none is selected away. All real internal helper-call
overhead remains in those measurements: 64 calls per positive forward, or 48,832
across its 763 forwards, derived from the fixed loop rather than a new counter.

This runner reported AMD EPYC 9V74 and four available vCPUs. The original HIA ELF
and Rust executable are byte-identical to the earlier qualification. Nevertheless,
the unchanged HIA training-64 baseline was 112.584 microseconds in that earlier
run and 81.447 here. That cross-run variation is not an effect of this helper.
Rust remains faster in its different validation scope. There is no new fit,
CellHead evaluation, final data access, task score, adoption or BP replacement.

## Complete readback and the original archive gap

Each HIA arm and Rust completed 763 positive forwards, including 109 warmups.
Each HIA arm passed ten actual SIGABRT controls and the exact late-invalid
first-row/untouched-fill check. Owner 8, ingress 8, artifact 3 and frozen unit 3
controls passed, as did all 239 original crate tests with zero skips/retries.
Tests preceded fix and final format; source and measured executable identities
were unchanged. Both actual ELF/Core files and the complete outputs are retained.

The untouched original ZIP has 812 members: 811 of the 812 manifest entries plus
the manifest itself. The upload action omitted the 634-byte source file
`SUBJECT_SOURCE/codex-rs/.cargo/config.toml` under its default hidden-file rule.
No original ZIP, log or numerical result has been rewritten.

`SOURCE_RECOVERY_CARGO_CONFIG.toml` is a separate, explicitly recovered source
file, **not an original ZIP member**. It comes from subject commit
`af4784cdbdc057e9664c48dc3033f961f758d154`, Git blob
`8a6f2c11ee7afbb11f7033ef3390fb1c57b4cd44`; its length and SHA256 exactly match
the original manifest. The read-only verifier checks that this is the only gap,
then jointly verifies all 812 manifest entries, source heads/trees before and
after, both native binaries, all words/digests/counts/controls and command order.
Its actual exit-zero receipt is retained; it never executes either model.

`ORIGINAL.zip` is 4,124,017 bytes, SHA256
`071ca1b185bae337155517d0984624d6c103babfcfdaafa467615ced59ec934d`.
The full original job log, immutable recovery source, provenance and complete
verifier output are included. Only this exact ZIP path receives a large-asset
exception; the 512000-byte default, checker and existing workflows stay unchanged.
This evidence branch does not modify or rerun the scientific source branch.
