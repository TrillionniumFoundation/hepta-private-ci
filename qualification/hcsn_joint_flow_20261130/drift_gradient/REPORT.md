# When a frozen first-passage model also approximates the training gradient

A uniform error bound on the firing probabilities alone gives no upper bound on the error of an ordinary BP derivative. This issue persists for an individual cell on the smooth continuation side, without grazing or a feedback bifurcation.

Let F(b) be the probability of hitting a fixed upper level d>0 by T under constant inward drift b, volatility sigma>0, and deterministic initial position zero. The reflected Gaussian formula gives the strictly positive derivative

$$
F'(b)=\frac{2d}{\sigma^2}e^{2bd/\sigma^2}\Phi\bigl(-(d+bT)/(\sigma\sqrt T)\bigr).
$$

Take a constant reference b0 and perturb it to b0 + sigma epsilon sin(theta/epsilon²). At every theta the path-event probability differs by at most the larger of the two endpoint probability changes from drifts b0 ± sigma epsilon. This is O(epsilon). At theta=0 the two probabilities coincide exactly, while the true derivative differs from the zero reference derivative by sigma F'(b0)/epsilon. With d=.42, T=.85, sigma=.45, b0=.22 and epsilon=.003 the uniform probability gap is only .001001 and the derivative gap is 111.16. This counterexample concerns replacing the model by a forward-accurate surrogate; autograd correctly differentiates each model it is given.

## A sufficient bound for drift-only learning

On a common canonical path space, consider two well-posed continuous diffusion laws P and P0 at a scalar parameter theta. They have the same initial law independent of theta and the same positive known volatility sigma, independent of theta. Their predictable drifts b(theta,path) and b0(theta,path) can depend on the history. Assume differentiability of these drifts at fixed path, with local uniform bounds justifying likelihood differentiation in quadratic mean and the stochastic exponential change of measure. Let A be a parameter-independent measurable event of the canonical path. Examples are an ordered reset threshold crossed before a fixed time or an arbitrary bounded observation interval. Define h=(b−b0)/sigma, and at the parameter being assessed assume |h|≤epsilon, |(partial b−partial b0)/sigma|≤eta, |partial b0/sigma|≤M. Let the first two differences be zero outside a deterministic subinterval of length L≤T. Then

$$
|\partial_\theta P(A)-\partial_\theta P_0(A)|
\le M\sqrt T\sqrt{e^{\epsilon^2L}-1}+\eta\sqrt L+M\epsilon L .
$$

For the proof write Z=dP/dP0 as the exponential martingale with integrand h. Bounded h implies E0[(Z−1)²]≤exp(epsilon² L)−1, by factoring Z² into the stochastic exponential for 2h and the bounded exponential of its accumulated quadratic variation. For each law the drift score is its own stochastic integral S = integral (partial b/sigma) dW. Subtract the two probability derivatives as E0[1_A(Z−1)S0] + E[1_A(S−S0)]. By Cauchy–Schwarz and Itô isometry, the first term is bounded by M sqrt(T) sqrt(exp(epsilon²L)−1). Under P, dW0=dW+h dt. Thus S−S0 is the stochastic integral of the score-integrand difference, minus the ordinary integral of (partial b0/sigma) h. Their L1 norms are at most eta sqrt(L) and M epsilon L. This establishes the inequality. For a finite capped count, summing the bounds event by event also bounds its mean-count derivative. A tighter result can exploit correlations or the observation functional. [Girsanov (1960)](https://doi.org/10.1137/1105027)

The hypotheses deliberately specify a common noise law and path event. A parameter-dependent volatility can make continuous-path laws singular. Moving the stopping boundary, changing the initial distribution, or changing the reset mapping can add a derivative of the observable itself. The inequality above only applies after accounting for those effects, such as transforming a smooth predetermined wall motion into drift with a fixed initial log-margin.

## An independent numerical check with state-dependent feedback

An example uses b0(theta)=.22+.36 theta. At time .32 a surviving path at point y sets its remaining drift to b0(theta)+sigma[epsilon tanh(4y)+theta eta cos(3y)]. The exact score integrates the absorbed Gaussian density at the intervention time times the future hitting probability at distance d−y, plus the probability of a previous hit. The implementation differentiates both the first-leg killed density and the second-leg drift at fixed y. A separate finite difference re-integrates the full probability at displaced parameters. Nine combinations of epsilon and eta passed. At epsilon=.1 and eta=.05, absolute gradient error versus the frozen model was .00706, with upper bound .13257. The bound is conservative but verifies what extra assumptions distinguish a forward approximation from a training-gradient approximation. Run python gradient.py to reproduce every value.
