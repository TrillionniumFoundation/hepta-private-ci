# Exact protection, serialization and finite correction

These are elementary linear-algebra and finite-search arguments supporting the R22 implementation. They do not establish nonlinear model quality or a global NDU optimum.

## 1. Protected interpolation has an explicit feasibility condition

Let `K_p` be a matrix whose rows are protected input vectors, `K_e` a matrix of edit input vectors, `R` the requested output changes, and `D` the weight increment. The requirements are

\[
K_p D^\top=0,\qquad K_eD^\top=R.
\]

Write `C=[K_p;K_e]` and `T=[0;R]`. A solution exists exactly when

\[
\operatorname{rank}(C)=\operatorname{rank}([C\ T]).
\]

When feasible, the unique minimum-Frobenius solution is `D=(C^†T)^T`. Any other solution adds a vector in the kernel of `C` to each output column. Those additions are orthogonal to the minimum-norm columns, so the squared norm increases by the squared norm of the addition. This proves minimality and uniqueness.

Equivalently, put `P=I-K_p^†K_p`. Protection forces `D=DP`; therefore it suffices to solve `K_e P D^T=R` inside the protected kernel. Choosing the eigenvectors of `K_p^T K_p` with *small* eigenvalues instead of zero eigenvalues produces an approximate protection method. If `K_p` has full column rank, exact protection forces `D=0`; a nonzero requested edit is then impossible. Low variance does not change that conclusion.

For a feasible problem, the minimum possible rank of `D` is `rank(T)`: `T=CD^T` gives the lower bound, and `D^T=C^†T` attains it. A declared rank cap can therefore introduce an obstruction even when all linear equalities by themselves are feasible. This concerns exact real rank. Numerical rank with a specified tolerance is another contract.

## 2. Stored F32 values define a different linear map

Every finite IEEE F32 value is an exact dyadic rational. Thus stored coefficients and dyadic input keys can be checked by integer/rational arithmetic. A floating-point solver's intermediate `D_64` and its returned `D_32=round32(D_64)` generally differ. Even if

\[
K_p D_{64}^\top=0,
\]

the stored residual equals `K_p(D_32-D_64)^T` and need not vanish.

In the non-axis-aligned example, the requirements on a row `(x,a,b)` are `x=1` and `x+2a+3b=0`. The unique real minimum is `(1,-2/13,-3/13)` with squared norm `14/13`. The upstream stored F32 vector has nonzero exact protected residual. Its pre-cast diagnostic reports zero. Both facts are compatible because they refer to different parameter values.

This distinction also applies to factored edits. In general,

\[
\operatorname{round}_{32}(uv^\top)
\ne
\operatorname{round}_{32}\!\left(
\operatorname{round}_{32}(u)
\operatorname{round}_{32}(v)^\top\right).
\]

Entrywise rounding of a real rank-one matrix need not preserve exact algebraic rank. A numerically rank-one matrix can have much higher exact dyadic rank while staying extremely close to rank one. A theorem about a rank-one real update cannot silently become a theorem about every stored dense F32 update or every factorized floating-point execution.

## 3. Small exact repairs reduce to a finite integer problem

Within a fixed F32 exponent bin, adjacent values differ by a dyadic spacing. If editable coordinates stay in their bins, write

\[
w=\widehat w+Uq,\qquad q\in\mathbb Z^m,
\]

where `U` contains the coordinate spacings and `q` is bounded. Linear constraints `Ew=t` become `EUq=t-E w_hat`. Multiplying by a common power-of-two denominator yields an exact integer system. A squared-norm constraint is an exact rational inequality. Crossing exponent-bin boundaries can be handled directly by enumerating actual `nextafter` values, as the implementation does.

For the declared finite neighborhood `N`, the algorithm enumerates every element, retains precisely those satisfying the exact equalities and budget, and chooses the minimum exact squared norm, breaking ties by distance from the initial vector and then stored words. Therefore:

* If it returns a candidate, that stored vector satisfies the declared real-linear equalities and budget exactly.
* If it reports `not_found_in_declared_neighborhood`, no element of `N` satisfies them. This alone says nothing about vectors outside `N`.
* If the independent rank test reports inconsistent real equalities, there is no real solution and hence no F32 solution.
* The chosen vector is optimal in `N` for the stated ordering. No global closest-lattice claim follows.

The rank test treats every coordinate as free; it is a necessary precheck for the
later masked search, not a proof that the fixed-coordinate problem is feasible.
The API interprets `rows` and `rhs` after conversion to F64 and checks those stored
values exactly. It does not preserve arbitrary input rational numbers through
that conversion.

For the three-coordinate example, the chosen row has squared norm

\[
\frac{1212507591984365}{1125899906842624}
=\frac{14}{13}+\frac{9}{14636698788954112}.
\]

The exact real minimum budget `14/13` permits only the unique real minimizer. Its `-2/13` and `-3/13` entries are not dyadic. Consequently no F32 vector can satisfy both equalities and that exact budget, even outside the enumerated neighborhood. This stronger conclusion uses uniqueness of the real minimizer; it is not inferred from a failed finite search.

## 4. Exact parameter identities still require a kernel contract

An exact real dot-product identity does not fix the sequence of rounded operations. Fused multiply-add, accumulation trees, reduced precision, nonlinear functions and factorization can change an execution result. Conversely, a nonzero exact real residual can round to zero in a particular kernel. The observed ordered three-coordinate F32 diagnostic does exactly that before repair.

For Hepta, a complete acceptance argument must specify the actual graph and arithmetic, including normalization, GELU, base-plus-LoRA ordering and any discontinuous decision or reset. Exact algebra can reduce the remaining work, but the final candidate must be tested or bounded under that graph. The R22 finite solver establishes a small serialized linear invariant; it does not replace this step.

## 5. Implication for the global objective

An analytic optimum and a converged gradient method solve the same fixed convex problem when their objectives and feasible sets are identical. Direct editing can save iterative optimization and express stronger structural priors; it cannot supply information absent from the inputs or enlarge a frozen feasible set by renaming the optimizer.

When a state representation maps two histories needing different actions to the same internal state, a deterministic downstream readout cannot distinguish them. If only a readout is editable, the remedy requires additional representation information or an admissible change in the upstream circuit. This obstruction is separate from finite-precision feasibility. Shared argmax outputs alone do not prove such a representation collision.

For a Hepta NDU controller, a useful edit therefore needs three separate statements: the representable circuit can express the desired behavior; its serialized parameters meet the declared constraints; and the resulting trajectory behavior improves the locked objective while meeting retention conditions. The present reproduction closes specific misunderstandings in the second statement and motivates an exact repair primitive. It supplies no new evidence for the third statement.
