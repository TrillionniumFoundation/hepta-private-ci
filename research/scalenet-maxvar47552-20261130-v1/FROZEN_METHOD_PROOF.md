# Regularized MAXVAR in the existing 47,552-word ScaleNet readout

## Status and evidence boundary

This is a prospective method and implementation specification. No actual MAXVAR
fit, model edit, new encoder call, or quality evaluation has occurred under it.
The two original pooled TRAIN captures and the earlier affine-study controls
and negative results remain separate, completed evidence. Nothing here selects
a new hyperparameter from previously observed DEV or held scores.

The method is established GCCA, not a newly discovered weight-space algorithm.
Fu, Huang, Hong, Sidiropoulos and So derive the classic MAXVAR spectral
formulation in their ICASSP 2017 paper, equations (2)-(3), and discuss
regularized variants in equation (4):
https://www1.se.cuhk.edu.hk/~manchoso/papers/maxvar_cca-icassp17.pdf
The expanded primary article is arXiv:1605.09459v4 / IEEE TSP 2017:
https://arxiv.org/abs/1605.09459
Their general structured-regularizer algorithms have different convergence
claims. The global result below follows from direct elimination for this
specific positive isotropic squared-norm penalty. It is not a claim that all
regularized GCCA problems have a closed-form global solution.

## Data, coordinates, and frozen constants

For each of the two original parents separately, take the same 2,048 aligned
TRAIN entities and all three captured original pooled vectors U_j of width692.
No original E16 teacher enters the new generator. All views retain their exact
original TRAIN row identities. The outer owner must bind source, parent,
complete cache receipts, indices and array hashes; a caller-created association
dictionary alone is insufficient.

In real arithmetic define mean mu_j and X_j=U_j-1 mu_j. Set n=2048, d=692,
k=16, C_j=X_j^T X_j, alpha_j=tr(C_j)/(n d), and eta_j=n alpha_j.
Require tr(C_j)>0 for all three views. A constant view causes an explicit
failed generation, not an epsilon replacement or a regularization scan.

The actual kernel centers F32 input words in F64, forms and symmetrizes a
rounded Gram matrix, computes the fixed F64 alpha and eta in that declared
order, and retains their exact words. The following exact-real identities are
not claims that these rounded arrays satisfy exact Gram or centering identities.

## Elimination and the precise global theorem

The objective is

    J(G,{A_j}) = sum_j [ ||G-X_j A_j||_F^2 + eta_j ||A_j||_F^2 ],
    G^T G = I_k.

Every H_j=C_j+eta_j I is positive definite. At any fixed G, completing the
square gives the unique optimum

    A_j(G)=H_j^(-1) X_j^T G,
    P_j=X_j H_j^(-1) X_j^T,

and the attained term is tr(G^T(I-P_j)G). Consequently

    min_A J(G,A) = 3k - tr(G^T M G),  M=sum_j P_j.

For descending eigenvalues lambda_1 >= ... >= lambda_n of M, the Rayleigh
trace theorem gives the global minimum

    J_star = 3k - sum_{r=1}^k lambda_r.

Any orthonormal basis of a maximizing k-dimensional eigenspace, followed by the
three ridge solutions, is a global minimizer of this exact-real surrogate.
No part of this theorem says that the returned F64 eigenpairs have an exact
optimality certificate, that the quantized F32 program is globally optimal,
that InfoNCE is minimized, or that DEV, held, NDU, or market returns improve.

Each P_j is a soft projection, not generally idempotent. For singular values
s_r of X_j its nonzero eigenvalues are s_r^2/(s_r^2+eta_j). They lie in [0,1).
Because eta_j=tr(C_j)/d, more specifically P_j <= d/(d+1) I, so

    0 <= M <= 3d/(d+1) I < 3I.

The real normal-system condition number satisfies

    condition_2(H_j)
       <= (tr(C_j)+eta_j)/eta_j = d+1 = 693.

This does not certify a particular LAPACK binary or its floating-point
residual. It explains why no rank threshold or adaptive ridge floor is needed
for the declared positive-trace mathematical domain.

