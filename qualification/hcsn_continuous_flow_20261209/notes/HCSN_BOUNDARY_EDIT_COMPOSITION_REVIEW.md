# Independent review: composition of boundary-target edits

This is a read-only mathematical review of
`hcsn_boundary_edit_composition.md`. It runs no model, oracle, solver or fit,
and does not modify the frozen five-proof manifest.

Final reviewed source SHA-256:
`0ac64e3bc90292294f6bfc5246a6ee04a8116f7db1108e19459a64104dec1e6c`.
The source incorporated the compatible-preimage and optimizer-versus-state
differentiability clarifications below before this review was finalized.

## Conclusion

The local uniform sensitivity, feedforward error recursion, stationary
recurrent contraction domain and global target-error bound are correct under
the stated compact-window, active-observation, compatible-target and fixed
physical-parameter assumptions. The additional recurrent row constraints
preserve a convex ridge QP, but do not preserve the earlier special
two-dimensional three-edge solution algorithm.

## Local and layerwise bounds

For the edited gains, the local feedback equation is uniformly contractive
with the predeclared q_i. Subtracting two fixed-point equations gives
`|delta K_i| <= L_i |delta z_i|/(1-q_i)`. Composing with a Lipschitz message
readout of constant M_i gives the stated D_i. Choosing a uniform gain-domain
bound before editing is essential: it keeps the recurrent weight constraints
convex instead of making D_i an optimization-dependent nonlinear coefficient.

The target-state controller residual is evaluated at the target upstream
features. Comparing the actual neuron first with the same edited neuron at
those target features, and then with its target message, gives

\[
 e_\ell\le D_\ell|r_\ell|+D_\ell|W_\ell|e_{\ell-1}.
\]

The product-and-sum infinity-norm bound follows by induction. No step assumes
that local errors cannot amplify with depth. Exact compatible residuals and
exact initial inputs give exact realization by the same induction.

## Stationary recurrent case

`B=D|W|` is nonnegative. The fixed positive vector p and the convex row
budgets give `Bp <= q_net p`, hence contraction in the stated weighted
infinity norm. For a differentiable state map, its Jacobian is bounded in
absolute value by B; consequently `I-D_y F` is invertible and its inverse
operator norm is at most `1/(1-q_net)` in that same norm.

The compact product of message ranges is invariant, so Banach's theorem
applies to the stationary circuit. This is a fixed-context state theorem.
It does not transfer to a time-varying population PDE or reset/delay process
without an additional argument.

The absolute-value row constraints are convex and admit the usual linear
epigraph representation in t_ij. A positive ridge on all original weight,
bias, external-input and normalized-gain coordinates makes the objective
strictly convex in those coordinates. The stated feasible example is valid;
there is no corresponding requirement that every supplied target be exactly
interpolable. Auxiliary t values may be nonunique, as the note correctly
states. The constrained recurrent problem is a convex QP, rather than the
unconstrained-weight two-gain Schur problem from the earlier note.

For the actual stationary fixed point y and a compatible supplied target,

\[
 |y-y^*|\le B|y-y^*|+D|r|.
\]

Iterating this inequality is legitimate because `B^n` tends to zero when
`rho(B)<1`; the remaining series is nonnegative. It proves
`|y-y*| <= (I-B)^(-1) D|r|`, and the weighted norm corollary follows from
the same row budgets. The proof does not require an incorrect componentwise
division of matrices or sign assumptions on W.

## Qualifications made explicit in this review

Physical boundary and its nondegenerate fixed affine normalization are
invertible message coordinates on the strict cost interval. If the note's
optional message readout psi is generalized to an arbitrary noninjective
Lipschitz function, constructing the target logit also requires a compatible
target cost K_i* (or a chosen preimage) with psi_i(K_i*)=y_i*. A desired
message alone is insufficient to determine the target controller coordinate.

The implicit-gradient statement concerns the circuit state at fixed edited
parameters. It does not establish differentiability of the constrained QP
optimizer as a function of targets: changing an active set can make that
separate map nonsmooth. The note does not need such optimizer
differentiability to establish its editing or error bounds.

These are exact-real, target-conditioned results. No additional numerical
qualification, retention claim, externally labeled task training or speed
advantage follows from this review.
