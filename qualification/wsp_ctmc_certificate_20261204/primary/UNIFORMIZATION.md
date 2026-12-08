# Outward transition certificate for the stored finite CTMC

The preceding numerical audit is retained as a numerical audit. This successor
proves a separate finite-matrix statement with integer outward arithmetic.
It does not recover the physical constructor, continuous diffusion limit or
external data-generating law.

Interpret every stored off-diagonal generator word as an exact nonnegative
dyadic number. Define G* by retaining those off-diagonal entries and setting
each diagonal to minus their exact sum. Record, rather than hide, its difference
from the represented original diagonal. Let lambda be the smallest power of two
at least the largest exit rate. Then P=I+G*/lambda is exactly stochastic and
nonnegative. Uniformization gives

    exp(t G*) = exp(-x) sum_{k>=0} x^k P^k/k!,   x=lambda*t.

For k+2>x, the entrywise omitted tail is at most

    [exp(-x) x^(k+1)/(k+1)!] / [1-x/(k+2)].

Indeed every entry of P^j is in [0,1], and successive omitted Poisson weights
have ratio at most x/(k+2). No simulated path or sampled numerical residual
enters this bound.

Use 512 fractional bits, nonnegative integer lower/upper endpoints and directed
floor/ceiling for every scalar and sparse matrix product. Initialize exp(-x)
by reducing x to z<=1/2, bounding exp(z) by 160 positive Taylor terms plus its
geometric remainder, reciprocating and repeated squaring. Inputs are admitted
only for x<=256, matrix size33, three generators and twelve tables. Stop each
duration when its rigorous omitted tail is <=2^-100; cap at1024 powers and
120 seconds. All durations for one generator share the same successive powers.
Sparse multiplication uses the full nonzero support; it is not sparsification
of a dense transition matrix.

The complete integer intervals enclose exp(tG*). Compute exact upper bounds
on the maximum entry error and infinity matrix norm of each stored table.
The frozen pass thresholds remain entry error1e-10 and row-L1 error1e-9.
They qualify approximation of this fixed finite CTMC, not equality of a
stored float with a transcendental value.

For the literal stored G, let delta=max_i |sum_j G_ij|. G-G* is diagonal with
infinity norm delta. Since exp(tG*) is stochastic, the Duhamel formula and
Gronwall bound give

    ||exp(tG)-exp(tG*)||_infinity <= exp(t*delta)-1
                                      <= t*delta/(1-t*delta)

when t*delta<1. Add this exact rational quantity to the corresponding error
bounds. No row-sum defect is silently relabeled as exact conservation.

Because stored T is nonnegative, row normalization changes its row i by exact
L1 distance |1-sum_j T_ij|. Thus the same certified exp(tG*) error plus that
row residual bounds the normalized stored kernel used by the policy verifier.

For any fixed policy in a six-tick task with the same observation law and
initial latent law, a uniform per-tick row-L1 transition difference epsilon
admits a trajectory coupling with failure probability at most6*epsilon/2.
The realized endpoint reward lies in[-1,1] and each continuation fee is at most
0.24, so the path payoff span is at most2+6*0.24. The root value error is at most
that span times the trajectory bound; two policy values give twice that bound
for a policy improvement comparison. This transfers a root-value certificate
between these two fixed finite-grid transition descriptions. It does not
provide a uniform counterfactual posterior bound, discretization-to-continuum
bound, a different physical law, or market profitability.

The current actual parameters were inspected in the numerical audit. Source,
precision, truncation, thresholds and resource cap are frozen before this new
certificate is evaluated. Preserve failure without an automatic precision or
threshold change. Zero model evaluations or gradient updates are performed.
