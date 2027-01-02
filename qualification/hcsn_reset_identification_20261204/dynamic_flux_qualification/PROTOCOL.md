# Frozen dynamic recurrent-gradient qualification

This is a new deterministic qualification of the law in
`normalized_flux/DYNAMIC_NORMALIZED_FLUX.md`, not dataset training, a GPU
benchmark, or a replacement of stationary qualification. Freeze source and
protocol before executing scientific cases. Preserve failures and every
finite-difference step size.

## Fixed process and discretization

Use unchanged original price sources, `smooth_contract(.6, premium=.08)`,
H=x+.1*A+.6*L^2/(L^2+.03^2), D=.004, M=1.3, h=.05, reset
(.15,.4,.65) with probabilities (.25,.5,.25), and I=.48-(D/M)*u.
Active rewards are A/(1+A) and L^2/(L^2+.03^2); refractory rewards are zero.
Abort for raw equity below -1e-10; count any reward rounding clip. Do not
clip the force or state probabilities.

Use 104 active nodes x_j=j*M/104. Resets are exact grid points. The killed
row generator has rates up=D/dx^2*B(-Pe), down=D/dx^2*B(Pe),
Pe=(I-H)*dx/D, B(v)=v/expm1(v). Only the upper endpoint outgoing up rate is
set to zero; the first down rate is killing. Evaluate B and B' with their
common analytic Taylor series near zero. This is the previous bridge's
positive fitted-rate family with variable input.

Primary dt=.01, L=h/dt=5; freeze endpoint ordering:

    v=(Id-dt*Q(u)^T)^(-1)*p
    e=dt*down_0(u)*v_0
    p_next=v+reset*q_0
    q_next=(q_1,...,q_(L-1),e).

q_0 releases at the end of the current step. New absorbed mass waits L
subsequent steps and can fire again only in the following active step.
The discrete minimum event separation is (L+1)*dt, not exact continuous h.
All gradients refer to this precise discrete algorithm.

## Two-cell feedback, initialization and loss

Two cells have outputs Y_i=(sum(q_i),g_A^T*p_i,g_B^T*p_i), and

    u_i(n)=bias_i+amplitude_i*sin(2*pi*t_n/1.7)
           +step_i*1[n>=round(1.3/dt)]+sum_(j,c)W_(i,j,c)*Y_(j,c).

Fix step=(4,-3), horizon T=3.0. The 18 checked parameters are bias=(-1,1.5),
amplitude=(3,-2), row-major W with blocks [(12,-6,9),(15,3,-12)] and
[(-9,6,12),(6,-3,9)], and initial excitation u_initial=(-2,4).
There is no optimizer or update.

Each cell starts at the exact stationary state of this discrete algorithm
at its independent u_initial. Solve (-Q^T)*v=reset, tau=sum(v), and set
lambda=1/(tau+h+dt), p0=lambda*(v+dt*reset), q0=dt*lambda*ones(L).
The extra dt follows from the endpoint convention. Both initial states
depend on u_initial; their derivatives belong in the primary gradient.

Target(t)=[(.02,.23,.30),(.025,.20,.40)]
+sin(t)*[(.004,.01,-.02),(-.003,-.01,.015)]. Loss is
.5*dt*sum_{n=0}^{N-1}||Y_n-target(t_n)||_F^2
+.5*||Y_N-target(T)||_F^2. This synthetic smooth functional checks credit
assignment; it is not evidence of useful downstream supervision.

## Frozen checks

1. Save primary outputs, inputs, absorbed mass, final full states and initial
   derivatives. Per-cell mass error <=1e-10, minimum state >=-1e-12, finite
   outputs in [0,1] up to 1e-12, nonnegative off-diagonal rates. No state
   renormalization is allowed.
2. At constant u_initial, initialization remains fixed over 100 identical
   steps: maximum absolute error <=1e-11.
3. Rate derivatives at u=(-10,-2,0,4,10), central step 1e-5, have maximum
   absolute error <=1e-7.
4. Reverse mode uses transposed tridiagonal solves and includes killing-rate
   derivatives, recurrent W*dY, and initial-state dependence. Independently
   central-difference all 18 parameters with absolute steps 1e-3,1e-4,1e-5.
   Primary step is 1e-4. Every component must satisfy
   abs(adjoint-FD)<=1e-7+1e-4*abs(FD). Report every component and all steps;
   do not select the best step after seeing results.
5. Report two deliberately incomplete gradients: drop only W*dY feedback,
   or drop only initialization derivatives. Their errors against the same
   FD are diagnostics, without a selected minimum discrepancy gate.
6. Run the same 104-node system and parameters with dt=.005,.0025. Sample
   outputs at common .01 times and report all three pairwise output, count
   and objective differences. Each grid uses its own exact discrete initial
   state, including the O(dt) initialization change. These diagnostics are
   not continuum certificates or substitutes for failed primary gates.

Float64, CPU, one numerical thread, existing NumPy/SciPy, scientific process
budget 180 seconds. Preserve all source hashes, parameters, outputs,
warnings, versions and timing boundaries. Main timing starts after imports,
ends after array write/hash and before results JSON; it is not training time.

## Scope

This can check a fixed finite recurrence at declared inputs, not general
spatial/temporal convergence, moving-boundary derivatives, optimal weights,
finite-network correlations, Transformer/SNN superiority or replacement of
hidden-layer BP. The explicit adjoint is BP.
