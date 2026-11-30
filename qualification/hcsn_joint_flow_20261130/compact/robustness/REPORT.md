# Target-caption rank neighborhoods in frozen COCO image keys

The frozen COCO gallery contains 6,405 text embeddings for each of the three original image/text checkpoints. For each of eight edited image keys per checkpoint, this audit derives the all-direction radius in the 32-dimensional input to the last image readout on which the designated caption stays strictly first. It uses the original pictures' extracted feature keys, checkpoint weights, frozen text embeddings and stored eight-unit edits. The module receives constructed feature displacements for numerical verification. Image-space validity or similarity to a real photograph would require additional assumptions about the image encoder.

| Frozen edited model | Minimum guaranteed fraction of its support radius | Median | Maximum | Median absolute radius in unscaled key units |
| --- | ---: | ---: | ---: | ---: |
| Equity gate | 0.27114 | 0.45057 | 0.56111 | 0.26406 |
| Squared gate | 0.25211 | 0.41172 | 0.51190 | 0.24294 |

The equity gate has the larger neighborhood for all 24 checkpoint/request cases. The median paired ratio of radii is 1.09781, ranging from 1.07493 to 1.11635. The support radius and injected residual are identical in each paired comparison. The 24 cases consist of eight requests reused across three seeds. They do not supply 24 independent images or a test of general semantic robustness.

## Finite-gallery argument

Write the parent head as $Wq+b$. For the center $q_i$, let $u_i=Wq_i+b$, $v_i$ be its injected residual, and $R_i$ the radius used at installation. The support balls are pairwise disjoint. Within this ball the compact edit has raw output $u_i+Wh+g(\|h\|/R_i)v_i$. For each competitor $j$, let $d_j=t_i-t_j$ be the difference between target and competitor text embeddings. Dividing raw output by a common positive norm preserves its rank comparisons. At $\|h\|=s$, the exact smallest raw gap against competitor $j$ is

$$
d_j^\top u_i+g(s/R_i)d_j^\top v_i-s\|W^\top d_j\|_2 .
$$

Cauchy–Schwarz achieves equality along $-W^\top d_j/\|W^\top d_j\|_2$ whenever the denominator is positive. The minimum across all 6,404 competitors is consequently the worst possible radial margin, including the possibility that the nearest competitor changes with the radius.

For an interval of radii $[l,h]$, bound the affine loss by $h\|W^\top d_j\|$. For a positive residual projection use the minimum of the gate over that interval, and use its maximum for a negative residual projection. The equity table consists of 256 piecewise cubics. Its extrema are computed from the endpoints and real derivative roots within each relevant segment, accounting for clipping and both sides of each seam. A positive lower bound for every competitor establishes strict top rank throughout the interval. The solver starts from the center and extends this lower bound to the observed sphere crossing by interval subdivision where needed. In the checkpoint tensor arithmetic interpreted over the reals, the lower frontier and the computed first zero agree within $1.01\times10^{-9}R_i$ in every case. Computations used ordinary float64 evaluation of these bounds, without outward-rounded interval arithmetic.

For comparison the coarser derivative argument bounds the gate displacement by the maximum smooth derivative times radius, plus the sum of the jumps in the stored rounded table. The equity derivative bound in normalized radius units is 2.83041 and its total seam variation is $2.76\times 10^{-6}$. The squared gate has exact slope bound $8/(3\sqrt3)=1.53960$. This global derivative calculation gives median safe fractions of only 0.16059 and 0.26673. Accounting for the direction of each individual caption difference and the actual gate segments yields the sharper values in the table.

## Verification against the installed module

For every radius a concrete direction is selected from the competitor minimizing the exact sphere margin at the crossing plus $0.0001R_i$. The script supplies that key directly to the original float32 Torch module, applies its original normalization and ranks all frozen captions. At 99% of the established inner radius along this direction the designated target stayed first in all 24 cases per method. At the outer test point it lost first in all 24 per method. JSON retains the 32 coordinates of each witness, target and competing caption IDs expressed as gallery positions, score margins, support radii, model digests and per-request bounds. These directions are mathematical feature-space tests and have not been mapped to realistic image changes.

## Untuned smoothstep control

Changing only the radial profile to the classical cubic smoothstep $g=u^2(3-2u)$ with $u=\max(0,1-(s/R)^2)$ keeps the same centers, radii, residuals, center response, boundary value and zero boundary derivative. Its median guaranteed fraction is 0.53184. Its radius exceeded the equity gate on each of the 24 cases, with a median paired cubic/equity ratio of 1.20619. Thus the ordering on this particular feature-space ranking measure is cubic smoothstep, equity, squared gate. The equity-versus-squared result does not isolate the financial source of the shape.

The supplementary check also computes an upper bound over all possible scalar radial responses in $[0,1]$ with these frozen centers, residual directions and support radii. At a proposed fraction $f$, the common scalar $g$ must satisfy $a_j+b_jg-fR\|W^\top d_j\|\ge 0$ for every competitor, where $a_j=d_j^\top u_i$ and $b_j=d_j^\top v_i$. Maximizing $f$ under these inequalities and $0\le f,g\le1$ is a two-variable linear program. The inequalities are jointly affine in $(f,g)$: a feasible endpoint and the strictly feasible center $(0,1)$ also give feasible interpolated points, with strict positive gaps before the endpoint. A smooth strictly compact extension to the support wall may impose further constraints. The per-request upper fractions range from 0.37048 to 1.00000, with median 0.74675. The cubic gate achieves a median of 71.30% of that case-specific ceiling. The ceiling uses the observed gallery and serves as a geometric diagnostic.

## Reproduction

Run with the same frozen COCO data tree used by the compact-edit study and the compact directory containing its original module, weights and results.

```sh
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python verify_radius.py /path/to/coco_pairs /path/to/compact --output rank_radius_results.json
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python shape_control.py /path/to/coco_pairs /path/to/compact
```
