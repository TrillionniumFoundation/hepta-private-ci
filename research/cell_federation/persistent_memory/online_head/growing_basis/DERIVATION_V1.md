# A constructive BP-free growing-representation consistency theorem — V1

## Status and purpose

This is a mathematical construction and an implementation-gap analysis, not an experiment or a claim that Hepta already realizes its assumptions. No model, numerical control, training run or new toy simulation is executed. The estimator uses empirical coefficient averages in a fixed complete basis; it does not differentiate a network or backpropagate a loss.

The construction proves that absence of BP does not logically prevent statistical consistency with a growing representation. It does not prove that arbitrary Cells supply a complete basis, that useful teacher outcomes are available, that current HMCELL3 quantization meets the precision schedule, or that this estimator outperforms another complete training pipeline.

## 1. Fixed population and precise assumptions

Let (X_i,Y_i), i>=1, be i.i.d. from one fixed joint law. X has probability law mu on a measurable space admitting the conditional expectations below. Y is a real K-dimensional vector, K fixed and finite, and ||Y||_2<=M almost surely for known finite M. The case M=0 is trivial; fixed-grid counterexamples use M>0.

Let f(x)=E[Y|X=x]. Conditional Jensen gives ||f(x)||_2<=M almost everywhere, so f belongs to L2(mu;R^K). Define ||g||_mu²=integral ||g(x)||_2² dmu(x).

Assume a fixed, specified real countable complete orthonormal basis (phi_j) of L2(mu), with integral phi_j phi_l dmu equal to the Kronecker delta. Completeness means the closed span equals L2(mu), not that finitely many features are linearly independent. Use finite-valued measurable representatives off null sets. Uniform pointwise boundedness of all phi_j is not required by this statistical proof.

The learner is given the common basis ordering, normalization and evaluable semantics. Knowing mu alone does not supply an efficient or computable complete basis on every abstract space. Basis availability and evaluation cost are separate assumptions.

The finite truncation m=m_n is deterministic throughout the main theorem. The proof does not permit selecting m or the basis after inspecting the same fitting errors without further analysis. Risk integrates over the training sample and a fresh independent X'~mu. It is not fitting-row loss.

## 2. Coefficients and estimator

Define theta_j=integral f phi_j dmu=E[Y phi_j(X)] in R^K,
hat theta_(j,n)=(1/n) sum_(i=1)^n Y_i phi_j(X_i),
f_m=sum_(j<=m) theta_j phi_j, and
hat f_(m,n)=sum_(j<=m) hat theta_(j,n) phi_j.

The coefficient equality follows by conditioning on X. E||Y phi_j(X)||_2²<=M², so all needed moments exist. Cauchy–Schwarz gives ||theta_j||_2<=M.

For each observation the algorithm evaluates prescribed basis functions, multiplies by the target vector, accumulates sums and divides by n. Increasing m grows the representation. This procedure has no gradient or backward pass.

This is an orthogonal-series moment estimator, not generally the empirical least-squares minimizer: the empirical Gram matrix need not equal the population identity. It is not automatically the same estimator as current anchored finite-sample ridge.

## 3. Exact multi-output risk identity

Put Z_j=Y phi_j(X) and
v_j=tr Cov(Z_j)=E||Z_j-theta_j||_2²
   =E[||Y||_2² phi_j(X)²]-||theta_j||_2².

I.i.d. sampling implies E[hat theta_(j,n)]=theta_j and
E||hat theta_(j,n)-theta_j||_2²=v_j/n.

For each realized sample, function-space orthogonality gives

||hat f_(m,n)-f||_mu²
 = ||f-f_m||_mu² + sum_(j<=m)||hat theta_(j,n)-theta_j||_2².

The tail is orthogonal to all retained basis functions in every output coordinate. Coefficient errors at different j may be statistically dependent because they share observations; their integrated cross terms vanish by orthogonality, not independence.

Taking expectation and applying Parseval to each output yields exactly

E||hat f_(m,n)-f||_mu²
 = sum_(j>m)||theta_j||_2² + (1/n) sum_(j<=m)tr Cov(Y phi_j(X))
 <= tail_m + M² m/n.

