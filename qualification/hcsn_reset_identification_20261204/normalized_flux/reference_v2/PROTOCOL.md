# Independent normalized-flux reference: one dimensionless successor

## Pre-execution scope and provenance

This is an independently implemented backward boundary-value reference for the fixed normalized stationary renewal-reward operator. It shares only the two pinned original financial-price source files with the producer. It does not import the positive-kernel producer, Torch implementation, or their output arrays. At this protocol's creation, no new normalized-flux producer values have been read by this reference author.

The original local physical-variable reference was sealed 2026-12-05T04:03:42Z, then attempted all twelve inputs: five status-0 successes and seven status-1/max-node failures. That branch remains failed; its inaccessible local files are NOT claimed to have been copied to this remote directory. Original source SHA256 bced7d7684ddd318406afd5954dde2dcb737c2567c214567dbc7d27bcfaba0fc; original protocol SHA256 434ffc2c84896ce611adaba309b4080bbb8b0ab340eaaed505071dbf3216070a; reported result SHA256 c87800e85021f01bb956785daff7a13f70ba672004841d629537f57bdf1005f3. This paragraph records previously read metadata, not a fresh byte verification of the offline files.

The local dimensionless successor never started. This new remote successor is the one authorized algorithmic repair. Its new protocol, exact source files, and execution request must be stored and hashed before execution.

Remote directory: /home/qian-qi/HeptaRuntimeTasks/hcsn-normalized-flux-reference-20261204-v2
Host: rog, ordinary account, CPU, single thread, no package installation, 360-second process cap, no GPU access or other-job changes. The remote environment is Python 3.14.4, NumPy 2.3.5, SciPy 1.16.3. The original local reference used Python 3.12.16/SciPy 1.17.0; therefore an eventual improvement is not causally attributed solely to rescaling.

Both financial sources are exact bytes from TrillionniumFoundation/hepta-private-ci commit b6aefd76f37c340fcec846a36ed3e5ae4d4c4769:
- qualification/hcsn_reset_identification_20261204/hx_reset_bridge/native_source/contract-edit/contract_edit.py
  SHA256 d78b0eb9a20e67d45e4e85728e8e003f3e7bc7b165d0527e68990243101cfc6b
- qualification/hcsn_reset_identification_20261204/hx_reset_bridge/native_source/theory/he_xiong_reference.py
  SHA256 0a82fa1bd8bd8802a5c351a9b8a2e3223b3a7ca9d50acd8f12cbd1ce9141b78d

## Fixed physical problem

Construct smooth_contract(recovery=0.6, premium=0.08). Let A(x)=equity(x)/boundary and L(x)=(amortized+terminal-debt(x))/face. Fix

H(x)=x+0.1*A(x)+0.6*L(x)^2/(L(x)^2+0.03^2).

This neural drift is an additional modeling assumption; it is not the original financial firm's dynamics or an original-paper closed-form reset solution. The original raw A is used in H. Only in g_A=A/(1+A), raw A in [-1e-10,0) may be clipped to zero, with the count and minimum reported; a value below -1e-10 fails the reference.

D=0.004; M=1.3; absorbing x=0; reflecting x=M; deterministic refractory h=0.05; fixed independent reset support (0.15,0.40,0.65), weights (0.25,0.50,0.25). All are held fixed when differentiating the physical protective input I.

Three sources: g_0=1, g_A=A/(1+A), g_B=L^2/(L^2+0.03^2). For each source,

D*T_xx+(I-H)*T_x=-g, T(0)=0, T_x(M)=0,
D*S_xx+(I-H)*S_x=-T_x, S(0)=0, S_x(M)=0,

where S=partial_I T. Exactly twelve physical input values are attempted, in this order: Python binary64 0.40+0.02*j for j=0,...,10; then archived Ic=0.5054776060880155. Ic is a fixed number from an earlier experiment, not recomputed or selected here. The older phase-results SHA256 reported by the parent is e329e2d1221ab828bd47a388a65fa4274b6e0f8fc696100f8483827e1b7c7da9; those original result bytes are not recreated here.

