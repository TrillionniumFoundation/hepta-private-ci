# PTQ residual mechanism: source review and a bounded weight-only audit

Status: DRAFT, zero array decodes, model evaluations, data downloads or new editor calls.

## Exact mathematical statement

Let r0 and r1 be the real residual vectors between a dequantized group and its
original weight group. The assertion |r1 dot h| <= |r0 dot h| for every h in R^d
holds exactly when r1=lambda*r0 for a scalar |lambda|<=1. If r0=0 this requires
r1=0. For nonzero r0, every vector in its nullspace must also be in the nullspace
of r1, so r1 is proportional to r0; testing h=r0 bounds the proportionality.
The converse is immediate. A full neighborhood of zero suffices by homogeneity.

The result still holds for two affine residual forms on every z in R^d, with
h=(z,1). A nonconstant denominator form has a zero affine hyperplane on which the
other form must vanish, implying proportionality. If the denominator is constant,
the other affine form must also be constant to remain bounded on all R^d.
The actual reachable feature set of a network is generally a smaller set; the
all-input equivalence is not necessary on that restricted set. A constant feature
coordinate alone is not the reason for the restriction. No assumption that Hepta
H49 ranges over all of R^49 is made.

For w=(49/100,49/100), q0=(0,0), q1=(1,0), the residuals are
r0=(-49/100,-49/100), r1=(51/100,-49/100). On h=(1/2,1/2) the
responses are -49/100 and 1/100; on h=(1/2,-1/2), 0 and 1/2; on
h=(1/2,0), -49/200 and 51/200. Matching a kernel's weight sum therefore
improves one direction and can worsen another. These are proof examples, not
three newly executed controls or evidence of a current Hepta checkpoint defect.

For a known random feature vector with mean mu and covariance Sigma, the squared
linear error is r^T Sigma r+(mu^T r)^2. A constant-feature or DC-like heuristic
does not supply Sigma, mu, action margins, graph occupancy or an NDU certificate.

## Exact arithmetic is a post-audit, not a replacement quantizer

The original quant.py implements RTN using source-native float32 scale arithmetic,
float32 division/rint and int32 clipping. It must first reproduce all original RTN
q/scale/bias bytes. Rational round(w/s) would define a different quantizer and is
not substituted. The original reference_methods.py uses float64 normalized
weights and float64 greedy sums/costs; its documentation's word 'exact' does not
make it real-arithmetic or a proven global optimization method.

The frozen Opus P2 text is parsed by the author's chunk_blocks and apply_edits:
last block for each chunk wins, chunks 1 through 11 are concatenated in order,
invalid lines are skipped and counted by the unchanged author body, and edits
outside a chunk's nominal rows are not silently removed. Only the final stored
patch is replayed. There is no LLM call or search for a better patch.

The two deterministic baselines are separate: DET_CONV balances the four
convolution layers and keeps FC unchanged; DET_CONV_FC additionally balances each
FC row. The unchanged complete author kernel_balance function is called once on the
four conv layers; the unchanged fc_row_balance is then called once on that
returned endpoint, retaining the original allocation and operation order. This
reuses the completed conv prefix for the FC variant. There is no per-group
replacement implementation and no repeated full conv computation.

For each saved group and each of RTN, P2_STORED, DET_CONV and DET_CONV_FC, the
post-audit treats the input F32 words as exact dyadic rationals. It separately
reports (a) exact q*scale-w and (b) exact RN32-dequantized-word minus w. Each report
keeps every residual coefficient, signed sum, l1 and squared l2, and the all-real-h
proportionality/contraction predicate relative to RTN. It does not change a code
or select a candidate using these post-audit results.

## Limits and interpretation

The core checks exact layer fields, positive finite scales, finite F32 values,
int32 codes in [-7,7], C layout and the exact public SmallCNN shapes (8,3,3,3), (16,8,3,3),
(32,16,3,3), (48,32,3,3), and (10,48). These imply 20,280 weights,
2,200 conv groups, 10 FC rows and 8,840 group-arm reports. They are
predeclared source-derived admission checks, not observations of decoded arrays. The
adapter checks the complete three original input identities before parsing any.
Deterministic and P2 endpoints must preserve all scales and biases; P2 and
DET_CONV must also preserve every FC code. Unexpected protected-field changes
refuse the predeclared scope while retaining the returned arrays and report.

Every original input, reconstructed RTN, stored-patch return, complete deterministic helper return,
candidate, dequantized array, exact group record and failure prefix must be
retained by the bounded adapter. Native internal scalar operations, greedy iterations and intermediate arrays
inside a helper that has not returned are unobserved. Complete helper returns
imply that their fixed 2,200/10 source groups were traversed, but this is not an
instrumented inner-iteration count. The body reports started
and returned helper calls, completed exact coefficients and groups, elapsed CPU and
wall under an independent owner. Partial results never become complete.

The current core, selected-function loader, reader and entry are DRAFT.
The entry rejects a DRAFT protocol. The proposal allows CPython 3.11 through 3.14,
NumPy 2.x (the author's pyproject requires NumPy >=2.0), Linux x86_64 little endian,
one CPU and four single-thread pool variables. It records the actual versions,
Python/NumPy extension bytes and CPU feature report before and after; it does not
claim the author's numeric profile or certify hardware RN/gradual. The native RTN
whole-word gate and the separate exact post-audit have distinct purposes. The
proposed body budget is 90 CPU /120 wall seconds, with 48 MiB full journal and
16 MiB reserved receipt space. A separately reviewed owner (100 CPU /150 wall,
child CPU 90/95, 2 GiB AS) and one-shot request remain required. No arithmetic
or controls have been run to calibrate or justify these as guaranteed completion. No author accuracy has been reproduced here.
The proposed weight audit is not an all-input network accuracy theorem, a dataset
experiment, a proof of optimal rounding, or a transfer result for Hepta Q/NDU.