There is no extra K in this variance bound because the premise bounded the Euclidean norm of the whole target vector. If instead only |Y_k|<=M for each coordinate, replace M² by KM².

For a fresh labeled pair independent of fitting data,

E||hat f_(m,n)(X')-Y'||_2²
 = E||Y-f(X)||_2² + E||hat f_(m,n)-f||_mu².

Consistency concerns excess squared prediction risk; it does not remove irreducible conditional noise.

## 4. Consistency with a growing basis

If m_n->infinity and m_n/n->0, completeness gives tail_(m_n)->0, while M²m_n/n->0. Thus E||hat f_(m_n,n)-f||_mu²->0. Markov's inequality also gives convergence in probability of the integrated squared error. This proof alone does not assert almost-sure convergence.

Any deterministic m_n=floor(n^alpha), 0<alpha<1, satisfies these conditions. No smoothness assumption on f is needed for this distribution-wise consistency, but without a tail-decay assumption it gives no uniform rate over all bounded regression problems.

For each finite sample the representation is finite; the sequence of dimensions grows. No BP is used. The result is conditional on a complete population-compatible basis and valid sampling assumptions, not evidence that representation completeness emerges from user count or cell replication.

An independent random truncation needs a separately averaged bound, including E[m_n/n]->0 and E[tail_(m_n)]->0. Almost-sure m_n/n->0 alone does not suffice for expected risk. For example, let Y be an independent mean-zero sign times M, so every v_j=M². Independently choose m_n=n³ with probability 1/n² and floor(sqrt(n)) otherwise. The exceptional events occur only finitely often almost surely, so m_n->infinity and m_n/n->0 almost surely, yet E[m_n/n]->1 and expected estimation risk tends to M². The main deterministic schedule avoids this gap. This is a symbolic boundary argument, not an executed random control.

## 5. Deterministic coefficient quantization

Let tilde theta_(j,n) quantize hat theta_(j,n), with each *scalar output coordinate* satisfying |tilde theta_(j,n,k)-hat theta_(j,n,k)|<=q_n/2. Let tilde f=sum_(j<=m)tilde theta_j phi_j and V_m=sum_(j<=m)v_j. Quantization may depend on the fitting sample; it need not be unbiased or independent of estimation error.

The omitted tail remains orthogonal. Stack retained estimation errors as E and quantization errors as Delta in R^(Km). Then

E||tilde f-f||_mu²
 = tail_m+E||E+Delta||_2²
 <= tail_m+(sqrt(V_m/n)+q_n sqrt(Km)/2)²
 <= tail_m+m(M/sqrt(n)+sqrt(K)q_n/2)².

This uses Cauchy–Schwarz/Minkowski over sample and coefficient space, with E||E||²=V_m/n and ||Delta||²<=Km q_n²/4. It includes the possible cross term q_n sqrt(Km V_m/n). For an arbitrary deterministic quantizer, simply adding variance and squared quantization error without that term is unjustified.

For any epsilon>0, another valid bound is
tail_m+(1+epsilon)V_m/n+(1+1/epsilon)Km q_n²/4.

If q_n/2 instead bounds the Euclidean error of each whole K-vector, replace Km q_n²/4 by m q_n²/4. Scalar-coordinate and vector-norm error premises are different.

For fixed K, sufficient consistency conditions are

m_n->infinity, m_n/n->0, and K m_n q_n²->0.

Equivalently q_n sqrt(Km_n)->0. For m_n=floor(n^alpha), 0<alpha<1, q_n=n^(-beta) with beta>alpha/2 suffices. These conditions are sufficient, not necessary for every particular target.

A separately specified conditionally unbiased randomized quantizer removes the expected cross term. Adjacent-grid stochastic rounding has conditional coordinate variance at most q_n²/4, but pointwise error can approach q_n rather than q_n/2. Those different hypotheses cannot be substituted silently into the deterministic bound.

### Finite range and intermediate arithmetic

An unbounded phi_j can make an empirical coefficient arbitrarily large even with ||Y||<=M. The q_n/2 premise needs an unbounded grid or an explicit range design; saturation cannot be ignored.

Since ||theta_j||_2<=M, project each empirical vector onto the closed Euclidean ball of radius M before quantization. Projection cannot increase its distance from theta_j. The same upper risk bound remains valid, although the original exact unbiased identity no longer describes the projected estimator. A finite coordinate grid covering [-M,M], with endpoint indices at least ceil(M/q_n), supports nearest rounding with error at most q_n/2. Coefficient storage requires order log(1+M/q_n) bits per scalar; this is not a bound on all intermediate arithmetic.

The theorem averages original contributions and quantizes serving coefficients. It does not recursively replace authoritative running sums by the rounded head. Repeatedly rounding the sums can produce a different accumulated error.

If an implementation first produces bar theta with eta_(m,n)²=E sum_(j<=m)||bar theta_j-hat theta_j||_2², then quantizes bar theta with the same scalar-coordinate q_n/2 bound, a valid bound is

tail_m+(sqrt(V_m/n)+eta_(m,n)+q_n sqrt(Km)/2)².

Thus eta_(m_n,n)->0 is an additional sufficient condition. Exact-real algebra does not certify float64 summation, finite i128 capacity, basis-evaluation error, overflow, clipping or unknown-prefix failures.

## 6. Fixed-grid obstruction

Let mu be uniform on [0,1) with a complete orthonormal basis whose first function is 1; the Haar construction below supplies an example. Fix q>0, M>0 and c=min(M/2,q/4)>0. Take K=1 and Y=c deterministically. Then f=c, theta_1=c, every later true coefficient is zero, and hat theta_(1,n)=c for every n.

Nearest rounding to q Z returns zero for this first coefficient because 0<c<q/2. Therefore for every n and m>=1,

E||tilde f_(m,n)-f||_mu² >= c² > 0.

Extra orthogonal coordinates cannot cancel the phi_1 error. Any returned first coefficient constrained to q Z has squared distance at least dist(c,q Z)² from c. Randomizing it does not remove that per-realization distance; averaging several returned models into a finer effective grid changes the representation constraint.

This is an obstruction for the fixed orthonormal-coordinate lattice. It does not prove that every finite-word neural architecture fails: altered feature scales, extra units or a different representation can refine the effective function grid and need a separate analysis.

## 7. Shard additivity and its exact scope

For pairwise disjoint observation-identity sets D_r, each worker retains n_r=|D_r| and T_(r,j)=sum_(i in D_r)Y_i phi_j(X_i). Then

n=sum_r n_r, T_j=sum_r T_(r,j), hat theta_(j,n)=T_j/n.

Local means must be weighted by n_r/n. Averaging unequal-size worker means uniformly is a different estimator. Empty shards contribute zero count and sums, never a division by zero.

The equalities require the same basis values/order/normalization, target encoding, feature/measure version and included observation set. They are algebraic for any disjoint partition of a fixed cohort; the statistical theorem additionally requires that the resulting cohort has the assumed i.i.d. law. A federated population with differing sampling laws, adaptive task selection or correlated repeats does not acquire that law merely by adding statistics.

Counts and sums alone cannot enforce global deduplication, source authorization, revocation or authentic task occurrence. These need the existing source/owner identity and lifecycle mechanisms. A repeated observation must not acquire a second weight through another shard. Combining sums also does not reconstruct chronological pre-label predictions or prove utility.

These formulas use unweighted observations. Substituting arbitrary importance weights, loss weights or shard-specific normalizations changes the estimator and requires a separate theorem. Finite arithmetic must retain an explicit accumulation error budget: real-number additivity does not assert bitwise equality under arbitrary floating reduction order.

## 8. Growth cannot recover unseen old coordinates for free

At sample count n the specified estimator for a new phi_j requires contributions from every included old row. Old prefix statistics generally do not determine them.

For a finite identifiability example, take X uniform on {-1,+1}, phi_1=1, phi_2=X and Y=1. A one-row cohort at X=+1 and another at X=-1 have the same n and old phi_1 sum; even the old one-dimensional Gram and target-square sum coincide. Their phi_2 sums are +1 and -1. Thus the old numerical prefix statistics do not determine the new coefficient. This symbolic example is not a control execution.

Two valid implementation choices are:

- Retain authorized original observations and evaluate the new basis functions on all old rows. Adding b coordinates costs n new b-coordinate evaluations and corresponding K-vector accumulation.
- For a predeclared finite ceiling L, accumulate all L coordinates from the first row and expose only prefixes m<=L. Storage and per-row work pay for that ceiling, including currently unserved coordinates.

A fixed finite ceiling does not by itself support m_n->infinity indefinitely. Raising the ceiling later needs the missing historical contributions, a fresh cohort with a different denominator, or a separately analyzed estimator. Discarding earlier rows and dividing by the old n would not implement the displayed coefficient average.

The theorem does not relax source retention/reuse rules. Removing a row's numeric contribution is not a general unlearning guarantee when the basis, population estimate, encoder or other state depended on it. A data-dependent removal rule can also change the remaining cohort's sampling law.

## 9. An explicit basis construction with no learned encoder

For mu equal to Lebesgue probability measure on [0,1), take phi_1=1 and Haar functions

psi_(l,k)(x)=2^(l/2) times
 [1 on the left half of I_(l,k), -1 on its right half, 0 outside],
I_(l,k)=[k/2^l,(k+1)/2^l),
l>=0, 0<=k<2^l.

Each wavelet has integral zero and squared norm one. Same-level supports are disjoint. For different levels, the coarser wavelet is constant on a finer wavelet's support, apart from null endpoints, so their inner product is zero. The constant is orthogonal to every wavelet.

The constant and levels 0 through L-1 span precisely the functions constant on the 2^L dyadic intervals: each level adds the independent differences between the two halves of the previous cells. Their total dimension is 1+sum_(l=0)^(L-1)2^l=2^L. Dyadic step functions approximate continuous functions uniformly by uniform continuity, and continuous functions are dense in L2([0,1)). Hence this is a complete orthonormal basis.

This supplies a concrete known-input-law construction, rather than relying on unspecified neural features. Basis values require interval tests and scale factors, with no learned encoder or BP. Selecting m_n=2^floor(alpha log2 n), 0<alpha<1, gives a complete-level sequence satisfying the consistency conditions.

At a fixed complete level cutoff L, only the constant and one wavelet per level are nonzero at each input. A specialized implementation can exploit this sparsity. This is an algebraic operation-count observation, not a measured speed comparison or a claim that current Hepta uses Haar features.

The assumption of a known uniform input law is substantive. Arbitrary user contexts, language prefixes, tool traces and changing task mixtures do not become uniformly distributed inputs by declaration. A learned or estimated transformation to a reference law adds its own approximation, statistical and computation obligations.

## 10. Cost and precision accounting

For a fixed m-coordinate cohort of n observations, a generic implementation evaluates n times m basis values and performs order nmK multiply/add operations, plus order mK divisions at publication. If basis j costs c_j per input, account separately for n sum_(j<=m)c_j. Prediction costs the chosen basis evaluations plus order mK readout operations. Dense coefficient statistics require order mK storage plus the count.

Sending one full coefficient-sum message per worker costs order mK numeric payloads per shard, plus count, identifiers, source/feature profiles, validation and protocol overhead. Hierarchical reduction does not eliminate the total data, precision or authority checks. Global deduplication/retained rows can require storage beyond the coefficient array.

For Haar at fixed m=2^L, sparse accumulation can use order nK(L+1) nonzero coefficient updates after locating the dyadic intervals, with order mK stored coordinates and final normalization. This does not remove the historical re-evaluation cost when the level ceiling grows, nor the precision cost of scales and sums.

These are mathematical operation/storage counts, not seconds, energy or a full distributed lifecycle benchmark. No comparison with BP is proved from them. Feature computation, serialization, communication, source-use checks, independent outcomes, candidate validation, version adoption, original logging, refusal and recovery all remain real costs.

If q_n decreases polynomially, the stored coefficient bit width grows logarithmically under the finite-range construction. Intermediate feature evaluation and running sums require their own range/precision analysis. A fixed word size or a finite sample-capacity state cannot be assumed to satisfy an infinite-n consistency limit.

## 11. The limited prequential consequence and deployment gap

Under the same i.i.d. law, fit only observations 1 through n, then predict X_(n+1) before receiving Y_(n+1). Independence makes its expected excess squared loss exactly the integrated estimation risk above. As that risk tends to zero, the average expected excess loss over these chronological predictions also tends to zero by Cesaro averaging.

This is not a pathwise or adversarial regret theorem. It requires the stated chronology, sampling law and estimator. Fitting after seeing the next label, evaluating only already seen rows, or logging a new head without using it at prediction time does not establish it.

If the actual deployed predictor is g_n rather than the mathematical quantized tilde f_n, put zeta_n²=E||g_n-tilde f_n||_mu². Minkowski gives

E||g_n-f||_mu² <= (sqrt(E||tilde f_n-f||_mu²)+zeta_n)².

Thus zeta_n->0 is a separate sufficient deployment condition. Refused updates, stale versions, changed encoder/basis, serving caches or failed recovery do not acquire this condition from the coefficient theorem. Actual owner admission and pre-label consumption must still be recorded.

## 12. Why this is not yet a Hepta foundation-model proof

The existing numerical Memory implementation is a different, bounded API. MemoryCellRidgeEpochV1 binds a scalar lambda_raw, original encoder/preprocessor/target/source profiles and finite identity capacity. MEMORY_CELL_RIDGE_PROFILE_V1 identifies actual Q12 hidden features with bias 4096, at most 256 hidden coordinates, 16 output bits and 4096 lifetime identities. MemoryCellRidgeStateV1 validates that finite configuration and delegates Replay authority, global identity, revocation and adoption to its caller.

None of these declarations proves orthogonality or completeness under the distribution of future user contexts. Finite real HMCELL3 unit expansion can correctly reconstruct its finite statistics without supplying an infinite complete population basis. Likewise a fixed Q12 word format does not implement the shrinking effective coefficient grid assumed above. A cap or refusal remains a real limit, not an implicit successful extra observation.

A data-trained or data-selected basis requires new statistical control. For example, even a complete span with the wrong normalization invalidates the coefficient formula: in a one-dimensional constant subspace, using phi=2 and target 1 gives E[Y phi]=2 and reconstructed value 4. The orthonormality premise is essential, not a label to attach to arbitrary operators.

Known mu is also substantive. Adaptive tool policies, correlated conversations, teacher mixtures, repeated user requests, revoked samples and changing cohorts do not automatically form the fixed i.i.d. sample assumed here. The target is the conditional mean of the supplied Y, not necessarily a correct answer, the best teacher, a useful action or an independently measured reward. L2 consistency also does not imply logarithmic-loss consistency without additional probability-support control. Observable teacher text does not itself become a verified learning source or an outcome label.

Statistical L2 convergence is different from the uniform gains and edit-drift bounds used by the fast circuit. For example, M times the indicator of [0,1/n] has squared L2 norm M²/n under uniform mu but supremum norm M for every n. Haar functions are discontinuous and their amplitudes grow with level. Injecting such a construction into state feedback does not inherit an existing uniform infinity-norm contraction or head-edit certificate. Any bridge must separately establish its actual bounded operator, numerical error, source and lifecycle conditions.

The theorem proves a constructive existence result: increasing representational capacity plus a valid moment estimator can achieve population L2 consistency without BP. Engineering realization still needs an appropriate basis/measure, usable outcome definition, authorized data, finite arithmetic, exact identity/cohort semantics, communication, stable circuit composition, owner adoption and complete costs. It supplies no claim that all large-model strengths have already been combined.

## 13. Frozen scope

This V1 is a derivation with symbolic counterexamples and an explicit mathematical basis, not a numerical qualification protocol. No new model, solver, Fraction runner, benchmark, paid API or live-user-data experiment is authorized or performed by writing it. BINDING.json identifies its exact bytes and the actual source excerpts used only for implementation boundaries. Existing P01, FTRL, ridge and circuit experiments remain unchanged and are not replayed.
