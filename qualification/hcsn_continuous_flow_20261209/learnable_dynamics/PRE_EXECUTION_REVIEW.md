# Independent review before the first physical-parameter run

The parallel HX theory researcher independently read the mathematical argument
and source before any new physical-parameter qualification executed. The
review found the source/kernel drift signs, continuous-delay chain rule,
positive-gap cancellation and complete birth-measure propagation consistent.
It did identify a flaw in the intended independent reference: the inherited
fixed 120-mode eigenfunction formula is underresolved at elapsed time 1e-5,
which occurs after perturbing a grid-aligned refractory delay by 1e-5.

That reference defect is corrected before execution. The original Volterra
forward is unchanged and remains byte-identical to its pinned Git blob.
`spectral_reference.py` uses the finite-interval heat-kernel image sum at
sigma^2*u/L^2<=0.02 and the 120-mode eigenfunction representation otherwise.
Nine images, indexed -4 through 4, are used for both exit sides. This is a
second representation of the same independent killed diffusion law, not the
candidate Volterra identity. At the switch, omitted image distances are at
least nine corridor lengths for an interior point, giving a Gaussian exponent
at most -2025 before the finite drift factor; the long-time eigen tail is
bounded by its exp(-0.01*pi^2*n^2) decay. The actual fixed domain in the
protocol is used for this truncation rationale; no all-parameter error theorem
is claimed.

An overlap diagnostic compares the image/eigen forms at four elapsed-time
scales and four interior points. The six physical parameters, three epsilons,
three grids, main derivative gates and no-data scope are unchanged. The new
reference and this review note are included in the qualification source hashes.
No failed run has been hidden: the original proposed spectral diagnostic was
corrected by analytic review before its first execution.
