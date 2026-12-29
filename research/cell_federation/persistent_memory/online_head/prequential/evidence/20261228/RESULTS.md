# P01: actual Rust prequential quantization control

## Observed result

The single preregistered P01 invocation passed. It performed eight actual HMCELL3 pre-label predictions, followed by eight observations, eight cached rank-one proposals and eight deterministic test-harness replacements. The original journal and sixteen complete artifact files preserve that order. The synthetic sequence was public, not blinded.

Every candidate improved the unchanged exact integer anchored objective on the already observed prefix. The actual chronological predictions nevertheless incurred raw squared-logit loss 209,715,200, compared with 109,051,904 for the fixed zero head. The excess is 100,663,296 = 6Q², Q=4096. This implementation therefore requires a deployed-head deviation term before using exact unquantized FTRL reasoning. The eight-step observation is finite; the earlier exact Fraction derivation and controls are separate evidence, not an asymptotic Rust deployment experiment.

Shape is input 1, hidden 1, output 1. A zero encoder and fixed zero anchor isolate head quantization; the bias feature is Q. These raw logits exercise the numerical Memory API. They do not establish task reward, a changed nonnegative-bit action, ordinary-provider adoption, source authorization, a speed advantage or a foundation model.

## Original chronological results

Every prediction returned before that row's label-observed event. Event order does not make a predeclared fixture blinded.

| Step | Active generation | Prediction Q24 | Target Q24 | Candidate bias word | Integer objective improvement |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 1 | 0 | 5120 | 1 | 8,388,608 |
| 2 | 2 | 4096 | -1024 | 0 | 16,777,216 |
| 3 | 3 | 0 | 5120 | 1 | 8,388,608 |
| 4 | 4 | 4096 | -1024 | 0 | 16,777,216 |
| 5 | 5 | 0 | 5120 | 1 | 8,388,608 |
| 6 | 6 | 4096 | -1024 | 0 | 16,777,216 |
| 7 | 7 | 0 | 5120 | 1 | 8,388,608 |
| 8 | 8 | 4096 | -1024 | 0 | 16,777,216 |

The anchor remains fixed. Active generation becomes 9 and the final artifact equals the initial anchor. Zero-head bytes have SHA-256 969184d39aeeb73595b7251700fc5374fb4c71aaecf6eb15ca082ed937b93b9b; bias-one bytes have SHA-256 b24b2d95459cc2aaee3e19eaadd4e9c40c8304161b066b65878f039e235701bd.

The registered parameters were lambda_raw=Q², eight distinct unit-weight observations, the original ReplaceLogitsQ24 zero target guard, L2 limit 4/Q, maximum raw logit drift Q, constraint residual Q and minimum integer objective improvement 1. No target, threshold, production arithmetic or old R01–R12 control changed after execution.

## Gate, skips and complete command cost

Exactly one prepare and one just test command ran. Nextest reports 1 passed and 351 skipped; JUnit contains one passing testcase and zero skipped testcase entries. Skipped tests are not regression passes. All raw status lines remain. There were no automatic retries, old campaign replays, BP training runs, teacher/provider calls, risk reservations or production owner adoptions.

The whole owned just command, including release build, process startup, the control and artifact I/O, took 23.993842542 seconds wall time. wait4 reports 50.544406 user CPU seconds and 1.897384 system CPU seconds. The raw release-build line reports 22.17 seconds; nextest reports 0.821 seconds overall and 0.788 seconds for P01. Nested wall timings are not added to obtain CPU or subtracted to invent a solver cost. Four metadata-only toolchain commands retain separate cost records.

Required scoped fix exited 0 after 11.289455916 seconds and changed no source. Scoped fmt exited 0 after 0.324522458 seconds and only changed layout in the new test. The original test leaf is immutable. No test was repeated after style.

The retained original executable is gate-v1/tested-neuron-binary: 5,197,264 bytes, SHA-256 ac4309acc2f4a656a9e44ea50fe3eded6e16874cb71b07a7eddb65973e5ef476. This protocol had no speedup hypothesis.

## Original evidence and review

There are 90 journal records and sixteen original 32-byte HMCELL3 files. The collector checks original bytes/events and registered integer loss arithmetic without invoking another model or solver. It found zero aborted frames, I/O-error frames or collection errors.

Completed/refused counts are artifact decode 25/0, hidden features 24/0, cached readout 24/0, full prediction 8/0, head quantization 16/0 and ridge solve 8/0; rank-one initialize 1/0, fresh factor 1/0 and rank update 8/0. Nested trace classes are not summed as additional independent model calls.

Before execution, independent review found that a secondary journal-write error could mask the original artifact-write error. The V1 source remains. The reviewed V2 error branch emits the original error first, preserves a secondary journal error and panics with the original error. Normal events and numerical inputs remained unchanged. This was a static finding, not a measured or injected I/O failure.

Tested source: ecb4eb95e64997444a61e177e2ba11020a83b18c; base: 969885f9452c578c0ad4be3e431c18ff98a4dec4. Freeze c1fe3f344e0ccfeb2426ac921554096a7b1b6998bb6a5e70ac1a77990a268e49 binds 285 source/configuration inputs and six exact leaf mappings. The post-test layout delta is 13,244 bytes, SHA-256 d1f06c5593cb57be6d2e9c823f2fc47fe345d3d53f8743d5fb047d93b74ef6c2. Final source head is c71ea5933f9afde8ee8c09b981977480b2cab6d0.

The archive holds frozen source, V1/error amendment, leaf mappings, complete original output/JUnit/binary, journal/artifacts, scoped style output and final source mapping. MEMBER_MANIFEST.json binds every archived source path and byte string. ARCHIVE_READBACK.json records each member's re-read verification. These are historical packaging-time identities, not a promise that external build-cache paths persist forever.

The old C03 Bazel dependency failure is separate and unchanged. No Bazel gate is claimed by this P01 control. Root handles integration and publication.
