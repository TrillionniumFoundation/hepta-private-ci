# Independent review of the nonlinear gauge family

## Decision and review scope

The declared bounded, time-independent-alpha family is mathematically consistent across its backward value problem, forward physical density, stationary renewal rate, boundary susceptibility and positive-delay solution map. No blocking discrepancy was found in that scope after explicitly retaining continuity across the fixed pieces of the initial reference density. This is an internal independent mathematical and source review, not external peer review or a formal proof-assistant certificate.

The reviewer read the complete theory, analytic implementation, fixed protocol and verification driver; rederived the identities below; checked the recorded source lineage; and inspected the complete first result. No new BVP, forward grid, parameter search, model fit or spectral experiment was run for this review. The original numerical result was not replaced.

## Backward generator and intervention problem

Writing `a = H'/H` gives `a' = alpha-a^2`, `mu = 2D a`, and `L_alpha mu = 0`. Consequently `(y-c)/r + mu/r^2` is a particular solution for the prescribed linear reward. Multiplying a test function by `H` reduces the backward differential expression to a constant-potential heat expression. The stated `q` and `v` homogeneous solutions and the coefficient `B` therefore satisfy the actual generator and upper Neumann condition.

The derivative of `q` is strictly negative below the upper wall by its weighted divergence equation. This proves that the lower smooth-fit coefficient is well-defined, including at alpha zero; it is not inferred by dividing by the zero derivative of the value at the stopping boundary. The equation for `U'`, with `mu'-r<0`, gives positive continuation derivative and positive lower curvature. Differentiating smooth fit then gives `A_b>0`, strictly negative `K_b`, and the exact cost-envelope identity `dU/dK=-N`.

The positive-cost domain is correctly separated from the broader formula domain. For the fixed example `c>L`, the elliptic maximum principle gives a negative value and the expression for `K` is positive on the whole admitted threshold interval. The QVI is posed on a full bounded comparison process with lower reflection; a constant continuation of the value below the proposed boundary has the required generator inequality. The compulsory age state, smooth fit and reflecting conditions account for the local-time and delayed-reset terms in the verification argument. The proof does not silently omit policies that visit the lower physical endpoint.

## Actual renewal law and forward transformation

The first-passage mean follows independently by solving its divergence-form equation with an integrating factor `H^2`. The primitive `z S_alpha(z)/H_alpha(L-z)` produces the stated tanh, polynomial and tan branches and has a continuous alpha-zero limit. The stationary density's probability current is minus the renewal rate below reset and zero above reset. Its active mass plus the uniform age mass is one; the stationary rate is therefore a rate of the same physical process.

For the physical forward operator, `p=H v` gives `p_t=H D(v''-alpha v)` away from the reset source. Thus `w=exp(D alpha t)p/H` obeys the reflected heat equation with the stated transformed reinjection. The lower absorbing and upper reflecting boundary conditions transform as claimed because `p(b)=0` and `H'(L)=0`. The physical flux multiplier is `H(b) exp(-D alpha t)`. The ratio at two different boundary times, the initial factor `1/H`, and the reset factor `1/H(a)` are all necessary and are retained in the Volterra equation.

For negative alpha, positivity is required only on the physical bounded interval. The auxiliary heat-potential construction is not incorrectly claimed to use a positive cosine Doob function on an unbounded half-line. At the unused lower reflector the full comparison-process transform would have a Robin condition, which is also disclosed.

## Positive-delay existence and continuum derivative

The global argument is a valid application of the previously proved heat-potential result after checking the additional gauge hypotheses. On a compact admitted alpha domain, `H`, its inverse and their required derivatives are bounded. A fixed positive transmission delay and refractory delay make every method-of-steps slab use known earlier sources. Multiplication by the gauge preserves the initial regularity and upper boundary condition; the physical initial flux compatibility condition is unchanged. The Volterra kernel bound acquires a finite gauge ratio and an exponential factor on each finite horizon, and the propagated density-slope bound remains finite.

The initial reference density must be continuous across its fixed partition, with piecewise `C1` regularity and compatible endpoint traces. Allowing independent jumps between its pieces would not meet the inherited initial Lipschitz hypothesis or the claimed time-zero slope bound. This qualification was made explicit during review.

