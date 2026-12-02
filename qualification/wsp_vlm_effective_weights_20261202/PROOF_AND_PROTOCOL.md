# Effective weight semantics of the released VLM edits

## Question and fixed scope

This study independently checks every edit tensor in all 17 bundles at Misraj/wsp_bundle revision 03e292f73f128baadf5f59f89378303d6a7e7f23. They specify Qwen/Qwen3.5-0.8B revision 2fc06364715b967f1860aea9cf38778875588b17, BF16 model execution, and F32 stored replacements. This is a weight and arithmetic study, not an additional neural quality evaluation.

The set contains five unedited base bundles and twelve agent-run bundles; one agent run submits an empty edit. Fifteen replacement tensor versions refer to five distinct base tensors. Selection is the complete fixed release, not a subset chosen for a favorable numerical result. Prior published aggregate outcomes and manifests have already been read; no blinded selection claim is made.

The original archive inventory encountered a connection reset and a later timeout. Both complete prefixes remain preserved. The last missing archive was retrieved separately by its fixed revision, size and LFS SHA256. Previously verified archives are reused. No original model execution or training is retried.

## What is authenticated

Each complete published archive must match its HF LFS size and SHA256. Each replacement safetensors member must match the previously recorded complete member SHA256 and have exactly one F32 tensor with its declared name, shape and byte range.

The base file is 1,746,942,600 bytes. We read its fixed-revision safetensors header and five explicit HTTP byte ranges. Each response must be HTTP 206 with the exact Content-Range and total file size. Every selected BF16 tensor must independently match the base_sha256 in all relevant released manifests. A tensor hash is not a verification of the complete model file. The whole-file LFS SHA is metadata only in this experiment.

The F32 replacement is rounded to BF16 by an independent integer implementation of round-to-nearest, ties-to-even. Its complete BF16 payload must match the published effective sha256. We count numerical changes independently, distinguishing the sign bit of zero. The counted numerical changes must equal the published manifest count. Casts producing nonfinite values are rejected by this analysis.

Source files and all input identities are checked before and after the study. Only private copies of public base tensor bytes and proof artifacts are written. No serving model or published bundle is changed.

## Exact rounding

For a finite F32 encoding u, let h = u >> 16 and l = u & 65535. The magnitude encoding rounds down for l < 32768, up for l > 32768, and toward an even retained low bit at equality. The integer formula is

    (u + 32767 + ((u >> 16) & 1)) >> 16.

Unsigned 64-bit addition prevents intermediate overflow. The same encoding rule applies to either sign. The implementation separately rejects a nonfinite rounded result. The controls exhaust all 32,639 adjacent nonnegative finite BF16 pairs at the midpoint and its immediate F32 neighbors, and check negative midpoint ties. They additionally exercise both zero signs, subnormal/normal boundaries and maximal finite BF16 values.

## Exact Frobenius displacement

A finite BF16 number is m * 2^e, with signed integer |m| <= 255. An inner product of two selected tensors is a sum of integer products grouped by e_left + e_right. Each bucket is accumulated in binary64, but every intermediate integer sum has absolute value at most

    N * 255^2 < 2^53.

For N = 3,670,016 this bound holds with substantial room. Products and every possible intermediate bucket sum are therefore exactly representable; the grouping does not depend on approximate summation. The final weighted sum uses Python arbitrary-precision integers and a power-of-two denominator.

The squared displacement is computed exactly as ||C||^2 + ||B||^2 - 2<C,B>. The relative squared Frobenius norm is an exact rational number. Only its displayed square root is approximate. Comparing its six-decimal display to the historical float32 norm is diagnostic, not a replacement for the exact identity gate.

## Rank certificates without a singular-value tolerance

All finite F32 and BF16 entries are dyadic rationals. Since p = 65521 is an odd prime, there is a ring map from dyadic rationals to F_p: m * 2^e maps to m * pow(2,e,p). A nonzero determinant modulo p implies that the corresponding rational determinant is nonzero. Thus the rank over Q, and over R, is at least that minor's order.

For each tensor version, select the first at most 64 rows and columns containing effective BF16 changes. This deterministic support-based choice only constructs a certificate; it is not a quality or model selection procedure. Compute modular Gaussian elimination, retain the pivot row and column indices, and independently compute the determinant of their original square submatrix. Preserve the original BF16/F32 words and modular matrices in a small NPZ certificate.

Perform this for both the published F32 replacement minus the BF16 base and the effective BF16 replacement minus that base. The result is only a lower bound on exact rank. Rank zero of the chosen minor does not imply zero rank of the complete update. A high exact rank does not imply a large distance from a low-rank approximation, and does not establish that the agent's construction was not low-rank before floating-point additions and casts.

This distinction matters to a native weight-space planner: a low-rank symbolic proposal, a stored matrix difference and the actually applied dtype-rounded matrix difference are different objects. The owner must authenticate and constrain the object it actually applies.

## Budgets and limits

One complete static audit; five base range requests, no model downloads beyond those ranges, no neural forward, no optimizer or parameter search. CPU budget 180 seconds, wall budget 540 seconds, external process deadline 600 seconds, memory limit 2 GiB. Downloaded prefixes and partial files are retained. A deadline, identity mismatch or arithmetic failure yields INCOMPLETE with the preserved prefix.

The historical source identities were recovered from immutable official Git history. Recomputing the published code_hash algorithm across all 18 wsp Python/Markdown files gives 0c09add8b67113e7 at cf679018c12c21a869265dfde4edc191e630eec7, and f662f10a8c235f8f at c5eeac244074bee39dee4f1230cccc9b0417f7c0. Both match the corresponding historical run_info hashes. The full SHA256 and each source file's Git blob and SHA256 are retained. Current commit 0f800bf2bb292cef4040d00bb440da5da5e86e21 hashes to 960ce63de5d3bec7 and is not substituted for them. The edits.py blob 8d4a5795c553bff9a4faaaeefee72d5404db0cb9 is identical in all three trees, so its cast/hash/count semantics are directly tied to the historical bundles. A matching short code hash is provenance evidence, not an authentication of untracked files or the historical Python/GPU environment. No current-harness test result is attributed to an old run.

The experiment certifies published weight artifacts. It cannot certify OCR, handwriting, mathematical reasoning, generalization, equivalence to fine-tuning, or a trading return. Those require actual matched evaluations and remain separate.
