# Native HIA MEM norm qualification, version 1

This is a new, bounded research operator slice. It implements the already proved
same-quantized-artifact error numerators in actual HIA code. It does not change
the product module registry, old numeric/power studies, confirmation data,
production NLL/VERIFY/FRESH_GATE, or a running owner. No learning is executed.

## Fixed prior sources and compiler

The reference MEM kernels are `hia/memory_cell_q12_{dot,clip,logits}.hepta` from
product base `e20ab931d1ebe5c4facf218a1e08df998b90c58c`; the qualified native-core
source is `e86862f626c57ae1cd24dfe3188af4d6605a54fe`, documented at
`6d0f4e4852580f7a810ceea49a64a1a5ef25b6ec`. Their integer rules are unchanged.
The toolchain is Hepta `ef784f65c50bcc3c72ffffbb715caadcf0f96b44`. Reuse its
already qualified B3 image, 679927 bytes, SHA256
`8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a`.
`assemble_program` only parses/checks HIA; actual ELF generation uses that B3
image through the existing isolated `compile_stage`. The original independent
ELF inspection and GNU `ld` then produce two local shared objects exporting
`f0`. This is two new component builds, not a new 83-module or bootstrap run.

## Artifact and buffer contract

The canonical MEM artifact has a 24-byte `<8sHHHHII` header: `HMCELL3\0`,
version 1, n, h, b, Q=4096, count `(n+1)h+(h+1)b`, followed by signed int16
row-major matrices. Each layer's final row is its bias. Parse one immutable
byte snapshot and retain its digest; extract W and V without their bias rows.
Same-artifact biases are exact in both references, so they add no error term.
Different bias bytes can change model outputs while retaining identical norms.

`buffer_contract.json` specifies the entire new ABI. Keeping shape metadata in
a separate buffer allows W at n=512,h=1024 to occupy exactly 1048576 bytes.
The largest phase-1 packet is 8240 bytes; V is at most 65536 bytes; phase-2
output is at most 560 bytes. The full canonical artifact may exceed 1 MiB;
only the individual native-call buffers obey this limit. Buffers must be
disjoint, remain stable during a call, and belong to the same held artifact.
The packet is neither a signature nor proof of artifact identity. A different,
in-range packet cannot be detected by this arithmetic interface. Host custody
and production currentness are separate prerequisites, not supplied here.

Every header/shape/length check, including a complete stage-2 norm-range scan,
precedes the first store. Rejection returns 0xffffffff without changing any
buffer. Success returns 0 and changes only output. Source and workspace stay
unchanged. The checks do not claim rollback after arbitrary process failure.

## Exact range argument and two references

Treat each encoded int16 as unsigned u in [0,65535]. Its magnitude is
`u >= 32768 ? 65536-u : u`; both eagerly evaluated operands are safe and
the value for -32768 is 32768. No signed negation or abs overflow occurs.
Every stage-1 partial sum is nonnegative and at most
`Q+512*32768 = 16781312`. Stage-2 weighted terms are at most
`32768*16781312`, and every prefix sum is at most
`1024*32768*16781312 = 563087392374784 = 2^49+2^37 < 2^50`.
The unweighted sum is at most `1024*32768 = 2^25`. All arithmetic is checked
u64, including offsets. Valid dimensions bound every address and multiplication
before use; no saturation is performed. These are exact numerator maxima for
the admitted matrices, not necessarily attainable maxima of model error.

For Q24 integers q in [-Q^2,Q^2], native conversion is
`F=floor((q+Q/2)/Q)`. Hidden H is
`clip(floor((sum_i F_i W_ij+Q B_j+Q/2)/Q),-Q,Q)`.
Raw logit L is `sum_j H_j V_jk+Q C_k`, representing L/Q^2.
Twelve-bit reference uses exact real inputs F/Q; 24-bit reference uses q/Q^2.
Both references use the *same quantized parameters* divided by Q and the same
continuous hard-tanh hidden clip. They are not an un-clipped affine model.

Let N_j=Q+sum_i |W_ij|. The input conversion error is at most 1/(2Q),
hidden rounding contributes 1/(2Q), and hard-tanh is 1-Lipschitz. Consequently
`e12_k = sum_j |V_jk|/(2Q^2)` and
`e24_k = sum_j |V_jk| N_j/(2Q^3)` bound each raw-logit error. The operators
return the integer numerators, without floating-point division. They do not
include errors from converting different floating-point weights into int16.

Apply owner clipping only when both compared targets use that same +/-8 clip;
then per-logit error is at most min(e,16). Independent binary NLL is
1-Lipschitz; mean bit NLL uses the mean of the per-logit bounds. Softmax NLL
instead permits `e_y+max_k e_k`. If the specified normalized clipped binary
loss divides by 9, divide its bound by 9. Padding to max(b,5) uses exactly
matching zero coordinates on both sides and the declared loss divisor. A
paired source/candidate gate adds both endpoint bounds. If native deployed
loss itself is the target, its numerical improvement is real; these corrections
are needed when transferring a claim to the stated continuous reference.

## Frozen execution plan

Freeze these sources, this plan, the contract, build/check scripts and their
SHA256 manifest before the first assembler/native build or numerical run.
Use a fresh output directory and preserve every failure and intermediate
compiler receipt. No confirmation or model-selection data are read.

Eight fixed model fixtures: zero weights with low/high extreme biases; the
prior scalar opposite-rounding source/candidate; a hard-tanh saturation case;
a 7x5x3 mixed-sign matrix; W containing all 65536 int16 values exactly once
at 256x256, with b=3; and the maximum 512x1024x32 all--32768 matrix.
Check exact phase-1 and phase-2 bytes against independent Python integers and
Fraction denominators. For the six small fixtures, also invoke the three
already qualified MEM shared objects and compare their actual raw logits
with both exact continuous references. Those old objects are pinned by SHA;
this is a small arithmetic check, not another Rust/product qualification gate.

Reject malformed header/phase/Q/dimensions, truncated/oversized buffers and
stage-2 norms below Q or above their shape bound, including a bad last norm.
Check source/workspace equality and 16-byte canaries on every invocation;
rejects must preserve every output byte. Report actual counts and elapsed
time, compiled/source identities, failures and post-run source drift. No test
may replace native results with the oracle or invoke an alternate compiler.
