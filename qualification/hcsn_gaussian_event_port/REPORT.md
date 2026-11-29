# A differentiable first-passage port with an explicit uncertainty model

## Exact scope

A deterministic lower-boundary hitting probability extended by one on the stopped side is continuous and has a derivative jump at contact. When observation or population uncertainty gives a Gaussian distribution for the starting log safety margin, the exact one-interval population probability and discounted hitting factor are smooth in the mean. This result supplies a nonzero derivative at mean contact and preserves the probabilistic meaning of the output under that explicit uncertainty model. The output is a marginal probability for a population or observation. Its value at mean zero can be below one because the latent state can still be above the boundary.

Let X∼Normal(h,s₀²) with s₀>0, independent of Brownian increments thereafter. Freeze the barrier and drift μ across [0,t] with σ,t>0. At X≤0 set τ=0. Otherwise let τ be the first time X+μu+σWᵤ reaches zero. For q≥0 the port is B_q(h,t)=E[exp(−qτ)1{τ≤t}]. B₀ is event probability and B_q for positive q is the discounted hit factor used in monetary recovery. Actual payable loss also depends on the coupon, principal and recovery. This port is an extension of the static first-hit law used in He and Xiong, *Rollover Risk and Credit Risk*, Journal of Finance (2012), equations (8)–(10). [Author copy](https://www.princeton.edu/~wxiong/papers/rollover.pdf)

## Two bivariate normal evaluations

Write v=√(μ²+2qσ²), s=σ√t, w=√(s₀²+s²) and ρ=−s₀/w. For each j∈{v,−v} use

    k_j = (−μ+j)/σ²,    H_j = h+k_j s₀²
    a_j = H_j/s₀,        b_j = (−jt−H_j)/w
    L_j = exp(k_j h + k_j² s₀²/2).

With Φ₂ the standard bivariate normal CDF of correlation ρ,

    B_q(h,t) = Φ(−h/s₀) + Σ_j L_j Φ₂(a_j,b_j;ρ).

The sum is over the two signed terms, also when v=0. To derive this expression, use the one-dimensional inverse-Gaussian first-hit law at X>0. Its discounted integral is the sum of terms exp(k_jX) Φ((−jt−X)/s). Exponential tilting of the Gaussian X shifts its mean to H_j. Introducing an independent standard Gaussian Z, the remaining conditional probability is Pr(X>0, X+sZ≤−jt), which gives the bivariate CDF above. The immediate-hit atom contributes the first term.

For gradient implementation use ∂ₐΦ₂=φ(a)Φ((b−ρa)/√(1−ρ²)) and the symmetric formula for ∂ᵦΦ₂. Each summand contributes L_j[k_j Φ₂+∂ₐΦ₂/s₀−∂ᵦΦ₂/w] to ∂ₕB_q; the atom contributes −φ(h/s₀)/s₀. The port is C∞ in h. More directly, the deterministic stopped payment as a function of starting margin is bounded and nonincreasing, with total variation one. Convolution with the Gaussian kernel therefore gives the uniform analytic bound

    0 < −∂ₕ B_q(h,t) ≤ 1/(s₀√(2π)).

This is a single-port sensitivity bound. Multiplication by inter-layer matrices or high gains can still enlarge the network Jacobian. If the neural model instead calls for an exact deterministic margin, the reparameterization x(u)=u³/(a²+u²), a>0, crosses with zero first and second derivatives, so the stopped deterministic probability in u is C² with zero slope at contact. It retains the deterministic single-path law at x(u) and changes the geometry of the learned margin.

## Independent flux check

For positive t let S²=s₀²+σ²t, m_*=t(σ²h−μs₀²)/S² and s_*=s₀σ√t/S. The continuous component of the first-hit time distribution has density

    j(t) = φ((h+μt)/S) [s_* φ(m_*/s_*) + m_* Φ(m_*/s_*)] / (S t).

It follows by multiplying the initial Gaussian density with the inverse-Gaussian first-hit density and integrating x>0. Consequently ∂ₜB_q=exp(−qt)j(t), and integrating this flux plus the separate atom provides an independent time-domain calculation without a bivariate CDF. The atom can only be charged once to the corresponding incoming cohort. Treating a surviving or refractory population as a fresh unconditional Gaussian at each time step would inject spurious immediate events. A regenerative network must propagate its actual survivor distribution, account for reset mass, and explicitly choose where any new observation uncertainty enters.

Run `python qualification/hcsn_gaussian_event_port/verify_port.py` to reproduce the 288 regular binary64 comparisons. The maximum value discrepancy between the formula and the independent integral was 2.99×10⁻¹⁶. The maximum discrepancy between the analytical mean gradient and finite differences of the independent integral was 1.14×10⁻⁹. The analytical horizon gradient and differences of the bivariate formula agreed within 2.27×10⁻¹⁰. All 288 probabilities were in [0,1], mean gradients were negative and horizon gradients positive. For μ=0, σ=0.35, s₀=0.12, t=1.3, the hit probability at h=0 was 0.9070204 with derivative −0.9573543. These comparisons exercise a scalar CPU reference on the stated grid. An accelerator kernel, low-precision tails, sequential filtering, comparative training quality and hardware efficiency require separate measurements.