Independent positive rescaling X_j -> c_j X_j gives
C_j -> c_j^2 C_j, eta_j -> c_j^2 eta_j, A_j -> A_j/c_j and unchanged P_j,
M, and predicted X_j A_j. This is a real-arithmetic whole-view scale
invariance. Arbitrary F32 rescaling/centering need not be word-invariant.
A per-coordinate rescaling is not covered.

## Centering, rank, and collapse boundaries

Exact centering gives X_j^T 1=0 and M1=0. Thus every positive-eigenvalue column
of G is orthogonal to the constant vector. The code records its actual mean
and centering residual rather than silently forcing a new centering rule.

G^T G=I rules out the all-zero G matrix. It does not ensure that each row of G
is nonzero or that each view predicts a nonzero row. A view orthogonal to a
selected common eigendirection can have A_j=0. A row that is zero in every
centered view has zero predicted coordinates in every positive eigendirection.
The manufactured controls include a nonconstant but uninformative third view
to expose this limitation. No zero-row rescue or additional scale is fitted.

Positive eta removes inverse singularity even when X_j is rank deficient.
If M has rank less than16, some chosen columns belong to its nullspace and
cannot be reconstructed by any view. This is reported, not hidden by changing
rank. A fixed16-dimensional program may consequently be poor.

Internal repeated eigenvalues within the selected subspace leave a common
orthogonal gauge freedom. A tie across eigenvalues16 and17 can instead make
the selected subspace nonunique. We retain the original ascending eigh order
for its last16 columns and make each column's first maximum-absolute entry
positive. No DEV or held score chooses a basis. The boundary eigengap and
eigenpair residuals are saved. A near-machine-scale gap is a descriptive flag,
not a new acceptance threshold, proof of exact degeneracy, or permission to
repeat with another eigensolver.

For any exact orthogonal common rotation R and epsilon>0,

    N_epsilon(z R)=N_epsilon(z) R,
    N_epsilon(z)=z/max(||z||,epsilon).

Hence ideal cross-view dot products are unchanged, including zero and
sub-epsilon rows. Independent positive output scaling is different: the
epsilon clamp can break its invariance. Neither statement gives F32 word
identity after different matrix factorizations or summation orders.

## Exact physical representation and actual numerical checks

Use the existing compiler for the same P692x64, three W16x64 and center3x64.
The desired row-vector output is (u-mu_j) A_j, with bias a_j=-mu_j A_j.
The compiler places A_j into the j-th16-column block of P', sets W'_j to
select that block, and places -a_j in the corresponding center block.
It expresses arbitrary three affine16-output maps within47,552 physical words.
The effective coefficient arrays have33,264 words, including biases.

All other1,000,060 words of the original complete30-tensor state remain
protected. All64 projection lanes must be finite for every actual evaluation
input; unused blocks cannot be ignored because zero times infinity can
contaminate a later head. Original F.normalize epsilon1e-7 remains unchanged.
A separate source-bound raw replay calls the same original head and original
normalizer on the same saved chunk32 H. It records actual F32 prelogits, an
independent same-primitive F32 norm and division, and requires both normalized
outputs to match the just-observed original embeddings word for word. Its
3,804 extra head calls and120,864 rows, normalizations, norm reductions and
divisions are separately charged. The cached evaluator's no-hook admission
remains unchanged. Actual row norms and threshold counts are reported with
the complete saved outputs. The kernel's F64 predicted
row norms are merely diagnostics and cannot replace that actual F32 check.

KEEP is the complete original word-copy model. The already completed
COMPILED_ORIGINAL is a separate numerical factorization control. Neither is
silently reconstructed or renamed as MAXVAR. No new normalization gain,
orthogonal alignment to old embeddings, per-view scale matching, spectral
cutoff, rank change, or post-quantization repair is allowed in this protocol.

## Same-target solver control and the different InfoNCE baseline

The same computed G, X_j, C_j, eta_j and right-hand side X_j^T G are granted
to the direct solve and fixed-G GD. Start GD from A_j=0. For128 updates use

    A_next = A - [H_j A-X_j^T G]/[tr(C_j)+eta_j].

