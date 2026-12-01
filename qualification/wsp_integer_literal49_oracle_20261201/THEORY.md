# Integer RN-even oracle for the fixed 49-product readout

Status: DRAFT / NOT_RUN. This document proves the specified integer algorithm.
It does not assert a successful control run, a private-array comparison, a
qualified NumPy dispatch, a generated H matrix, or a policy-quality result.

## 1. Interface and accepted domain

The new module exposes add_words(u, v), mul_words(u, v), and
dot49_words(H49, Q49). Each input is a built-in Python int in [0, 2^64).
The word is an IEEE 754 binary64 bit pattern. Exponent field 2047 is rejected,
including both infinities and every NaN payload/signaling form. bool and
integer-like external scalar classes are rejected rather than implicitly cast.
The consumer must explicitly provide its authenticated 49 words in original
coordinate order.

prepare49 makes an immutable copied cache of the 49 admitted words and their
exact dyadic decodings. dot49_prepared uses two such caches. This immutability
is a cooperative-source convenience, not an adversarial Python security
boundary. The consumer's source and input authentication remains mandatory.

Finite results, including signed zeros and subnormals, are returned as uint64
words. A finite operation that would round to infinity instead raises
OracleError(FINITE_OPERATION_OVERFLOW), with the correctly signed infinity
word recorded as a diagnostic. It never returns a fabricated finite value or
continues the dot through an infinity. No NaN/Inf propagation, IEEE exception
flags, non-nearest modes, or flush-to-zero arithmetic are claimed.

## 2. Exact decoding and rounding proof

For exponent field E and fraction F, a finite nonzero word represents:

* E = 0: (-1)^s F 2^-1074.
* 1 <= E <= 2046: (-1)^s (2^52 + F) 2^(E-1075).

The implementation removes only exact trailing powers of two from the
positive integer significand and adds them to its integer exponent. It
retains the original sign bit, including when the significand is zero.
This changes neither the represented value nor its original word.

For a positive integer n times 2^e, let k = bit_length(n) - 1 + e. The
binary64 quantization exponent is h = max(k - 52, -1074). If h > e, divide
n by 2^(h-e). The remainder is compared by integers to the exact halfway
value; increment the quotient iff the remainder exceeds halfway, or equals
halfway and the quotient is odd. If h <= e, a left shift is exact.
This is the nearest-lattice-point rule with ties to the even significand.

A rounded significand below 2^52 at h = -1074 is a subnormal. Zero keeps
the exact nonzero value's sign. A rounded significand equal to 2^53 is
renormalized by shifting it once and increasing h once. Otherwise a normal
result has field h + 1075 and significand in [2^52, 2^53).
Field >= 2047 is precisely finite-to-infinity overflow under RN-even,
including the tie above the largest finite magnitude. The implementation
reports overflow instead of accepting the infinity.

This covers the halfway-to-zero case, the odd/even subnormal ties, the
subnormal-to-normal boundary, normal binade carries, and the finite-to-
infinite boundary with the same integer rule. There is no floating-point
intermediate, decimal conversion, or dependence on host MXCSR.

## 3. Multiplication and addition are separately rounded

Multiplication forms the exact integer product of the two significands and
adds their exponents, then calls the rounder once. Zero-product signs use
the XOR of operand sign bits, including -0 times a negative finite value.
A nonzero product that underflows to zero also preserves its exact sign.

Addition aligns the two exact dyadics at the smaller exponent and adds
signed integers, then calls the same rounder once. An exact cancellation
of nonzero operands returns +0 in RN-even. Of the two-zero cases, only
-0 plus -0 returns -0. If exactly one operand is zero, the other original
word is already the correctly rounded result.

These are two different primitives. dot49 never merges a product with an
addition and never rounds the exact total dot only once.

All public operands have at most 53 significand bits. A product has at most
106 significand bits. For an addition, exact alignment at exponent >= -1074
needs at most 2098 magnitude bits per finite operand, and at most 2099 bits
for their sum. Normalized operand exponents lie in [-1074, 1023]; product
exponents lie in [-2148, 2046]. Thus the private rounder's shifts and
temporary integers are bounded by the admitted word domain. Python
integers do not have a machine-integer overflow path. The fixed row length
prevents a caller-selected recursion depth or unbounded sum length.

## 4. Binding the 49-coordinate tree to original source

The authenticated original strict_scores computes the product tensor
(H[lo:lo+256, None, :] * rows[None, :, :]) and then sum(-1). Its explicit
multiply creates the rounded binary64 products before reduction. The
relevant original matrix has four readout rows, with the first three Q
rows selected by the new consumer. Generation of H, all belief/exp code,
and policy/DP evaluation are outside this oracle.

The inspected NumPy 2.3.5 source establishes the proposed reduction tree:

1. The float64 add ufunc has scalar Zero = PyLong_FromLong(0). The numeric
   legacy array method packs/caches that identity in the destination dtype.
   PyUFunc_ReduceWrapper fills the result with that initial value; copying
   a first operand is the separate no-identity branch, not this add case.
