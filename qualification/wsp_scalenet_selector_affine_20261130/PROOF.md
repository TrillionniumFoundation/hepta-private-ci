# Selector compilation of three affine readouts

Status: mathematical source review and proposed manufactured qualification.
No actual checkpoint, pooled array, new candidate, model forward, optimizer,
or unseen-world draw is created by this document or compiler.

## 1. The exact existing computation and edit scope

The frozen ScaleNet class first forms a 692-coordinate pooled vector u, then
computes h = P^T u, z_j = W_j (h - c_j), and normalized output N_epsilon(z_j).
Here P has shape 692 by 64, each of the three W_j has shape 16 by 64, and
each c_j has 64 coordinates. The source class is 1510 bytes, SHA256
440e86468adbb9c2fcd924ef360459e09b97abe66817e5df0bafc09f2e11079c.
The earlier complete public class excerpt is independently pinned in the
source-boundary qualification. This is a readout-family theorem, not an
assertion about a different architecture.

Allowing these buffers to change permits 44288 projection words, 3072 head
words, and 192 center words: 47552 F32 words. The remaining 1000060 words
in the actual 1047612-word checkpoint must remain protected. A native
compiler returning these three buffers does not itself authenticate the
other tensors, model metadata, original checkpoint, data, or runtime.
Those are mandatory later transaction-owner bindings.

The target consists of three A_j in R^(16 by 692) and three a_j in R^16.
Its intrinsic affine freedom is 3*(16*692+16)=33264 real coefficients.
The number of writable state words is not this intrinsic dimension.
The construction is not restricted by the older Hepta Neuron Q147 sphere.

## 2. Selector theorem, including rank-deficient targets and arbitrary bias

For every j in {0,1,2} and k in {0,...,15}, place row k of A_j into column
16*j+k of P'. Set columns 48,...,63 to zero. Define W'_j to select those
sixteen columns in order. Set c'_j[16*j+k] = -a_j[k], with all other
coordinates zero. Equivalently,

    P' = [A_0^T, A_1^T, A_2^T, 0_(692 by 16)]
    W'_j[k,l] = 1 if l=16*j+k, otherwise 0.

Then, in exact real arithmetic,

    W'_j (P'^T u - c'_j) = A_j u + a_j

for every u in R^692 and all three views simultaneously. Each coordinate
follows by substitution; no inverse, rank threshold, SVD, QR, training,
or fitted parameter is needed.

In particular A_j may have any rank, including zero, while a_j is arbitrary.
The selector W'_j has full row rank independently of A_j, and the center
does not have to belong to the image of P'^T. This is why an independent
constant output is possible even with a zero projection block.

For a centered target A_j(u-mu_j), choose a_j=-A_j mu_j. That product is a
separate target-generation operation. If it is rounded to F32, this compiler
implements the stored rounded bias, not the exact real product silently.

An earlier QR construction, A_stack^T=QR with an orthogonal completion and
P'=[Q,0], W'_stack=[R^T,0], also represents every centered target. In that
particular factorization an independently requested bias requires solving
W'_j c'_j=-a_j, so a rank-deficient W'_j can restrict its bias. That is a
restriction of the QR parameterization, not a restriction of the full
47552-word family. The selector construction removes that restriction.

## 3. Native word compiler and KEEP

The standalone Rust compiler takes only exact F32 bit patterns:
A in [3,16,692] row-major order and a in [3,16]. It rejects malformed lengths
and every NaN or infinity. It copies A words into P', writes exact positive
zero and one selectors, and flips the sign bit of each bias into c'.
No floating-point arithmetic occurs in this compilation.

This retains target coefficient words, subnormals, and signed zeros as
specified. All unused projection/head/center words are positive zero.
It is an algebraic compilation of stored finite coefficients, not a proof
that their evaluation is finite.

