# R399 global NDU embedding kernel and monotone-edit scope — independent SOURCE_ONLY review

Status: static source and mathematical review only. No Python AST, import, candidate call, qualification, H, model, provider, or ordinary Git-ref mutation was performed. The original three source artifacts are preserved byte-for-byte in this review packet.

## Reviewed identities

- global_ndu_embedding.py: 7665 bytes, SHA256 32a6ee97fa5073e332711003953eaeb74aee3085c917d5d4fe542bd910af4ae8; Git b3d01288a41cc1e590d05aea0f3e41819787d51d.
- SOURCE_CONTRACT.md: 3858 bytes, SHA256 82d262e024f7d4ec7210a4352858feb1d3027ca19e1dcb05608b0b809bf1566e; Git 1744f1de30120cec21f504272281534060cd1751.
- MONOTONE_EDIT_AND_INPUT_SCOPE_ZH.md: 8037 bytes, SHA256 e876e5aa2f62e93cef48328b8962637bcc5cdd0605a2850b1c62fc4b84f12fac; Git e6ceb53a57ac2d552d3715dd9a7d4822b2a97779.
- Inherited joint_moment_state.py: 11423 bytes, SHA256 1287a5be501790bb2409adc2c90a96637917ff242bdcc7b8eb0910a7c60141db, retained from dependency packet 8117deb0dedb969cc8f78130ba21147049c8eca6.

Conclusion: no specific mathematical or source-level blocker was found within the declared finite, exact-rational, conditional-moment interface. This is not an execution PASS, admission of a physical terminal law, validation of a trained policy, or a claim of global training optimality.

## 1. Exact embedding and scalar-moment gate

Writing mu=E[Y], v=Var(Y), lambda_star=sqrt(1+v/delta), expansion gives
G = mu - beta*(v+(mu-eta)^2)/(2*lambda)
    + beta*delta - beta*delta*(lambda+1/lambda)/2.
Consequently
J-G = beta/(2*lambda) * ((eta-mu)^2 + delta*(lambda-lambda_star)^2).
This identity proves the lower bound without computing a square root. It requires beta>=0, delta>0, lambda>0; the implementation's lambda>=1 restriction is a deliberate subset.

The source checks exact Evaluation/Fraction types, v=q-mu^2, L<=mu<=U, v>=0 and v<=(mu-L)*(U-mu). These are consistent scalar moment conditions for some law in [L,U]; they do not establish that the actual encoder, generator or cost process has this law. The source correctly leaves terminal_law_admitted and global_policy_optimum_claimed false.

An embedding point with lambda<=64 need not be a maximizer. The source and contract explicitly separate that claim from outer-grid coverage.

## 2. Outer-grid coverage and error

For a bounded terminal law, v<=D^2/4, D=U-L. The exact squared gate
lambda_max^2 >= 1+D^2/(4*delta)
is sufficient to include every lambda_star for the declared support. It is not replaced by a comparison against an outward square-root approximation.

The eta grid contains L and U, the scale grid starts at 1, and both are strictly increasing tuples with at most 17 entries. Thus a nearest grid point is at most half the maximum adjacent gap from each optimizer coordinate. At that pair lambda_g>=1, the exact gap identity yields
J-G_grid <= beta*(h_eta^2+delta*h_lambda^2)/8.
A singleton eta grid is admitted only when L=U. A singleton scale grid at 1 passes the uniform envelope only when D=0. Larger scale ranges for D=0 are conservative, not incorrect.

The return is only an outer discretization error. A bound on an implementable policy requires a genuine inner optimization error for the original admissible policy class and simultaneous evaluation errors. A history-by-history relaxation of a restricted shared-parameter neural class does not supply that inner error. The contract states this boundary.

## 3. Arithmetic work and rejection prefixes

For a complete embedding_value call the checked operations are:
five moment/support operations; seven through terminal_expectation; seven through outer_constant and final value. Total: 19.

For outer_grid_bound there are (n_eta-1)+(n_lambda-1) gap subtractions, six envelope operations and six final bound operations. Total: n_eta+n_lambda+10 <=44. The number of parameter pairs is at most 17*17=289; the function does not evaluate those 289 policies.

Work enforces exact Fraction inputs and 256-bit numerator/denominator results, with the inherited 8192-operation ceiling. These are post-operation checks, not a promise of zero intermediate allocation. In particular a point can refuse before a later algebraic cancellation would fit.

The parameter/evaluation/grid records retain accepted values and the current field or index before subsequent validation. Work retains the first error and failing operation's two operands. completed_fraction_stages records named completed stages, not every internal Python subexpression or a complete evaluation trace. Invalid-journal rejection before Work admission requires the caller's own invocation record. No stronger failure-retention claim is needed for this kernel's present contract.

## 4. Monotone edits and approximate old parameters

For one common eta/lambda and one common terminal objective,
J_new-J_old = G_new-G_old + A_new-A_old.
A_new>=0 gives the claimed lower bound. Exact old parameters make A_old=0. For uncertain old parameters, the stated endpoint-distance bound on A_old has the correct direction and coefficient beta/(2*lambda). Two separately bounded evaluations require subtracting both errors; a directly certified difference error may replace their sum, but common random seeds alone do not establish it.

Expanding G in the two raw moments yields
G = (1+beta*eta/lambda)*mu - beta*q/(2*lambda) + constant.
The stated absolute coefficient bound for E_G is therefore correct.

The deterministic old=1/new=0, eta=-1, lambda=1, beta=delta=1 example gives J_old=1, J_new=0, G_old=-1, G_new=-1/2 and A_old=2. For an explicit box consistent with the kernel, take [L,U]=[-1,1]. This makes the stated parameter premise transparent; it does not require changing the source.

The old=0/new=1 example with beta=4, delta=1, eta=0, lambda=1 gives G(0)=0 and G(1)=-1 while J(1)=1. It validly demonstrates a suboptimal alternating fixed point. Neither counterexample asserts beta*D<=1 or a nested Bellman monotonicity property.

The finite acceptance-count statement follows from J<=U and a fixed positive true improvement per accepted edit. It does not imply weight convergence, global optimality, finite termination with vanishing thresholds, or zero cost for rejected proposals.

## 5. Input and episode scope

For a finite input set, optimizing eta(x),lambda(x) separately represents E_x[J_x]. Optimizing one common pair represents population NDU over input and trajectory jointly. The variance decomposition prevents conflating these objectives. A shared parameter network may add a representation gap even when each per-input optimum exists.

The proof correctly requires simultaneously valid errors for adaptive edit selection and holds the chosen two parameters fixed over each episode. Reoptimizing the external pair after intermediate information changes the precommitment objective. Real model versioning, action feasibility, terminal-law identification, observation costs and rollback costs remain independent obligations.

## 6. Minimal review conclusion

No candidate changes are requested. The only editorial clarification suggested is spelling out [-1,1] for the first deterministic counterexample. Preserve the present source-only state until a separately frozen bounded qualification is reviewed and authorized. The existing full133 and full54 candidate sources are not modified by this review.
