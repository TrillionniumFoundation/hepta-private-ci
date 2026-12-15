# Identifying and editing a first-hit generator without backpropagation

## Result

For a constant one-dimensional killed diffusion, a known starting distance and
two distinct positive discount rates identify drift and diffusion variance from
their exact infinite-horizon first-hit transforms. With diffusion fixed, one
transform gives a closed-form drift edit. This is a specific generator inverse,
not a general inverse of neural-network training.

The fixed [protocol](PROTOCOL.md) and executable [verification](verify.py)
produced [results.json](results.json):

| Check | Observed result |
|---|---:|
| Random admissible laws | 10,000 / 10,000 recovered |
| Maximum absolute drift / variance errors | 1.84e-11 / 3.30e-13 |
| Fixed-diffusion single-transform drift error | 8.88e-16 |
| Independent finite-time density integrals | 288 checks; maximum error 9.83e-15 |
| Unused discount and new starting-distance log-transform error | 1.42e-14 |
| Survival / discounted renewal consistency residuals | 1.55e-15 / 4.44e-16 |
| Invalid-input classes | 8 / 8 rejected |
| Complete measured local verification wall time | 1.1862 seconds |

The measured time includes sample construction, inverse checks, quadrature,
diagnostics and the simulated first-hit experiment, up to result serialization.
Python startup/imports, source acquisition and method development are excluded.
There is no measured comparison with training and no claimed speedup ratio.

## Derivation

Let dX = mu dt + sigma dW, with x=X(0)>0, sigma>0 and
tau=inf{t>=0:X(t)<=0}. Write the discounted first-hit transform as

    H_r(x) = E_x[exp(-r*tau); tau<infinity], r>0.

Its boundary problem is

    (sigma^2/2) H'' + mu H' - r H = 0,
    H(0)=1, H(infinity)=0.

The unique bounded solution is H_r(x)=exp(-kappa_r*x), where

    kappa_r = (mu + sqrt(mu^2+2*r*sigma^2))/sigma^2.

This root is evaluated as 2*r/(sqrt(mu^2+2*r*sigma^2)-mu) when mu<0,
avoiding subtractive cancellation. The interface takes log H; exp(log H) can
underflow even when the inverse is well resolved. One checked case has logs
-4800.30 and -4801.20: both ordinary probabilities are zero in FP64, while their
stored log values recover mu=2 and sigma=.05.

**Single-channel edit.** Given sigma and target h in (0,1), set
kappa=-log(h)/x. Then

    mu_new = sigma^2*kappa/2 - r/kappa.

This changes the physical generator. It is not a change of a risk readout label.
Every finite-hit, survivor, continuation and reset computation must be evaluated
again under the edited generator.

**Two-channel identification.** Let 0<r1<r2 and
kappa_i=-log(H_ri)/x. The generator equation gives

    ri = (sigma^2/2)*kappa_i^2 - mu*kappa_i.
    sigma^2 = 2*(r2/kappa2-r1/kappa1)/(kappa2-kappa1).
    mu = sigma^2*kappa1/2 - r1/kappa1.

The determinant of the coefficient matrix in (mu,sigma^2) is
kappa1*kappa2*(kappa1-kappa2)/2, which is nonzero. Positivity requires
1<kappa2/kappa1<r2/r1. A nonpositive recovered variance is rejected.
For condition assessment, the implementation uses dimensionless exponents
a_i=-log(H_ri) and identifies (mu/x,sigma^2/x^2); its coefficient matrix has
rows (-a_i,a_i^2/2). Its 2-norm condition number must not exceed the fixed 1e10
cutoff. This is a numerical admission rule, not a sampling-error guarantee.

## Nonidentification and observation bias

A single transform cannot identify both drift and diffusion. In the recorded
counterexample, x=1,r=.3 and H_r=.4 are shared by
(mu,sigma)=(-.28617,.3) and (.04369,.9). Their probabilities of firing by t=1
are .01390 and .25236 respectively. Equal discounted output does not imply
equal neuron dynamics. At r=0, eventual hitting probability is identically one
for every mu<=0, making that channel even less informative.

Finite observation horizons require a different inverse. For the true law
mu=-.3,sigma=.7,x=.8, truncate the observations at T=.5 and use r=.2,.8.
If these finite transforms are falsely treated as infinite, the inverse returns
mu=+1.99015,sigma=1.33895 with condition number 39.32. Thus even the drift sign
is wrong despite an apparently benign linear system. The declared finite-horizon
input is rejected. Callers remain responsible for correct provenance; the
function cannot infer a false horizon declaration from two values alone.

The simulated uncensored experiment uses exact inverse-Gaussian first-hit times
for mu=-.4,sigma=.8,x=1.2. Across 20 samples of 50,000 events, estimates range
from -.40272 to -.39372 for mu and .79165 to .80634 for sigma. These are measured
sampling fluctuations in the specified synthetic law, not confidence intervals
for real data. Positive-drift laws also have never-hit mass; collecting only
observed hits would condition away that mass and change the transform.

## Common-generator verification and provenance

The finite transform is checked against the independent density integral

    G_r(T,x) = integral_0^T exp(-r*t)
        * x/(sigma*sqrt(2*pi*t^3))
        * exp(-(x+mu*t)^2/(2*sigma^2*t)) dt.

Survival is 1-G_0. With reset distance x_reset>0, fixed refractory duration d>=0,
and the same generator after each reset, the expected discounted spike count is

    H_r(x) / (1-exp(-r*d)*H_r(x_reset)).

This renewal identity is infinite-horizon. It must not be reused with finite
G_r(T,x) substituted for H_r; a finite-horizon reset law requires convolution
over event times. Input-dependent drift, moving boundaries, nonstationary noise,
or coupling during each interval also require their actual transition law.

The first-hit construction follows the same constant log-diffusion generator
underlying He and Xiong's finite F/G kernels, equations (8) and (9):
[published author PDF](https://www.princeton.edu/~wxiong/papers/rollover.pdf),
[Journal of Finance DOI](https://doi.org/10.1111/j.1540-6261.2012.01721.x).
The inverse identities above are derived here; they are not attributed as a
claim made by that financial paper. They concern stochastic first-hit transforms,
not equity smooth-pasting, and they do not reconstruct a general free boundary.

For Hepta, these functions are a candidate local generator identification/edit
primitive. Integration still needs measured target transforms from the correct
observation law, uncertainty-aware parameter admission, a shared generator in
all channels and task-level retention tests. Known kernel parameters and exact
synthetic observations do not supply missing representation or network weights.

## Reproduce

From the repository root, with NumPy and SciPy installed:

```bash
python qualification/hcsn_continuation_20261205/resolvent_inverse/verify.py \
  --output /tmp/hepta_resolvent_inverse_reproduction.json
```

The output path must not exist. The result records all source/protocol SHA256
values and the observed repository base commit. No checkpoint is modified and
no model is adopted by this qualification.
