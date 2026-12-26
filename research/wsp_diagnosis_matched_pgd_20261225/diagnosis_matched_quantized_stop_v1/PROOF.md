# Projected residual and optimal F32 rounding cells

Use the existing fixed-feature ball problem, exact gradient g=DG-N and
frozen positive eta. Verify eta²||G||F²<=1 and ||N||F²>=4R²||G||F². The
previous contraction proof yields q<=2/(2+eta*gamma_lo)<1 for a rigorous
positive lower bound gamma_lo on ||G||F. For the ideal ball projection T,

\[
\|D-D_*\|_F\le\|D-T(D)\|_F/(1-q).
\]

This follows from triangle inequality and contraction; no direct answer or
optimal multiplier is used. The actual D is the saved feasible F64 state.
The ideal T is evaluated at that state, so the optimizer's inward guard does
not invalidate the bound.

For u=D-eta*g, s=||u||², c=<D,u>, the projection residual squared is eta²||g||²
inside the ball, and ||D||²+R²-2Rc/sqrt(s) outside. Integer square root gives
rational sqrt intervals at a fixed192 fractional bits. For c>=0 choose the
upper denominator, and for c<0 choose the lower, giving an upper residual
bound. All remaining operations are exact Fractions.

Reuse the sealed earlier scalar audit: <D,g>=B_lambda-lambda R²/2-g²/(2lambda).
Its g² and D² are exact, and the new audit binds its source/results hashes.
Original H/T rebuild G and N norms to check contraction assumptions. No new
gradient, optimizer or model call is required by the six scalar reuses.

For each coordinate S=W0+D, form exact F32 rounding-cell midpoint boundaries
of saved Q. Use strict cells, with one-sided strict signed-zero cells.
To cover RN64(D*) then RN64(W0+RN64(D*)), let

E1=2^-53 R+2^-1074,

E2=2^-53(|W0|+R+E1)+2^-1074.

Under IEEE round-to-nearest, these bound the two F64 roundings; all ranges
are checked to exclude overflow. If the smaller S-to-cell-edge distance,
minus E1+E2, is positive and its square exceeds the bound on ||D-D*||²,
both the ideal optimal head and this stated F64-round/add realization round
to Q in F32. Frobenius distance bounds each coordinate. Failure means the
proof is not established, not that the candidate is wrong.

This only audits the already saved six final states. Precision, margins,
radius, step and candidate remain fixed. There is no intermediate D in the
old scalar traces, so no earliest stop, saved iteration count or speedup can
be certified. Optimality in this convex head domain is distinct from actual
forward-kernel quality and never grants deployment authority.
