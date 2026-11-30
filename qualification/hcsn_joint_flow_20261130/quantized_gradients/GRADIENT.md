# Training across a sampled and quantized boundary signal

A log-time first-passage packet has tractable gradients before quantization. A deterministic integer rounding step changes the training problem. Randomized adjacent-level rounding gives another, explicitly defined loss whose exact gradient can be evaluated from endpoint differences. The derivation below covers differentiable feature and weight maps feeding the packet and any downstream loss for which the finite conditional expectations exist.

## Backpropagation through interpolation

For one log-margin input x>0 the Brownian first-hit probability at time t has log-margin derivative

$$
\frac{\partial F}{\partial\log x}
=-2z\phi(z+a)-2az e^{-2az}\Phi(-z+a),\qquad
z=x/(\sigma\sqrt t),\quad a=\mu\sqrt t/\sigma.
$$

Linear interpolation in log time commutes with differentiating this coordinate. Its derivative error can also be bounded over every positive margin on $[t_{\min},t_{\max}]$. Write $u=\log t$, $A=|\mu|\sqrt{t_{\max}}/\sigma$. From the time derivative formula for $F_{uu}$,

$$
\partial_{\log x} F_{uu}=\tfrac12z\phi(z+a)
\{[1-z(z+a)](z^2-a^2-1)+2z^2\}.
$$

Set $v=|z+a|$ and form the polynomial
$$
P(v)=\tfrac12(v+A)\{[1+(v+A)v](v^2+2Av+1)+2(v+A)^2\}.
$$
All coefficients are nonnegative and $|\partial_{\log x}F_{uu}|\le P(v)e^{-v^2/2}/\sqrt{2\pi}$. With $M_0=1$ and $M_k=(k/e)^{k/2}$, one uniform constant is $C_x=(2\pi)^{-1/2}\sum_k [v^k]P(v)M_k$. Linear interpolation from real-valued log-time knots of spacing d gives a log-margin gradient error bounded by $C_x d^2/8$. The same bound holds under fixed mixture weights for a common additive log scaling of all the starting margins. When the mixture weights or drift depend on the trained parameter, their additional chain-rule terms must also be included.

At the Table I log diffusion with t in [.01,1], $C_x=2.52791$. At 9, 17 and 33 knots, theoretical absolute error limits were .10471, .02618 and .006545. On 321 margins and 1,101 times the corresponding measured gradient differences were .01353, .003487 and .000880. Float CDF interpolation supports ordinary reverse mode for the stated coordinate. A deterministic nearest-bin output is locally constant away from its boundaries and generally nonsmooth at a crossing. It had zero finite local change in all 120 speech checks.

## An unbiased gradient for stochastic quantization

For packet coordinates $y_i\in[0,1]$ within bins of width $\Delta=1/(2^b-1)$, draw $q_i$ independently from its two adjacent levels, placing probability $p_i=(y_i-l_i)/\Delta$ on $u_i=l_i+\Delta$. This preserves the mean of every transmitted coordinate. For any downstream loss $L(q)$ the objective $\mathcal L(y)=\mathbb E L(q)$ is multilinear in the coordinates inside each grid cell. Therefore,

$$
\partial_{y_i}\mathcal L(y)
=\mathbb E_{q_{-i}}\frac{L(q_{-i},u_i)-L(q_{-i},l_i)}{\Delta}.
$$

Multiplication by the actual upstream Jacobian gives the trainable parameter gradient. The expectation uses exactly the same other sampled bits in both endpoint evaluations. One can sample an input coordinate i with positive known probability and divide its contribution by that sampling probability for an unbiased directional derivative. At bin boundaries the neighboring one-sided gradients can differ. The objective being differentiated is the expected loss under stochastic quantization. A deterministic rounded-loss objective has different derivatives. Replacing the quantizer by the identity on the backward pass equals neither derivative in general.

