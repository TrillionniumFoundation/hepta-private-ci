# Reference integer-RNE head: actual formatter delta and final source binding

## Decision

PASS for the complete source-equivalence review and the two final publication bindings below. No blocking semantic change was found. This is the required post-format delta review of the actual native run; it does not assert that the formatted postimages were themselves compiled or tested.

The actual tested originals remain production 9130f005a04c4a9310514c0ed3fd37c7aa79f686 and observed sidecar 2a88102fa2e1e760dfd8c4a2019633d4ce163a28. Their native evidence remains separate from the formatted production 682a59af0c197b1ddde85eb6d3d6ddd97f6cbf93 and sidecar 68540c5d090db71054ed23ad0b9d775d9d43db38. The original RESULT and MANIFEST are retained unchanged, including formatted_sources_qualified=false and CHANGED_PENDING_COMPLETE_DELTA_REVIEW_AND_NEW_PIN_BINDING. This receipt is the separate review that supplies the publication binding.

## Whole-source verification

All eight input texts were read completely through ordinary Git and their full byte count, SHA256 and Git blob identity were recomputed. The actual two full unified diffs were read, parsed with exact source and destination headers, and applied in both directions. Every hunk coordinate, context line, removed line, added line and trailing untouched source segment was accounted for. Production has four hunks, 8 removed and 36 added lines; sidecar has three hunks, 12 removed and 51 added lines. Both complete forward reconstructions equal the actual postimages byte for byte, and both reverse reconstructions equal the actual native-tested originals byte for byte.

A second check tokenized the fixed Rust sources while preserving complete comments, string and character literals, identifiers, integer literals and multi-character operators. Its scope is these pinned sources, not a general Rust parser. The production normalization permits exactly three individually unique changes: the trailing comma after the bias parameter of affine16_bits; the trailing comma after bytes[offset + 3] in read_word's fixed array; and the trailing comma after the sigma parameter of image_head_bits. After those three explicit reversals, all 2,073 production tokens equal the original. Array constants, primitive operation order, range/error guards, rounding logic and response commit behavior are unchanged.

The sidecar normalization permits only the unique six-item import expansion from use head::{Error, OUTPUTS, PARAMETER_BYTES, REQUEST_BYTES, RESPONSE_BYTES, WIDTH}; to six ordinary item imports. After reversing that expansion, all 1,445 tokens equal the native-tested sidecar. Remaining differences are whitespace and line wrapping. Assertions, expected vectors, five method names, fixture counts, validation/error expectations and the two complete actual-response write lines are unchanged. No test or assertion was removed. The unchanged candidate-era comment saying “Not yet executed” is historical source text, not this review's execution claim.

The replay executed 4,414 checks in JavaScript. This count is source/identity/control-record checks, not 4,414 native tests. Checker f80946786b59b1f15b8f63ff9f02108a9e3af268; complete computed result d018edbab4af3891a57cb3dce603a6a1e08eb0a0. Call checkReferenceHeadFormatDelta(input, I), with all eight complete input texts keyed exactly as result.input_pins and the existing integrity helper ecfc9c63df9f85c23432d86c4249f37f9a4b88d6.

## Actual evidence and scope

RESULT a3f79aa8c81fec286e79942b0e76440ad93fdf65 and MANIFEST b6d20acf811d18c5f4c95b9679cc356e609400ce bind the two old and two new complete sources at original/tested/after/formatted paths, plus both actual diff stdout files. The original nine source/data identities are equal before and after tests. The seven non-Rust fixture identities remain unchanged through formatting.

The complete command record places standalone edition-2021 test compilation at ordinal 15, the five exact test invocations at ordinals 17–21, and actual just fmt at ordinal 24. Each method reports one pass, zero failures/ignored/measured, and four filtered tests. The required formatter returns 0. The two final git diff --no-index commands return the expected 1 for a nonempty diff. All 29 commands report no timeout, capture overflow or supervisory issue. There is no Rust compilation or test invocation after fmt. The parent reports four complete native response comparisons to the independent oracle fixtures; broader original-log/binary/archive acceptance remains ROOT's separate responsibility.

This reviewer did not call H, run Rust or Python, reconstruct the native test binary, mutate refs, install anything, or rerun any scientific procedure. The source-delta review does not replace ROOT's whole H/log/archive receipt validation and does not claim new full-model execution, training, GPU or HIA integration, or certification of any old MKL-backed J1/J2 trajectory.

## Final publication mapping

| Publication path | Actual native-tested original | Independently equivalent formatted publication |
|---|---|---|
| experiments/multimodal_output_portfolio/control/continuation_20261217/root_r24/reference_head_rne/reference_head.rs | 9130f005a04c4a9310514c0ed3fd37c7aa79f686, 9,679 bytes | 682a59af0c197b1ddde85eb6d3d6ddd97f6cbf93, 9,816 bytes |
| experiments/multimodal_output_portfolio/control/continuation_20261217/root_r24/reference_head_rne/reference_head_tests.rs | 2a88102fa2e1e760dfd8c4a2019633d4ce163a28, 6,130 bytes | 68540c5d090db71054ed23ad0b9d775d9d43db38, 6,444 bytes |

The safe publication statement is: the original exact sources passed the recorded native qualification, then the actual formatter produced the two postimages, and complete independent delta review found only the enumerated semantically inert formatting changes. The postimages did not receive a second compile/test run.

The small new replay source can be included at experiments/multimodal_output_portfolio/control/continuation_20261217/root_r24/native_review_supplement/reference_head_format_delta_check.js (12228 bytes, f80946786b59b1f15b8f63ff9f02108a9e3af268) in the pending supplemental fmt source list. It adds zero fixed-repository semantic coverage credit.