KEEP is a separate exact copy of the original P, W, and c words. It must
not compute A_original=W_original P_original^T and re-factorize them.
That would change floating operation order and generally change output
words even if the ideal real affine map were equal. A complete checkpoint
KEEP also requires the surrounding owner to copy all protected words and
metadata, not merely these three buffers.

The proposed binary interface uses fixed magic HSAC0001 followed by exactly
33264 little-endian u32 words. Output magic HSACOUT1 is followed by exactly
47552 words, ordered P, W, c. The input is 133064 bytes and output 190216
bytes. Extra, truncated, invalid-magic, and nonfinite inputs are rejected.
This is an isolated mathematical compiler, not a production deployment API.

## 4. Floating evaluation: what the theorem does and does not guarantee

For every input view, the unchanged model computes all 48 target projections
inside h, including the two blocks not selected by that view's W'_j.
Finite target coefficients alone do not ensure finite h.

A concrete counterexample is a huge but finite coefficient in an unselected
block and an input large enough to overflow that projection. Its infinity
then meets a zero selector coefficient; IEEE 0*Inf is NaN and can poison the
dense head reduction. The fact that the selected target is finite does not
prevent this. Qualification must check every computed projection lane and
every h-c_j lane, not only selected outputs.

Under finite RN-even gradual-underflow arithmetic with exact F32 operands,
ordinary multiply/add operations, and no lower-precision operand conversion,
a selector reduction contains one nonzero product and otherwise signed
zeros. It reproduces the selected finite numerical value. It does not
promise the same sign bit for an exact zero: adding positive zero can turn
negative zero into positive zero. Dense matrix kernels using reduced-precision
operands, FTZ, or different primitives require their own qualification.
A dtype label or a tested runtime version is not a formal library proof.

The 692-term projection and center subtraction still round. The compiler
eliminates numerical factorization error; it does not eliminate dot-product
or subtraction error. F32 bit preservation of the stored coefficients and
real affine equivalence are distinct from end-to-end bit identity.

Normalization N_epsilon(z)=z/max(||z||_2,epsilon) equals projection onto the
unit Euclidean ball after scaling z/epsilon. It is globally 1/epsilon
Lipschitz in exact real arithmetic. Thus small prelogit error can be strongly
amplified near zero. Away from the epsilon boundary, sharper bounds may
apply, but neither arbitrary positive rescaling nor an approximate common
orthogonal map gives unconditional F32 retrieval invariance.
A retrieval-order claim additionally needs observed similarity margins.

## 5. A conditional whole-input-domain finite bound

The source's full/noprice marks are RN(C*tanh(signal)), C=F32(.085).
Assume the primitive tanh result is finite with absolute value at most one,
the relevant multiplication and pooling operations obey RN-even gradual
F32 arithmetic, the boolean mask is correct, and there are at most eight
time steps. A last-mark coordinate then has magnitude at most C.

Let u32=2^-24 and eta=2^-149, using one full minimum subnormal as a
conservative absolute rounding allowance. For k positive mask entries,
1<=k<=8, a conservative sum bound is

    S_k <= (k*C + (k-1)*eta)/(1-(k-1)*u32).

The positive integer count is exact. Its division gives

    |mean| <= (S_k/k)*(1+u32)+eta.

The right-hand side is nondecreasing for k=1,...,8. Thus one may use

    M = ((C + 7*eta/8)/(1-7*u32))*(1+u32)+eta

for all 692 pooled coordinates. For an all-false mask the source clamps
count to one; the masked mean is zero and its selected first mark still
obeys the same bound. This bound addresses representation arithmetic only;
it does not prove all upstream recurrent physical computations remain finite.
The stated source/primitive assumptions cannot be omitted.

For a target row A, let T=M*sum_i |A_i|. Under a specified finite RN
multiply/add evaluation with at most N=2*692 rounding operations, the
usual conservative enclosure is

    |computed_projection| <= (T+N*eta)/(1-N*u32).

Adding the stored |bias| and a further RN subtraction allowance bounds the
centered lane. Applying the same enclosure to each A_k for each input view
guards the otherwise-unselected blocks as well.

