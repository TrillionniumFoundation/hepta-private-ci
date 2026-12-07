# Narrow independent review: absorbing-state real-reference drive bound

Reviewed text: Git blob ea2cbacf0e1d7f0d38449452ae9f4b6f484b769a, section 3 and the section 2 definition of A. Independently fetched and read the frozen rate/step implementation at blob 46cf2c980f9017da7ea00bd606e6543fb7e4654f, path qualification/hcsn_continuation_20261205/dynamic_network/deployment_precision/backend.py, source reference 951e6f06b6b5a0595a3714df7767426f8e71c546.

Scope: a static algebra/source review. No model forward, LP, fit, episode, fresh evaluation, or numeric qualification was run. This does not validate FP32 differentiation or deployment invariants.

## Result

The bound TV(A'(u)s) <= h D/(dx V_top) * m_active(s) follows for the stated real-reference operator with D, dx, V_top positive, the frozen parameter bit values interpreted as exact reals, and the active generator's sole lost mass equal to the bottom escape.

The actual frozen source uses pe=(REFERENCE-D/top*u-force)*dx/D, scale=D/dx^2, up=scale*B(-pe), down=scale*B(pe), and fixes the top up rate to zero. Interpreting those expressions as the declared real reference, Pe'=-dx/top gives up'=kappa B'(-pe) and down'=-kappa B'(pe). This is not the derivative of the rounded FP32 execution.

For an internal column, let a=-up'>=0 and b=down'>=0. B'(z)+B'(-z)=-1 gives a+b=kappa. The derivative column norm is a+b+|a-b|=2 max(a,b)<=2 kappa. Closing an edge cannot increase this bound. The bottom derivative is included in the absorbing row, and is not added again outside the 27-dimensional norm.

The augmented generator has zero column sums and nonnegative off-diagonal entries. Thus K=(I-h Qbar)^-1 is nonnegative and column stochastic for h>0, with induced l1 norm one. K'=h K Qbar' K and 1^T Qbar'=0 imply that K'x has zero mass. Taking x=(s_active,0), ||x||1=m_active(s), gives 0.5||K'x||1<=h kappa m_active(s).

The relation 1^T Q=-down0 e0^T implies 1^T-1^T R=h down0 e0^T R. Hence the augmented absorbing component is exactly the escape contribution in the stated A. Its derivative embeds into age1, with a zero inserted at age0. This is an l1-isometric coordinate embedding. The reset and age-shift columns are independent of u and contribute no derivative. No further factor two is required.

## Limits

The conclusion uses a real conservative generator and simplex input. It does not prove the actual FP32 Thomas solver is conservative, nonnegative, differentiable, or within an error budget. It does not certify global contraction, dynamic routing, asynchronous or stale messages, arbitrary switching, usefulness, or adoption. The original M2/LP runs and their negative outcomes remain unchanged. This review is not a full review of every claim or execution count in the report.
