# Implicit dual-value control qualification

This protocol was written before executing `qualify.py`. The old value solver
is an upstream dependency, not a new result. The new objects are the implicit
local controller, its global gain domain, its state/control/gain Jacobian, and
the independent dense closed-loop validation.

The case matrix is 3 discounts (`.1,.3,1`) x 3 admitted step sizes
(`.025,.0125,.00625`) x 3 external drives (`-20,0,20`) x 2 complete population
laws. It gives 54 contracts. Each uses both active and age states. Six tangent
directions, three finite-difference steps, and three outputs per contract give
972 direction/step checks and 2,916 scalar derivative comparisons.

The dense oracle independently builds Bernoulli rates, the killed transition,
the refractory queue, and the two discounted Bellman equations. Finite
differences operate on its own root solutions and primal fields. The oracle
does not import the upstream local pricing routine or its derivatives.

Absolute tolerances fixed here are `3e-10` for primal values, `2e-7` for
derivatives, and `2e-12` for transition row mass. There are additional pure
active/age initial states, fixed-point convergence from both domain endpoints,
and seven domain rejection cases. Omitting the implicit denominator is kept
as a negative derivative control. The result records all cases; it refuses to
overwrite a prior record.

This is a finite mathematical qualification with no learned task, raw encoder,
held-out predictive comparison, GPU result, or end-to-end training speed claim.