For a final affine class-logit layer $c(q)=b+W^\top q$ followed by cross-entropy for target d, evaluate one sampled forward and set $s=\mathrm{softmax}(c(q))$. All the coordinates' conditional endpoint differences can be evaluated sharing these class probabilities. For coordinate i,

$$
D_i=
\frac{\log\sum_j s_j e^{(u_i-q_i) W_{ij}}-
      \log\sum_j s_j e^{(l_i-q_i) W_{ij}}}{\Delta}-W_{id}.
$$

The expectation of $D_i$ is the gradient above. This takes two log-normalizer evaluations over classes per coordinate and sampled packet, with no rerun of upstream feature extraction. Reuse relies on the affine final map; a nonlinear downstream network must evaluate its own endpoint changes. The output weights still require their ordinary parameter gradient when trained. Expending Monte Carlo samples to reduce variance incurs real computation.

For this affine-softmax model $\mathcal L(y)$ also exceeds the cross-entropy at the mean logits by convexity. Center each row of W across classes, which leaves class probabilities and losses invariant. The softmax cross-entropy Hessian is $\mathrm{diag}(s)-ss^\top$ with spectral norm at most one half. Indeed for a unit vector its quadratic form is the variance of its class coordinate under s, bounded by one quarter of its squared range, which is at most 2. By the second-order bound and the independent variances of at most $\Delta^2/4$,

$$
0\le \mathbb E L(q)-L(y)\le \frac{\Delta^2}{16}\sum_i\|W_{i,:}-\bar W_i\mathbf 1\|_2^2.
$$

## A controlled derivative test using spoken-digit labels

We refit the same frozen 19-query ridge head on all 6,600 training examples from the original packet experiment. For 40 original test utterances, four pre-specified row offsets in each digit, choose one of their 52 populations using a fixed pseudorandom seed. Its four active log margins receive one common additive perturbation. The five log-time knots from .01 to 1 define its transmitted coordinates. All other groups are conditioned on their fixed rounded packets. The time-feature partial derivatives are the analytic derivatives above. For this five-coordinate conditional problem we can enumerate every one of the 32 stochastic outputs. Thus the reference derivative includes the actual class loss and every quantization outcome of the chosen group. It tests one conditional directional derivative per utterance and precision. It does not fit a new multimodal encoder or measure top-one training improvement.

| Quantization | Median magnitude of exact scalar derivative | Median absolute bias in the fully averaged straight-through gradient | Median absolute error for 8 sampled packets with all softmax differences | Median error with 512 sampled packets and all softmax differences |
|---|---:|---:|---:|---:|
| 2 bits | .04520 | .001598 | .000292 | .0000318 |
| 4 bits | .04637 | .000386 | .000137 | .0000112 |
| 8 bits | .04613 | .0000209 | .00000745 | .000000800 |

For all 120 cases the exact pullback agreed within $5.07\times10^{-11}$ with a centered derivative of the exhaustively enumerated expected loss within the active set of quantization bins. The perturbation followed the local upstream derivative, which suffices for this derivative check. The stochastic Jensen gaps at 2, 4 and 8 bits had medians .001116, .0000442 and .000000218; all respected the upper bound. With a single coordinate sampled per draw, 512 draws still gave median errors .00116, .00215 and .00170. This higher-variance estimator can be unbiased and still have larger error and cost than a biased straight-through estimate. Paired class-normalizer changes reduce variance in this particular head. No training-speed advantage was measured here.

## Reproduction

The program verifies the exact speech experiment source and its UCI archive. Its first argument is the sibling directory containing speech.py and horizon_packet.py.

```sh
OPENBLAS_NUM_THREADS=1 python trainable.py /path/to/horizon-extension /path/to/spoken_arabic_digit.zip
```

The source dataset is Mouldi Bedda and Nacereddine Hammami's Spoken Arabic Digit, licensed CC BY 4.0. [Source and data DOI](https://archive.ics.uci.edu/dataset/195/spoken%2Barabic%2Bdigit)
