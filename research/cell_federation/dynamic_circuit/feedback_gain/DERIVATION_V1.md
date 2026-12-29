# Actual HMCELL3 / HCSN feedback gain extraction — prospective V1

Status: source-bound derivation and proposed native interface. This document does
not add a model invocation, numerical experiment, or runtime permission.

## 1. Source identity and existing execution boundary

The actual current source at tested commit
69a2dc90e58aba62cfd7b10874afd236c9080d7e includes:

- codex-rs/hepta-neuron/src/memory_model.rs, 13,769 bytes,
  SHA256 60f6a7be5f80ff60fa04e8433b29a395be4220f3cd3eebb8429a856690c8cc65.
  HMCELL3 owns immutable i16 tensors, validates the complete header, computes
  signed Euclidean half-up hidden rounding, hard-tanh, and raw i64 logits.
- tools/hcsn/direct_stem_20261227/hia_renewal/state_router.py, 9,409 bytes,
  SHA256 41560befd20a0248a0c94d095b2cc0dd13899b39029bd6d5576505f1cacede2c.
  The router centers features, forms a two-logit gap, encloses exp, and requires
  an unambiguous nearest-half-up probability word before mixing.
- research/cell_federation/memory_router_adapter/feedback/owner_step.py,
  4,640 bytes, SHA256
  2497b913da2dfe7e71e4085e637ccc2bf30351f2e5278a66ebd1abecec90fbb2.
  This binds real Memory origins to two-state host requests and checks the
  complete local numerator, half-up result and physical error.
- feedback/gain.py under that same directory, 9,477 bytes, SHA256
  fc39565e7f852deb1954185aa65817afc9a1fe87038a9015cda39059dd0a09c7.
- feedback/OWNER_PROFILE_V1.md, 15,364 bytes, SHA256
  d075bb1b2fd0b5c421497174bdf9962a6bb7b6335e740fc3f421b37108c09860.

The completed 12 native weighted-gain controls exercised a matrix inequality
checker, not this extraction. The completed live feedback trajectories used
their original separately frozen Rust builder and host owner. A future
extractor must bind its own compiled source; it cannot relabel those runs.

The older current memory_model source has an inline prediction implementation;
the integration tree also has later head-edit and ridge APIs. This derivation
uses the actual HMCELL3 numerical equations shared by those implementations.
No unverified equality of the complete two source trees is asserted.

## 2. Frozen complete operator

Set Q=2^24, S=4096, C=[0,1]^8. Four Cells have states (b_i,a_i).
For Cell i, use the five actual Q24 words (db_i,g_i,rb_i,da_i,ra_i):

    (11316612,170811,1120286,11930877,3731867)
    (11316612,205473,1252426,11733238,3702624)
    (11316612,245937,1430280,11502410,3668249)
    (11316612,292715,1660989,11235433,3628184).

Their local continuous map has matrix
M_i=[[db_i,g_i],[0,da_i]]/Q and offset [rb_i,ra_i]/Q.
Let C_i0=db_i+g_i, C_i1=da_i and s_ir=C_ir/Q.
All words are nonnegative; db+g+rb<=Q, da+ra<=Q, and C_ir<=3Q/4.
These checks establish the common physical cube and local row gains.

The two peers are (1,2),(2,3),(3,0),(0,1). The centered feature vectors
are +e_(2i+1)/4 and -e_(2i+1)/4, with temperature one.
An observed context anchor a lies in [-1,1]^4 and is constant.
The coupling is fixed lambda=1/4:

    d_i(m)=3 a_i/4+u_i(m)/4,
    p_i(f,m)=sigmoid((f_(2i+1)-1/2)/2+d_i(m)/4),
    F_i(v,f,m)=M_i[p_i v_peer0+(1-p_i)v_peer1]+offset_i.

The three vectors v,f,m are independent materialized inputs. A frozen full
map sets v=f=m=x. An actual asynchronous step may use different coordinate
ages in all three vectors; neither a diagonal-only derivative nor a single
current-state read suffices.

