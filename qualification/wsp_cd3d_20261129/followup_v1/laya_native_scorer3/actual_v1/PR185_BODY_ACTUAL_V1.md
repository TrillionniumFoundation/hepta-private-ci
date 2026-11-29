## Purpose

The actual frozen Laya adapter candidate changes 671 F32 words only in `model.scorer.3.A`. Its original 512-row cache captured the real `scorer[3]` input during the same forward as the parent logits. This creates a narrowly defined way to qualify the native split final layer without recomputing the 321M-parameter encoder.

This draft adds an isolated research qualifier for that fixed candidate and cache. It depends on PR #183 and does not change the Runtime MCP dispatch, existing transaction path, root Cargo workspace, or current CI gates.

## Implementation

- A dependency-free Rust subcrate authenticates the complete packet, source identity, and executable before decoding the fixed inputs. It reproduces the explicit F32 base linear, A linear, B linear, addition, option order, and BOOL masking. Original F16 base weights are widened exactly, with signed zero and subnormal controls.
- An independently implemented CPU Torch reference uses the original split `F.linear` / `index_add` graph, one row of seven options per call. The exact original first and resumed extraction sources, cache chunks, fixed base provenance, parent, and candidate are bound into the packet.
- An independent standard-library checker compares all final logits, the recorded intermediate stages, and both parent implementations against the original cached parent logits. The frozen final gate is maximum absolute error ≤ 1e−5 and identical first-index argmax for all 512 rows. Intermediate errors are diagnostic.
- Each scientific implementation is limited to the parent and candidate once: 1,024 row suffixes, 3,072 linear calls, and 11,017,216 scalar products. There are no encoder calls, label decoding, training, calibration fitting, or parameter writes.
- Create-only outputs, directory fsync, full input/executable pins, and external child wall/CPU/RSS/exit accounting support a separately reviewed one-shot execution protocol.

## Validation and actual result

All original required workflows at exact head `5b426868b10048efd28f46c8ea3ba96acf462bf3` completed successfully, attempt 1:

- [Source push run 46239393572](https://github.com/TrillionniumFoundation/hepta-runtime/actions/runs/46239393572): exact-head controls and release package passed; the push-only prospective-merge job kept its original conditional skip.
- [Source PR run 46239506406](https://github.com/TrillionniumFoundation/hepta-runtime/actions/runs/46239506406): exact-head and prospective-merge jobs passed.
- [Complete Runtime PR run 46239506378](https://github.com/TrillionniumFoundation/hepta-runtime/actions/runs/46239506378): all 31 exact-head and all 25 prospective-merge steps passed. Existing gates were unchanged.

The source workflow includes 16 Rust controls, eight independent checker controls, locked/offline checks and clippy, formatting, and the pinned release package. The initial source run `46238736865` failed only formatting before compilation or controls; its original logs are retained.

The single predeclared actual run `laya-scorer3-split-fixed-5b426868-once-v1` completed successfully. It used the exact CI-built executable, frozen packet, independent Torch implementation, and one independent checker invocation. The four fixed final-logit gates passed without changing the `1e-5` tolerance:

| Comparison | Maximum absolute logit error | Identical first-index argmax |
| --- | ---: | ---: |
| Rust parent vs Torch parent | 8.106231689453125e-6 | 512 / 512 |
| Rust candidate vs Torch candidate | 8.344650268554688e-6 | 512 / 512 |
| Rust parent vs original cached parent | 8.58306884765625e-6 | 512 / 512 |
| Torch parent vs original cached parent | 1.430511474609375e-6 | 512 / 512 |

All ten stages were retained for diagnosis. The checker performed 43,008 scalar error comparisons and 2,048 argmax pair comparisons, with zero additional neural evaluations. The actual packet had no false mask slots, so this run does not claim real-input coverage of the all-masked branch; that branch is covered by the separate synthetic controls.

Actual work was exactly two scientific children, four cohort phases, 2,048 row suffixes, 6,144 linear calls, and an upper charge of 22,034,432 scalar products. There were zero encoder forwards, label decodes, gradient steps, calibration fits, or parameter writes. The native, reference, and checker children exited 0 and were reaped; all pinned input and source bytes were unchanged.

The complete inner process, including interpreter startup, result publication, exit, and reap, took 3.558206915 seconds. The native child took 0.236168250 seconds externally; its narrower suffix-plus-output timer was 0.058351156 seconds. These are measurements for this fixed CPU run, not an encoder speedup benchmark. Torch was 2.13.0+rocm10.0.0 on CPU; the original cache used 2.15.0+cpu. The measured parity closes that empirical gate for these fixed inputs.

## Scope

This is a standalone research CLI qualification of the exact A3-only candidate and the authenticated cached prefix. It does not add Runtime MCP model admission, qualify upstream scorer or encoder edits, the ACT head, other candidate profiles, or merged effective-weight execution. It does not establish a new task-quality gain, a new held-out study, or production eligibility.

Private original outputs, process records, frozen protocols, and package custody are retained in the research evidence repository. Private checkpoint/cache payloads are not included in this Runtime PR. No merge or deployment is performed.
