# Free-boundary transmission, readout edits, and encoder gradients

This directory tests what information a boundary link must carry and measures a cheap local edit on a small real classification task. The implementation uses a perpetual constant-cost stopping model as an explicit reduced neural cell. It excludes the finite-maturity debt rollover term in the full He–Xiong valuation.

## When a boundary or margin suffices

Let the layer's positive asset and boundary be $(V,B)$. For a positive post-shock state above the boundary define $x=\log(V/B)$. Between layer updates the log-distance follows $X_t=x+\mu t+\sigma W_t$, with a boundary held fixed for the forecast horizon $T$. Its boundary-hit probability is

$$
F_T(x)=\Phi\!\left(\frac{-x-\mu T}{\sigma\sqrt T}\right)
+e^{-2\mu x/\sigma^2}\Phi\!\left(\frac{-x+\mu T}{\sigma\sqrt T}\right),
\qquad x>0.
$$

The absorbing extension equals one for $x\le 0$. Suppose the transition, normalized output, shock covariates and reset preserve simultaneous scaling of $(V,B)$ (or satisfy the corresponding distributional equivariance). The log-ratio is the complete invariant of positive rescaling. For each state pair with equal ratio there is a positive scale relating the two. The scaling assumption gives the same conditional predictive law. Induction extends the assertion to a sequence of such transitions. A constant positive boundary by itself carries no instantaneous state variation, although an evolving boundary may encode earlier inputs.

If the next stage subtracts a known, fixed quantity $d$ in absolute units, its new log-distance is $x'=\log(e^x-d/B)$ when the argument is positive. The pair $(B,x)$ recovers the answer. Consider four equally likely states $(B,G)$ with $B\in\{1,2\}$, absolute gap $G=V-B\in\{0.25,0.50\}$. States $(1,0.25)$ and $(2,0.50)$ share their original log-ratio. With $d=0.2$, the impact differs across those states. Given $\sigma=0.45$, $\mu=-0.07125$, $T=0.5$, their hit probabilities are 0.89270 and 0.69253. Holding the absolute gap constant also leaves different post-shock log-distances when the boundary varies. These collisions apply to the named scalar representations. A scalar specifically constructed for this single target, such as its conditional hit probability, can of course suffice.

For an observation $S$, the optimum Brier forecast is $\mathrm E[p\mid S]$. Expanding squared error gives the exact excess against the full-state predictor, $\mathrm E[(p-\mathrm E[p\mid S])^2]$. All predictors below are population-optimal given their specified inputs.

| Input | No shock | Absolute shock of 0.2 | Monte Carlo with shock |
| --- | ---: | ---: | ---: |
| Both boundary and log-ratio | 0 | 0 | 0 |
| Log-ratio alone | 0 | 0.0050085 | 0.0050184 |
| Absolute gap alone | 0.0163960 | 0.0078323 | 0.0078309 |
| Absolute boundary alone | 0.0163960 | 0.0327547 | 0.0327735 |

The simulator independently samples a terminal log-distance and a Brownian-bridge crossing conditional on that endpoint. It uses 250,000 independent paths per cell with common random numbers across shock scenarios. The paired Monte Carlo standard errors in the last three entries of the right column are 0.0000556, 0.0000836 and 0.0001456. This test measures numerical/structural validity under the stated process. External predictive validity requires observations of the target process.

## Digits with two complementary views

