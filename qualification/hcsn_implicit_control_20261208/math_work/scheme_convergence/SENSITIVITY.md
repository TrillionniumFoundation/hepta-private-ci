# Sensitivities justified by the forward theorem

## 1. What converges without another derivative theorem

Let \(f_h(\theta)\) be the vector of upper-boundary time-average and
terminal features, and \(f(\theta)\) its continuous-law limit. The forward
result proves convergence for fixed finite parameters, and uniformly on
compact parameter sets under its fixed-input/initialization assumptions.
The head is

\[
 \ell_h=f_hW+d,\qquad \ell=fW+d.
\]

Because \(W,d\) do not affect the boundary or law, their logit Jacobians
are explicit: \(\partial\ell_{h,k}/\partial W_{jk}=f_{h,j}\) and
\(\partial\ell_{h,k}/\partial d_k=1\), with the usual zero entries for
other classes. These Jacobians converge. For fixed labels, the softmax and
cross-entropy derivative with respect to logits are continuous, so head
and output-bias loss gradients converge as well.

For a hidden parameter direction \(v\) and **fixed nonzero** perturbation
\(\epsilon\), the secant

\[
 \frac{\ell_h(\theta+\epsilon v)-\ell_h(\theta-\epsilon v)}{2\epsilon}
\]

converges to the corresponding continuous-model secant. This is a genuine
finite-perturbation sensitivity statement, not a hidden infinitesimal
adjoint theorem.

## 2. A continuum first-window perturbation bound

There is also a quantitative local stability result for the actual
all-active physical initialization \(\delta_a\). On a compact parameter
set choose a common proof window \(s<\tau\) for which the finite-corridor
Picard coefficient from `../feedback_wellposedness/` is at most \(q_*<1\).
Every candidate starting boundary leaves \(a\) inside its corridor, so
the same physical initial law is admissible for all parameters.

Let \(L_0\) bound the parameter Lipschitz constant of the learned initial
boundary, and let \(L_{T,\theta}\) bound the direct parameter dependence
of the sigmoid target at fixed wall and moments, on the compact input,
boundary, and moment domain. These constants are finite for the current
fixed Brownian contract and finite parameter set. Comparing the two
variation-of-constants maps gives

\[
 \|b_\theta-b_{\widehat\theta}\|_{\infty,[0,s]}
 \leq
 \frac{L_0+\alpha sL_{T,\theta}}{1-q_*}
          \|\theta-\widehat\theta\|.
\]

For an external-input perturbation, the analogous bound is
\(\alpha L_{T,x}\|x-\widehat x\|_{L^1(0,s)}/(1-q_*)\), with fixed
parameters. This follows from the already-proved integrated cohort moment
bounds. It does not demand differentiability of individual hitting times.

This simple quantitative argument is stated for the **first** short window
with a common physical initial law. Later windows have different full laws
under perturbed parameters; a separate stability estimate for that change
is needed before recycling the same formula globally. Qualitative finite-
horizon parameter continuity follows from the forward-law compactness and
uniqueness argument, but is not upgraded here to that quantitative bound.

## 3. What hidden BP convergence still needs

Finite-grid BP differentiates a finite C2 recurrence in its ideal real
arithmetic domain. To identify its limit with a continuous hidden-parameter
or input adjoint would additionally require:

- Differentiability of the continuous killed-law and typed exit measures
  under the relevant boundary and parameter perturbations.
- Control of delayed event/release sensitivities and their feedback into
  the boundary ODE.
- Uniform stability and consistency of the differentiated discretization,
  including endpoint killing and the narrowing reset stencil.

The current forward martingale argument does not supply these bounds.
Reset-stencil first/second derivatives can scale as \(h^{-1},h^{-2}\),
and endpoint rates as \(h^{-2}\). Vanishing endpoint **occupation** alone
does not prove that differentiated endpoint terms vanish.

If a continuum derivative exists and a uniform forward error bound
\(e_h\) were known, secants with \(\epsilon_h\downarrow0\) and
\(e_h/\epsilon_h\to0\) could be analyzed by a separate two-limit
argument. Neither an explicit \(e_h\) rate nor convergence of raw
autograd hidden gradients has been proved here. Keeping these statements
separate prevents forward convergence from being misreported as complete
BP-to-continuum convergence.