Let tau=sum_k w_k*T_0(r_k), R_A=sum_k w_k*T_A(r_k), R_B=sum_k w_k*T_B(r_k), Z=h+tau. Outputs are (h/Z,R_A/Z,R_B/Z). Use the quotient rule with mixture S values for partial_I; then multiply by -D/M to obtain the derivative with respect to u=(0.48-I)*M/D. The three outputs share one scalar input; they are not three independent state coordinates or a probability simplex.

## One fixed rescaled algorithm

Use xi=x/M; t=D*T/M^2; a=t_xi=D*T_x/M; s=D^2*S/M^3; v=s_xi=D^2*S_x/M^2. For each source block (t,a,s,v),

t'=a,
a'=(M/D)*(H(M*xi)-I)*a-g(M*xi),
s'=v,
v'=(M/D)*(H(M*xi)-I)*v-a.

Boundary conditions: t(0)=s(0)=0 and a(1)=v(1)=0. The analytic state Jacobian and boundary Jacobian are supplied. Use scipy.integrate.solve_bvp once per input with initial mesh linspace(0,1,513), zero initial states, tol=bc_tol=1e-8, max_nodes=20000. No continuation, warm start, retry, changed mesh budget, tolerance tuning, or post-comparison solver change is allowed.

The physical state vector (T,T_x,S,S_x) is obtained by multiplying each scaled block by Lambda=(M^2/D,M/D,M^3/D^2,M^2/D^2). Its x derivative multiplies the scaled xi derivative by Lambda/M. Physical and scaled right-hand sides are evaluated separately for residual diagnostics.

## Acceptance and diagnostic conventions

Every attempted input records status, message, niter, nodes, warnings, finite values, output, sensitivity, and both scaled and physical boundary residuals. This successor accepts a row only if solve_bvp status is zero, all returned states/output/derivatives are finite, scaled maximum boundary residual <=1e-8, and physical maximum boundary residual <=1e-8. All twelve accepted rows are required for a complete reference. A failure remains a failure even if its approximate outputs resemble another method.

The scaled solve_bvp tolerance does NOT certify the same normalized physical residual as the original solver. With physical residual r_p=(Lambda/M)*r_s, the normalized residual is
r_p/(1+|f_p|)=(Lambda/M)*r_s/(1+|(Lambda/M)*f_s|).
The maximum possible normalization amplification near f_s=0 is 325, 250, 105625, 81250 for the four equations. We report, without converting it into a pass by relabeling, whether the physical Lobatto aggregate residual also meets 1e-8. Values/sensitivities still face the original independent comparison gate.

For each final solver interval, compute the same three-point interior Lobatto residual estimate used by solve_bvp (midpoint weight 32/45, symmetric offsets sqrt(3/7)*halfwidth with weights 49/90). Retain componentwise normalized RMS estimates and aggregate RMS in both coordinates, plus maxima, component names, physical interval locations, per-state sizes, and final meshes. This is a residual estimator, not a rigorous continuum error bound. The source components and interval locations permit a better diagnosis than the first local run, which did not retain component residual arrays. No claimed localization of that original run is invented.

A progress JSON is atomically updated after each input and final meshes/residual arrays are checkpointed. A hard timeout or interrupted job gives incomplete status; it is not silently restarted. A complete run writes results.json and final_arrays.npz. There are no new samples, training, fit choices, or biological observations in this experiment.

## Unchanged producer comparison gates

Only after this protocol, source and request have been hashed and sealed may producer numerical outputs be read. The main gate remains max absolute error <=1e-5 for every one of the twelve-by-three output entries AND u-derivative entries against accepted reference rows. If this successor lacks a complete accepted reference, that full gate cannot be closed. The parent's separate Torch float64 gradient, float32, stress, coarse/fine and timing gates remain outside this reference program and are not relaxed.

## Mathematical scope

The common positive Green measure plus a refractory atom gives an expectation of bounded features with q=(y-x)/M in [0,1] and logits affine in -u*q. Each channel satisfies dF/du=-Cov(F_feature,q), hence absolute derivative <=1/4. This algebraic bound can hold even for an inaccurate positive quadrature, so it cannot replace the physics-accuracy comparison. In Euclidean norm the stacked three-channel derivative bound is sqrt(3)/4, not 1/4. The operator is for stationary constant input with fixed physical parameters; it does not establish finite-time/pathwise spike gradients, trainability, nonvanishing deep gradients, or superiority to an ordinary activation.