A rigorous overflow-preclusion check must show the bound stays strictly
inside a safe finite rounding range for every intermediate operation. It
cannot first assume that operations are finite and then use the error theorem
as their sole proof. One sufficient approach checks the absolute-product and
partial-sum envelope inductively with an inward finite threshold. The global
bound is valid only for the stated primitive contract; actual Torch profile
binding alone does not establish that contract. Otherwise retain the simpler
empirical requirement: check all actual pooled rows, all 64 projected lanes,
all centered lanes, and all final outputs for finiteness, explicitly limited
to those observed arrays.

## 6. What representation defect this family can repair

With a fixed P, every head-only coefficient row belongs to the column span
of P; rank(P)<=64. If two different pooled vectors differ by an element of
ker(P^T), their old h values are identical and every old-projection head
and center maps them identically. A new projection can separate any distinct
pooled vectors using a suitable target affine row.

This establishes an available expressive repair, not an observed cause of
the actual model's errors. It also has a hard limit: if two histories already
produce the same complete pooled u, every member of this affine family still
maps them identically. Missing within-tick path information or a discarded
post-mark physical state cannot be recovered merely by compiling a readout.

The three outputs here are modality embeddings. A retrieval improvement
would not on its own prove a repaired probabilistic belief, continuation
value, NDU control, first-passage semantics, or financial return.

## 7. Required new data and fair comparisons

The existing 64-dimensional feature caches cannot reconstruct the 692-vector
without further information; P^T is not injective on R^692. No pseudo-inverse
may be presented as recovered exact pooled data.

One future original-trunk TRAIN capture would contain three views by 2048
rows by 692 F32 values: 17006592 bytes per parent. With chunk32 this costs
192 encoder calls and 6144 rows per parent, not zero inference. Capturing
TRAIN, DEV, and the existing held split gives 20144 rows and 55758592
pooled bytes per parent, excluding manifests/embeddings. Any future capture
must bind original full checkpoint, original indices, masks, preprocessing,
runtime, and complete protected-state before/after identities. The current
four-arm experiment is unchanged and provides no such full pooled cache.

A direct target derived by closed-form ridge regression optimizes its
specified quadratic surrogate, not the original normalized InfoNCE or
retrieval metric. The compiler itself chooses no target and optimizes no
quality objective. A target may improve TRAIN and fail DEV, as any other
predeclared candidate can; failed candidates must remain in the evidence.

The old full-gradient baseline kept the projection buffer fixed, so it is
not a comparison over this new editable family. Two honest later comparisons
are: (a) gradient updates to original P/W/c from their actual checkpoint words,
protecting all other state; or (b) direct and gradient solvers on the same
effective-A/bias target objective and the same explicitly new starting map.
For (b), compile-rounding may make step zero differ from original KEEP and
that difference must be measured. Parameterization, objective, data, steps,
selection, and full compute costs must be reported separately.

## 8. Minimal proposed manufactured qualification

No real model, sample, device dataset, or random entropy is required.

1. Native word placement and KEEP-copy controls at actual fixed dimensions,
   including rank-deficient/zero targets, nonzero constant bias, signed zero,
   subnormals, and input non-mutation.
2. An independent Fraction evaluator checks the desired affine map against
   the compiled P/W/c expression on deterministic manufactured vectors. It
   checks exact real arithmetic rather than repeating the compiler's loops
   as its only oracle.
3. Exact-length, magic, and nonfinite refusal cases cover the wire contract.
4. A cross-block overflow example and signed-zero example deliberately show
   why word compilation alone is insufficient for finite/bit-identical
   inference. They are limitations demonstrated by controls, not promises
   of a new runtime gate.
5. A later actual-library qualification must compare the source-bound
   692-dot, subtraction, selector head, normalization, and full state
   restoration. That separate future qualification has not occurred.

No claimed global optimum over weights, gradient replacement, unseen-world
benefit, or deployment follows from this compiler's algebraic correctness.