For alpha differentiation, the entire-function formulas avoid a false square-root singularity at zero. The transformed initial profile includes both the alpha multiplier and the initial-boundary displacement. When the transformed flux is converted back to physical units, the alpha terms in its time-zero trace cancel, leaving the same differentiated compatibility condition as before.

The logarithmic derivative of the two-time gauge ratio contains differences at `t` and `s`, each of order `t-s`, plus the potential term `-D(t-s)`. It therefore adds no nonintegrable kernel singularity. The original boundary-shape cancellation and quadratic remainder remain necessary. The source derivative includes the delayed physical flux derivative and the alpha dependence of both exponential and reset normalization. The physical density claim remains in `C_t L1`, where the prior moving-domain remainder was established. These points support the stated local finite-time Fréchet claim, with fixed diffusion, geometry and delays and time-independent alpha during a rollout.

## Susceptibility and the small nonzero-alpha neighborhood

The moving-flux derivative contains a term that would be easy to lose. Since the stationary equation implies `p_*''(b)=mu(b)J/D^2`, its perturbation is

\[
\widehat j=D u'(b)+\widehat\beta\mu(b)J/D.
\]

After `u=H v`, the homogeneous boundary response and the delayed reset Green function give precisely the numerator `k_s tanh(k_s Z)+a_H(b)` and denominator `1-exp(-sd) h_s(a)` in the proposed susceptibility. At zero frequency both vanish; their derivatives give `chi_alpha(0)=-J^2 T_b=Phi_alpha'(b)`. The spurious mass-direction zero must be removed from a multiplied characteristic equation, while a genuine fold zero remains.

The inherited strict zero-drift upper bounds are `0.8783700496893938` and `0.9372417183765447`, below the rounded rational bounds used in the proof. They are inherited only at alpha zero. On a compact parameter neighborhood, the reset gap and cosine positivity gap stay positive. For sufficiently large `|s|` in the right half-plane, `Re(k_s)` grows at least as a constant times `sqrt(|s|)`; the reset transform decays exponentially and the closed-loop tail is uniformly `O(|s|^-1/2)`. Compact continuity plus this uniform tail is sufficient to preserve the strict outer-branch small-gain margin for some nonzero open alpha neighborhood.

The three stationary branches persist by their nonzero implicit derivatives. The middle branch keeps gain above one and therefore a positive real characteristic root. This is a result within one generator family, rather than an unsupported transfer of numerical spectra between two unrelated models. The neighborhood radius is not quantified by this proof, and the fixed static examples at alpha plus or minus `.05` have not received those spectral certificates.

## Implementation and retained numerical evidence

The analytic source implements the alpha-zero entire expansion, the correct partial derivatives, the physical-site derivative and the ALE boundary chain term. Cost inversion differentiates the compiled-cost family; the separate fixed-cost alpha derivative is explicitly returned rather than conflated with that partial derivative. The static verifier solves the physical value, first-hit and mean-time BVPs independently, and the direct physical finite-volume check does not evolve a gauge-transformed state.

All 16 recorded gates passed on the one prospective set of three alpha values and prescribed grids. These small checks concern static quantities and a fixed-boundary killed mode, not a full nonlinear delayed-network rollout or a training advantage. Their exact results and costs remain in the original `RESULTS.json`.

The first driver successfully wrote that full result, then exited with a stdout JSON serialization error involving `numpy.bool_`. The original driver is preserved. Independent AST comparison confirms that deleting only print-expression nodes makes the original and revised driver ASTs identical; the scientific computation and saved-result serialization were unchanged. No scientific rerun was used to repair the final stdout summary.

The implementation explicitly rejects the declared domain violations and unresolved floating-point denominators or curvatures. This review does not establish uniform relative accuracy for every extreme finite input or a production numerical API. Full-population audio and the currently implemented native integration still use their separately frozen zero-drift model.

## Remaining limits

The channels are exact frozen static values and risks; they are not the future value of an arbitrary changing-boundary policy. They are not independently adjustable mechanical force gains. Full density, refractory age and delayed history remain part of the state. The proof does not learn the delays, make alpha an arbitrary time-dependent input, provide global nonlinear attraction or a stable spiking cycle, quantify the nonzero-alpha spectral interval, or establish large-model learning and complete training-cost advantages.