This is the real gradient step1/[2(tr(C_j)+eta_j)] for the written loss.
Since lambda_max(H_j) <= tr(C_j)+eta_j, it is a valid conservative real
smoothness step. Its ideal error contraction is at most d/(d+1) per update.
At d692,128 updates need not converge closely to the optimum. We report this
fixed trace-step control, not an optimally tuned or universally fastest
gradient algorithm. No floating outward-step certificate or monotonic machine
loss is assumed. Every129-point loss curve and steps0/32/128 are retained.
Step0 is a saved degenerate zero readout, not an extra quality trial.

The direct-versus-GD comparison isolates only the fixed-G ridge backsolve.
Both receive and must be charged the shared spectral computation. It does not
compare the complete MAXVAR pipeline with a fully gradient-based GCCA solver.

The previously completed physical-coordinate InfoNCE32/128 endpoints use the
same original parents, TRAIN identities, fixed original U, and all47,552
editable words. Their seed0, AdamW recipe, targets and complete costs were
already frozen. Reuse their complete results and exact model/source/input
pins. Do not train them again or call their different objective an identical
surrogate comparison. Those endpoints are not independent replications.

## Numeric execution, preservation, and cost contract

The pure NumPy kernel uses one thread, F64 arithmetic and one deterministic
dense eigh per parent. Each parent has three692x2048 soft-projection solves,
three692x16 direct readout solves,384 fixed GD updates, and three final
coefficient programs. The actual owner records every matrix product,
diagnostic residual, emitted target, failed attempt and full CPU/wall cost.

The source retains complete C/H/F systems, the aggregate M, eigenvalues, G,
selected sign convention, ridge outputs, each loss curve and complete32/128
coefficients through a trusted source-bound append/emit interface. A
synchronous filesystem sink is required for the real run. A failed callback
or kill guarantees only the previously sealed prefix; an in-memory callback
alone is not durable evidence. A partial family is not a completed study.

Current deployed HeptaRuntime source-only cloud inputs are capped at2MiB and
the audited adoption route disallows dataset/model/kernel source attachments.
The actual three TRAIN U arrays are17,006,592 raw bytes per parent, so this
route cannot carry them. There is no upload/publication workaround in this
protocol. A bounded one-thread CPU fallback at the existing data location is
proposed; it must have a separate frozen owner before fitting.

Prospective generation limits are300CPU seconds/360wall per parent and
600CPU seconds/720wall total, with a1GiB estimated generation RSS, explicitly not an admission/result gate,
and2GiB disk reserve. Actual self peak RSS and the operating system's maximum
reaped-child peak RSS are recorded separately. They are not a measurement of
simultaneously summed process-tree RSS.
These are caps, not measured performance. A full dense2048-square F64 matrix
is32MiB; retaining complete systems and evidence costs more than that matrix.
A hard outer limit must bound single LAPACK calls as well as Python loops.
Actual original readout evaluation is separately capped and counted; no
original encoder rerun is authorized.

The comparison is reused-TRAIN/DEV/held development evidence. All three new
programs per parent are built before that parent's new DEV/held evaluation.
All method/source choices for both parents precede either fit. All endpoints
are retained without score-dependent hyperparameter, basis, or endpoint
selection. The established DEV strict-R10/nondecreasing-MRR gate can record
candidate acceptance, but no new independent-confirmation claim follows.

## Minimal manufactured qualification

Use only small synthetic F32 arrays. The tests cover (1) an exactly soluble
centered orthogonal system and its full spectral optimum, including a boundary
eigenvalue tie, (2) a nonconstant third view with zero prediction in the chosen
subspace and positive whole-view rescaling, (3) independent rational
fixed-G ridge/GD contraction with exactly128 steps and zero initialization,
and (4) invalid-input refusal and a deliberately interrupted target sink with
a retained successful prefix. No actual private input is read by these tests.

An independent Fraction checker and known spectral constructions supply
reference conclusions; the kernel is not tested only against a rewritten copy
of itself. Manufacturing is a mechanics qualification, not an actual-model
quality result or a formal certification of a numerical library.