The 1,797 observations are from the 13-writer UCI Optical Recognition test partition redistributed with scikit-learn. All split names below refer to fresh within-corpus splits. [Dataset documentation](https://scikit-learn.org/stable/modules/generated/sklearn.datasets.load_digits.html)

Each row of an 8×8 real scikit-learn digits image contributes two four-coordinate parity views. Their union is the original row. All observations come from one image modality. The transfer task moves the image one pixel right and zero-pads the left boundary. Each stratified split has 700 clean parent examples (150 reused as output-retention anchors), 150 shifted support, 150 clean and 150 shifted validation, and 270 clean and 340 shifted test. The underlying image IDs of these sets are disjoint apart from the explicit anchors. Ten declared split/initialization seeds reuse the same 1,797-image corpus, so across-seed dispersion measures split and initialization sensitivity. It cannot estimate independent-population uncertainty or prevent writer overlap.

The two-layer stopped cell uses a geometric diffusion and a perpetual constant cost. With rate $r$, payout $\delta$, volatility $\sigma$, the negative characteristic root $\nu$ solves $\sigma^2\nu(\nu-1)/2+(r-\delta)\nu-r=0$. Cost $K$ corresponds to optimal boundary $B=\nu K/[r(\nu-1)]$. For $x>0$, its normalized equity channel is

$$
 E/V=e^{-x}\left[\operatorname{expm1}(x)-\operatorname{expm1}(\nu x)/\nu\right].
$$

Equity is zero in the stopping region. The second channel is the finite-horizon hit probability above. It is a digital first-passage claim. Its globally absorbing continuation can have a derivative kink at zero. At each tick the model maps a new input and prior channel activity into the log-value and log-boundary. The boundary is held fixed within each conditional channel evaluation. The first layer sends log-boundary and log-ratio into the second. In the carrier ablations, zeros replace one member of that pair before the second layer. The fixed-boundary ablation uses boundary 1 in both layers.

### Frozen representations and local least squares

The comparison matches the two-layer channel width (12), sequence length, flattened readout dimension (192 feature coordinates and an intercept), examples and readout objective across encoders. The nonlinearities, number of active frozen matrices, input scales and temporal dynamics differ. LIF has hard reset, and the causal dot-product attention baseline uses frozen random projections. These are feature-bank controls. They do not estimate the performance of optimized Transformer or surrogate-gradient SNN architectures.

For shifted-support features $X$, label residuals $R$, and parent-anchor features $A$, the edit minimizes

$$
\frac{\|X\Delta W-R\|_F^2}{2n}
+\frac{\|A\Delta W\|_F^2}{2a}
+\frac{0.05}{2}\|\Delta W\|_F^2.
$$

Every model and solver sees the same penalty. Feature statistics come from the parent fit split only. The cached- and sample-gradient L-BFGS solvers use Jacobi scaling. The direct Cholesky solver includes formation of the Gram matrix and right-hand side in its update time. Initial exploratory unpreconditioned L-BFGS exhausted 500 iterations and gave inconsistent solutions on some shifted draws. The reported comparison uses preconditioning, checks residual objective gaps and separately evaluates practical early stopping.

| Frozen representation | Clean parent | Shifted parent | Clean after edit | Shifted after edit |
| --- | ---: | ---: | ---: | ---: |
| Moving boundary, both carriers | 94.26% | 37.12% | 90.30% | 87.74% |
| Fixed boundary | 94.26% | 36.97% | 90.30% | 88.85% |
| Boundary carrier alone | 94.19% | 38.26% | 89.70% | 88.15% |
| Log-margin carrier alone | 94.26% | 38.00% | 91.22% | 87.21% |
| Tanh recurrent | 95.33% | 38.94% | 91.07% | 89.53% |
| Binary LIF | 78.85% | 27.94% | 61.19% | 61.56% |
| Causal attention | 83.67% | 32.91% | 78.85% | 81.12% |

For the moving-boundary representation, both gradient solvers reach the same two test accuracies as Cholesky in all ten splits. The largest final relative objective gap is below $3.1\times 10^{-9}$. Median single-thread times for the precomputed-feature update are 0.94 ms for Cholesky, 96.14 ms for cached-Gram L-BFGS and 166.76 ms for sample-gradient L-BFGS. Requiring only that both validation accuracies reach within one percentage point below the converged direct solution at prespecified checkpoints gives 5.89 ms and 9.02 ms for the two iterative methods, including checkpoint validation. Their corresponding mean held-out clean/shifted scores are 90.37%/87.85% and 90.56%/87.68%. The time comparison uses this single small quadratic. Its closed form applies equally to the other frozen encoders. Parent training, raw feature extraction and evaluation are separate costs. Native event hardware and text/image/audio benchmarks are outside this experiment.

## Joint training and practical stopping budgets

A second experiment fixes a 0.05 floor on parent feature standard deviations so encoder drift cannot magnify nearly inactive coordinates excessively. It compares three updates from exactly the same parent, clean anchors and shifted support. For joint learning, the encoder incurs an additional quadratic penalty of 0.01 around its parent coordinates. The readout has exactly the anchored objective above when the encoder is frozen. Adam follows the analytic channel derivatives through both layers and all eight recurrent ticks. Twelve random encoder directional gradients agreed with central differences to a maximum relative error of 1.36e-9 on an interior numerical example. Both layer weights and the readout can change during training.

An initial 32-step pilot selected the last checkpoint on nine splits. The expanded comparison searches steps 0, 1, 4, 12, 32, 96 and 256 at three fixed learning rates by mean accuracy on the two disjoint validation sets. It records both the cost of the selected training trajectory (excluding validation) and the full search. The direct method includes all 300 raw support and retention-anchor feature evaluations in its cold update time.

| Update | Clean test | Shifted test | Median update trajectory | Median full tuning |
| --- | ---: | ---: | ---: | ---: |
| Parent | 94.33% | 38.82% | — | — |
| Frozen encoder and direct head | 90.37% | 88.35% | 3.86 ms | No search |
| Joint BP from parent | 92.37% | 89.56% | 1.759 s | 5.562 s |
| Direct head, then joint BP | 90.78% | 88.41% | 0.731 s | 5.666 s |

The longer-budget joint update beat the direct head on the average of the two held-out accuracies in nine of ten paired splits. Six of ten selected 256 steps, so this remains a finite-compute comparison. The local direct update gave faster adaptation and a measurable clean-domain loss. The extra representation updates recovered part of that loss and improved mean shifted accuracy. This small experiment does not include general-purpose model pretraining.

A fourth hybrid resolves the exact anchored head after every encoder update. If $W_\star(\theta)$ minimizes the ridge objective at encoder parameter $\theta$, stationarity of its head term gives the derivative of the reduced objective by holding this optimal head fixed. The method applies BP to the encoder alone and checks the resulting reduced gradient against central differences after re-solving the head in the two displaced models. Across ten splits, the best finite-difference step in each check gave maximum relative discrepancy $1.23\times10^{-9}$. The mean clean/shifted test accuracies were 91.15%/88.44%, at a median selected trajectory cost of 0.538 s. This hybrid recovered some clean-domain accuracy relative to one head solve and remained below the full joint update on both averages. The validated steps for the reduced-gradient method were 0, 32, 96, or 256. The full grid cost a median 6.54 s.

## Recovering two independent cell coordinates

For a fixed horizon, normalized equity and hit probability depend on one ratio. Let a second state determine a positive forecast horizon. On the active side the normalized equity derivative and the first-hit time density satisfy

$$
e'(x)=(1-1/\nu)\{e^{-x}-e^{(\nu-1)x}\}>0,\qquad
\partial_T F_T(x)=\frac{x}{\sigma\sqrt{2\pi T^3}}
 \exp[-(x+\mu T)^2/(2\sigma^2T)]>0.
$$

The Jacobian determinant of $(x,T)\mapsto(e(x),F_T(x))$ is their product. The first coordinate determines $x$ uniquely, and with this known the second determines $T$ uniquely within its attainable probability range. Both derivatives vanish linearly with $x$ at fixed positive $T$. The determinant therefore vanishes quadratically near contact. In the units of this experiment and at $T=1$, the Euclidean Jacobian condition number grew from 184 at $x=0.1$ to $1.49\times10^6$ at $x=0.001$. Across 285 grid points in $[0.1,1]\times[0.25,2]$, a finite-difference Jacobian agreed with the analytic one to a maximum relative error of $7.21\times10^{-10}$. Noiseless inverse recovery reached a maximum coordinate error of $6.7\times10^{-15}$.

To test whether this structure permits a useful direct weight edit, a synthetic cell has $\log x=c^\top a$ and $\log T=c^\top b$. Both channel outputs are given as local teaching targets with controlled noise. Each of ten seeds uses 160 support contexts with six features including the intercept, plus 1,000 independent evaluation contexts. Plain inversion solves the two monotone scalar equations and regresses their transformed coordinates on $c$. A second direct solver weights the coordinate fit by the local channel Jacobian. The iterative competitor fits the original channel errors with analytic-Jacobian Levenberg–Marquardt. The parent is a perturbed teacher. With exact channel targets, all three methods recover this single cell to floating-point agreement in its independent channel outputs. A general network's task labels need not identify its individual cells' target outputs.

| Center of log-distance $x$ | Output noise s.d. | Plain inverse RMSE | Weighted inverse RMSE | Joint nonlinear least-squares RMSE |
| ---: | ---: | ---: | ---: | ---: |
| 0.35 | 0.001 | 0.000206 | 0.000201 | 0.000195 |
| 0.35 | 0.01 | 0.002016 | 0.002675 | 0.001948 |
| 0.035 | 0.001 | 0.025678 | 0.000511 | 0.000179 |
| 0.035 | 0.01 | 0.036337 | 0.014374 | 0.002326 |

Entries are seed medians of test output RMSE against the noise-free teacher. The near-contact parent has median RMSE 0.024257. At output noise 0.01 the plain inverse is worse than this parent. Weighted inversion improves its median error at the same noise. It still trails the nonlinear fit. The noisy near-contact median wall times were 1.48, 1.81 and 5.90 ms respectively. This comparison quantifies the conditioning cost of replacing learning with direct inversion even when local targets are explicitly supplied.

## Reproduction

The offline experiment needs NumPy, SciPy, scikit-learn and threadpoolctl. All scripts run on CPU, with BLAS constrained to one thread for training timings.

```sh
python carrier_sufficiency.py --output carrier_sufficiency_results.json
OPENBLAS_NUM_THREADS=1 python boundary_digits.py --output boundary_digits_results.json
OPENBLAS_NUM_THREADS=1 python joint_boundary_bp.py --output joint_boundary_bp_results.json
OPENBLAS_NUM_THREADS=1 python variable_projection.py
OPENBLAS_NUM_THREADS=1 python horizon_identification.py
OPENBLAS_NUM_THREADS=1 python inverse_channel_edit.py
```

Each output embeds its source digest. Raw split-level results, optimization diagnostics and runtime settings are included in JSON.
