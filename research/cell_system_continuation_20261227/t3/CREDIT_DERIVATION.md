# Finite-horizon credit identity and broadcast counterexample

For differentiable x[t+1]=f(x[t],theta,u[t]), set A[t]=partial f/partial x and B[t]=partial f/partial theta along the actual trajectory. If initial state is independent of theta, forward sensitivity obeys E[0]=0 and E[t+1]=A[t]E[t]+B[t]. The terminal gradient is E[T]^T grad L.

Define lambda[T]=grad L and lambda[t]=A[t]^T lambda[t+1]. Then

    lambda[t+1]^T E[t+1] - lambda[t]^T E[t]
      = lambda[t+1]^T B[t].

Summation gives grad_theta L=sum_t B[t]^T lambda[t+1]. Complete Jacobians and a consistent trajectory are required. In the two-state model theta controls the diagonal, giving component j=sum_t x[j,t]*lambda[j,t+1]. Negative loss is a terminal-utility special case, not a derivation of general nonlinear NDU or partially observed credit.

Adjoint signals use the terminal outcome and are not assumed available online. Full forward sensitivity is the independent reference. A diagonal trace omits cross-cell propagation. Averaging adjoint coordinates is a different approximation.

## Shared-broadcast ascent

Take one step, x=(1,2), zero inputs/cross-coupling, theta=(0,0), target y=(-2,1), and loss=||x_next-y||^2/2. The true gradient is (2,-2). Averaging terminal errors (2,-1) gives shared signal 1/2 and approximate gradient (1/2,1).

For eta>0 the shared update has loss 5/2+eta+17*eta^2/8, strictly worse than 5/2. The exact update has loss 5/2-8*eta+10*eta^2, strictly better for 0<eta<4/5. This refutes that averaging rule as a generally valid descent rule. It does not refute scalar reward modulation correctly derived with stochastic eligibility and appropriate assumptions.

## Projection and numerical scope

For an L-smooth real loss, exact gradient g and Euclidean projection onto a convex box, delta=Proj(theta-eta*g)-theta satisfies g dot delta<=-||delta||^2/eta. Thus loss(theta+delta)<=loss(theta)-(1/eta-L/2)||delta||^2. This conditional result does not prove the experiment's fixed step meets an unknown global smoothness constant.

Quantized gradients, bounded Q32 updates and parameter clipping differ from exact real projection. A perturbation r contributes g dot r and additional quadratic terms; real descent requires explicit error bounds. Every native return is instead checked against the exact integer contract. Forward trajectories and gradients remain floating-point research calculations.

Four exact rational trajectories check independently implemented gradient algorithms. Only the telescoping argument has general differentiable-system scope. Numerical agreement and this identity do not prove task improvement, retention, adoption, or RSI.

## Finite-model bounds and native arithmetic

For the declared parameter box, both the maximum row sum and maximum column sum of absolute A are at most 9/10. Controls have infinity norm at most 1 and x[0]=0, so every student state has infinity norm below 10. The teacher bound is 17/20, hence its state norm is below 20/3. Terminal error is therefore below 50/3. Exact adjoints satisfy ||lambda[t]||_infinity <= (50/3)(9/10)^(T-t).

Each component of the exact gradient, or of the specified mean-adjoint broadcast rule, has absolute value below (500/3) sum_(k>=0)(9/10)^k = 5000/3. Diagonal eligibility obeys |e[t+1]| <= (7/10)|e[t]|+10, hence its terminal-credit gradient is below 5000/9. One-step credit is below 500/3. Episode averaging preserves these bounds. These are real-arithmetic bounds for this finite model; they do not assert exact floating-point propagation.

Before entering native code, the implementation rejects nonfinite gradients and magnitudes above the deliberately wider limit 2048. Thus every admitted quantized input has magnitude at most 2048*2^32=2^43. Multiplication by -1 in Q32, then the declared positive Q32 learning rate below 1, then 1, cannot increase that magnitude or overflow the signed i64 result. The final update lies in the declared integer clamp. Parameter addition also remains below one Q32 unit in magnitude before its parameter clamp. This gives an arithmetic range argument for the actual admitted calls; the independent integer oracle additionally checks every return. A bound violation fails the run and is retained, rather than silently clipping the gradient or changing the protocol.