2. Its pairwise reduction branch adds DOUBLE_pairwise_sum to the initialized
   accumulator.
3. PW_BLOCKSIZE is 128, so n = 49 uses the eight-accumulator branch.
4. Initialize r0..r7 with p0..p7. At blocks 8,16,24,32,40, update each
   rk = RN(rk + p[block+k]); this is 40 additions.
5. Combine as ((r0+r1)+(r2+r3)) + ((r4+r5)+(r6+r7)), seven separately
   rounded additions.
6. Add p48, then add the positive-zero reduction identity.

The new source uses exactly this tree. The final identity addition matters:
an all-negative-zero pairwise result becomes positive zero. The source
orders the identity as +0 plus the pairwise result, matching the reduce
update. Commutativity is not invoked to justify NaN behavior, because
nonfinite operands are outside the accepted domain.

The NumPy tag v2.3.5 resolves through tag object
ad4c444bd5acdd2856ff39209c65b50db3d20790 to commit
c3d60fc8393f3ca3306b8ce8b6453d43737e3d90. SOURCE_ORIGINS.json retains
the complete source-file byte lengths, Git blobs, and SHA-256 values.

The intended product tensor is C-contiguous float64 with shape (n,4,49),
positive last-axis stride 8, and reduction only along that last axis. Its
output mapping has zero stride on the reduced axis, which is the source
reduce branch's destination/accumulator form. The 49-element reduction is
not an assertion for arbitrary transposed, mixed-dtype or masked inputs.
The original consumer must gate the actual shapes/dtypes/layout rather
than infer them from a model name. A caller-selected initial, where mask,
altered reduction buffer policy, or a split inner loop is outside the
source-tree assertion unless separately justified before execution.

This is a source-defined oracle, not a proof that every arbitrary NumPy
wheel, dtype, stride, iterator chunk, compiler flag, or hardware mode uses
that path. The future consumer must admit float64/contiguous 49-coordinate
products, the actual numeric capsule and source contract, and compare
every observed target Q word. Failure is a qualification failure, not a
reason to substitute a different tree. A successful finite comparison
would cover only those original arrays under that observed capsule.

## 5. Work accounting, prefix preservation, and budgets

Each returned dot contains exactly 49 multiplications and 49 additions:
98 IEEE word primitives. The proposed fixed workload is:

* 14,413 original H rows.
* Three other frozen heads, each with three Q rows.
* 129,717 dots.
* 6,356,133 rounded multiplications and 6,356,133 rounded additions.
* 12,712,266 total word primitives, excluding input decoding and bookkeeping.

Predecoding does not change these counts. It saves repeated word decoding;
its actual CPU, allocation, and setup time must still be included by the
consumer. No generation of H is charged to or qualified by this helper.

The dot keeps completed products, current accumulators, balanced nodes,
and actual attempted/completed multiply/add counts. OracleError carries
that local prefix, the failed phase/index, and the last returned primitive
word. Computed primitives and retained product-list length are separate.
The optional audit dictionary receives the same private snapshot. It is
diagnostic state; only a normal return establishes RETURNED.

The consumer checks budgets before a row/chunk and durably saves all
returned words at a fixed chunk boundary of at most 32 rows before its
next budget check. A mismatch also retains the actual NumPy frame and
all returned oracle words. Arithmetic failure retains OracleError.prefix.
Hard termination or storage failure may leave only the last durable
prefix, so exact unobserved work must not be inferred from its length;
the outer waited CPU/wall result remains required.

The DRAFT private consumer limits proposed by runtime are 300 CPU seconds /
360 wall seconds for the body and 320 CPU / 390 wall for the outer owner,
one core and 2 GiB address space. This module does not authorize that run.
Its two public controls contain one fixed 4,096-dot dense timing sample
(200,704 multiplies + 200,704 additions). The sample is not a worst-case
private workload bound. Any pre-dispatch budget revision needs a new
declared profile, not an adaptive change after seeing private results.

## 6. Exactly two new public controls, not yet run

Control 1 compares hand-derived boundaries and a fixed finite word grid
against the unchanged qualified Fraction/ratio RN source. It covers odd
and even ties, cancellation, both zero signs, subnormal transitions,
overflow, and rejection of nonfinite/malformed inputs. The old four
checker controls are not rerun and do not qualify this new multiplication
or the new dot.

Control 2 has analytic tree counterexamples:
the eight-lane tree can retain a 1 lost by a left fold; the balanced
seven-add merge can differ from a flat fold; and separately rounding
(1+2^-27)(1-2^-27) before adding -1 gives zero instead of the exact-dot
value -2^-54. Fusing that multiplication specifically with the -1 addition
also retains -2^-54; this does not exclude all FMA schedules (for example,
fma(a,b,0) followed by a separate subtraction still rounds the product first).
It also tests the 49th tail and final +0 sign, successful
work counts, product/add overflow prefixes, input rejection, prepared
cache copying, and the one fixed public timing sample.

There is no NumPy import or private array in either control. These tests
are a finite implementation check, not exhaustive validation of all
2^128 operand pairs. The mathematical argument and source binding remain
separate evidence from any future control outcome.