## 3. Memory coefficients obtained from actual immutable tensors

For the HMCELL3 artifact, write A_jh for first-layer i16 words, B_hk for
second-layer words, and biases as their actual final rows. The outer reference
encoder is E_j(m)=2m_j-1. The ideal hidden function is hard-tanh of
sum_j (A_jh/S) E_j(m)+bias_h/S. The ideal output u_k clips the second
affine layer to [-1,1]. Only actual heads k=0,1,2,3 are selected; at least
four real output heads and exactly eight input coordinates are required.

Define exact nonnegative integers, directly from those decoded tensors:

    R_h = sum_j |A_jh|,
    G_kj = sum_h |B_hk A_jh|,
    T_k = sum_j G_kj,
    J_k = sum_h |B_hk| (R_h+S).

Hard-tanh and clipping are nonexpansive. Hence the global component bound is

    |u_k(m)-u_k(m')| <= sum_j L_kj |m_j-m'_j|,
    L_kj = 2 G_kj/Q.

Biases have no input gain, but remain in the complete artifact identity and
in the actual function. The source applies no ReLU assumption. Saturated
units may make this sufficient bound conservative.

The registered strong live profile is implied by T_k<=Q and J_k<=2Q
for each selected head. These are whole-domain tensor checks; a small weight
edit or unchanged readout at one current query does not imply them.

## 4. The state-dependent route term is essential

For any two materializations, sigmoid's global derivative bound gives

    |p_i(f,m)-p_i(f',m')|
      <= |f_(2i+1)-f'_(2i+1)|/8
         +lambda sum_j L_ij |m_j-m'_j|/16.

To bound the output, add and subtract the old values mixed by the new p.
Each output coordinate of M_i(v'_peer0-v'_peer1) has absolute value <=s_ir,
because the two old peer states lie in the unit cube. Therefore

    |Delta F_ir|
      <= sum_c M_i,rc [p_i |Delta v_peer0,c|
                        +(1-p_i)|Delta v_peer1,c|]
         +s_ir |Delta f_(2i+1)|/8
         +s_ir lambda sum_j L_ij |Delta m_j|/16.

The second and third terms are exactly the missing state-dependent routing
terms in a fixed-mixture-only argument. They do not vanish.

For the diagonal full map, define A(p) by the value-routing entries above,
plus the fixed feature entry s_ir/8 at coordinate 2i+1 and the fixed Memory
entries s_ir lambda L_ij/16. A(p) is affine in each row's p_i.

For every sigma in {0,1}^4, let A_sigma replace each p_i by sigma_i while
retaining BOTH fixed feature and Memory contributions. Then A(p) is a
convex combination of the 16 A_sigma matrices, with weights
product_i p_i^sigma_i(1-p_i)^(1-sigma_i). The weights are nonnegative and sum
to one. Consequently one positive w and kappa<1 satisfying
A_sigma w<=kappa w for all 16 matrices also satisfy A(p)w<=kappa w.

This is a finite family of sufficient comparison matrices, not a claim that
one of the fixed-route functions equals the state-dependent feedback map.
Their common norm proves contraction after the route-variation terms have
already been included. Independently maximizing both peer values to weight
one would double the value-channel row sum and lose this convex structure.

For asynchronous v/f/m, bound each separately aged coordinate error by the
same w_j times the enclosing history error. Nonnegativity then gives exactly
the same common row inequality, even when the three ages of coordinate j
differ. Parameters from older versions require the same checked common
profile and a separate complete-map drift/parameter-age argument.

## 5. Exact Q24 matrices for the native primitive

At lambda=1/4, each routing-vertex value entry is an exact local coefficient
word. The feature word is ceil(C_ir/8), and the Memory word for coordinate j is

    ceil(C_ir G_ij/(32Q)).

Add these contributions at their actual coordinates. A coordinate may
receive multiple contributions, so checked sums are required as well as
checked products. Every division rounds OUTWARD; it is not the physical
half-up state quantizer. Round-off conservatism in a proof matrix must not
be subtracted from the physical error or silently forgiven at the threshold.

The 16 complete 8x8 nonnegative u64 matrices can then be passed to the actual
WeightedGainProfileV1 checker. Its checked u128 row products and sums validate
the rounded matrices. Since each dominates its ideal vertex, the argument
above remains valid. Uniform weights Q and target kappa=111/128 are the
registered profile. The actual coefficient margins permit a finite check;
a future tight-boundary candidate may be refused because of outward rounding.

The proposed native extractor reads the existing MemoryCellArtifactV1's
actual immutable tensors in a private child module, not a caller-supplied
list of inferred gains. It copies complete local coefficients and anchor
words, fixes the outer encoder/feature/temperature/support/lambda profile,
retains the artifact binding, and constructs every matrix itself.
It still cannot grant source authority, scheduler coverage, owner adoption
or utility. Those remain separate runtime obligations.

## 6. Physical quantization remains a perturbation

The actual Q24 state word X_j is encoded as
q_j=floor((2X_j-Q+S/2)/S), so the normalized encoder error is at most1/(2S).
HMCELL3 adds one hidden half-up rounding with normalized error <=1/(2S).
Nonexpansiveness gives

    hidden error_h <= (R_h+S)/(2Q),
    output error_k <= J_k/(2QS).

Optional clipping can tighten this bound; the uncapped expression is already
sufficient under J_k<=2Q. The raw head dot product has no third quantizer.
The context's actual clipped anchor is part of the function definition.

The host route probability word contributes at most1/(2Q) to a mixed
coordinate; the host mixer contributes another1/(2Q). The local half-up
pair contributes1/(2Q). Thus the fixed-drive output error is
(s_ir+1/2)/Q, at most5/(4Q). Through the Memory-driven probability, add
s_ir lambda output_error_i/16. At lambda=1/4 the resulting per-output bound is

    epsilon_ir <= [128 S C_ir+64 Q S+C_ir J_i]/(128 Q^2 S)
               <=197/(4Q).

This bounds the actual quantized program against the continuous full map.
It does not assert the discontinuous program itself is contractive or has
one fixed point. Softmax interval failure, invalid raw input, missing return,
or failed publication is not an approximate successful step.

For nonunit weights, physical error must be converted to the same weighted
norm. V1's unit weights avoid that additional convention.

## 7. Subsequent head-edit admission and execution obligations

A future head-only edit must keep the complete first-layer tensors, outer
encoder, local coefficients, routing features, lambda and actual anchor
fixed. For each selected output, the existing same-input integer head bound
B_i=S sum_h |Delta B_hi| includes the bias row. Clipping gives
U_i<=min(2,B_i/Q), a uniform ideal-drive bound on the same m.

The whole-map drift is at most
max_i,r s_ir lambda U_i/16 <=3 max_i U_i/256.
This is function drift, not fixed-point drift. Active-to-candidate comparison
must cover the whole final proposal; two individually small staged increments
cannot each consume the same transition budget.

For an explicit future synthetic profile, changing first head word
4090 ->4093 ->4096 retains both endpoint T/J bounds. A budget delta=200/Q
would admit the +3-word candidate (bound144/Q) but refuse an aggregate
+6-word candidate (bound288/Q) relative to the original active endpoint.
No such candidate is adopted or executed by this document.

An actual online transition must obtain a real Rust readout under the selected
artifact, preserve three read clocks and the entire source/parameter lineage,
hold authority through completion/publication, atomically publish once, and
retain poison plus the correct pre- or post-publication state after failure.
Rejecting a proposal must preserve an already pending valid proposal. A zero
selected-function change must not manufacture a new training generation.

A new finite source-bound protocol is required before any such model execution.
It must distinguish actual artifact decode/gain/head-bound calls, real Memory
predictions, host pair updates, publication, failure and unknown completion.
This note supplies the extractor proof and the admission expression; it is
not an implemented editing owner, a useful-work qualification, or a claim of
foundation-model learning.
