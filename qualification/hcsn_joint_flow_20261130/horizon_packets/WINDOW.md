# A finite-precision boundary signal over a continuous future-time window

Two stationary price averages can hide substantial differences in future crossing probabilities. For a layer that needs finite precision over a specified positive time interval, samples of the first-passage CDF give an explicit accuracy–communication tradeoff. The encoder can send the same packet before the downstream layer selects one or more times. The following guarantee holds for every initial live population with the given constant-coefficient crossing law.

## Uniform approximation and its error constant

Let $x>0$ be the distance in log space to a fixed absorbing boundary, $\mu$ the drift, $\sigma>0$ the diffusion scale, and $F(x,t)$ the first-hit probability through t. He and Xiong's formula for F is the reflection formula for the drifted Brownian log margin, starting in the continuation set. The first-hit density implies, with $u=\log t$, $z=x/(\sigma\sqrt t)$, $a=\mu\sqrt t/\sigma$ and $\phi$ the standard Gaussian density,

$$
F_u=z\phi(z+a),\qquad F_{uu}=\tfrac12 z\phi(z+a)(z^2-a^2-1).
$$

Fix $0<t_{\min}<t_{\max}<\infty$ and $A=|\mu|\sqrt{t_{\max}}/\sigma$. Write $M_0=1$ and $M_k=(k/e)^{k/2}$ for $k=1,2,3$. With $v=z+a$ we have $z\le |v|+A$ and $|z^2-a^2-1|\le v^2+2A|v|+1$. The maximum of $|v|^k e^{-v^2/2}$ is $M_k$. Expanding the product gives the uniform curvature bound

$$
|F_{uu}|\le C_A=
\frac{M_3+3A M_2+(1+2A^2)M_1+A M_0}{2\sqrt{2\pi}}.
$$

For any probability distribution of the initial live margin, integrating preserves this bound and the linear interpolation error estimate. On N equally log-spaced time knots write the spacing as $d=\log(t_{\max}/t_{\min})/(N-1)$. At each knot transmit the average crossing probability with b-bit rounding to the nearest value in $\{j/(2^b-1)\}$. Given only this packet, linearly interpolate in log time. Convex interpolation preserves the maximum rounding error. Hence for every queried t in the interval,

$$
|\widehat F(t)-F(t)|\le C_A d^2/8+[2(2^b-1)]^{-1}.
$$

Here F denotes the population CDF. At a particular query u in a log interval $[u_j,u_{j+1}]$, replace $d^2/8$ by $(u-u_j)(u_{j+1}-u)/2$. This also gives a direct resource rule. To guarantee error $\epsilon>1/[2(2^b-1)]$, take $N\ge1+\log(t_{\max}/t_{\min})\sqrt{C_A/[8(\epsilon-1/(2(2^b-1)))]}$ and round up. These are sufficient bounds. Uniformity covers arbitrarily many starting atoms and arbitrary weights. Physical time must be measured in the same units as drift and volatility; agreement at the selected times does not certify other dynamics or pathwise sampled spike gradients.

In the Table I log-motion law on [.01,1], $C_A=0.450726$. Nine 8-bit probabilities (72 bits per population) ensure an error no larger than .020631 at **every** future time in that range. Seventeen 8-bit probabilities improve the bound to .006629. In 321 initial margins from .0001 to 1.7 at 1,101 deadlines, working maximum differences were .007816 and .003475, respectively. Since each mixed exact output averages pure-state values, the analytic bounds require no particular initial distribution. Quantization occurs after mixing in a layer that transmits population expectations.

A controlled deadline task drew 10,000 pairs of six-atom populations and 10,000 independent log-uniform deadlines. The target was which population has the higher exact chance of crossing by its query. There were 5,019 and 4,981 labels in the two classes. With nine 8-bit channels the receiver agreed with the exact rank on 9,979 pairs. Its own observed probability gap exceeded twice the uniform bound in 8,696, which proves the exact choice in those cases. Seventeen 8-bit channels gave 9,983 correct with 9,581 provably unchanged. These are rankings of synthetic event laws, independent of individual finite-sample firing observations.

## Expected repeated firing

For a fixed reset law with a strictly positive absolute refractory delay $\rho$ and identical independent postreset interarrival laws, let $L_p(u)$ denote the discounted first hit of the initial population and $L_R(u)$ that of the restart margin. The Laplace transform of the expected event counting measure is

$$
\mathcal J_p(u)=L_p(u)\sum_{k\ge0}[e^{-u\rho}L_R(u)]^k
=\frac{L_p(u)}{1-e^{-u\rho}L_R(u)},\quad u>0.
$$

The positive known multiplier shows that the full mean firing-time law and full initial first-hit law determine each other. Thus the exact-state lower bounds for individual future first hits also apply to complete mean firing under this reset model. For a finite horizon T, an absolute error at most $\epsilon$ in the initial CDF **throughout** [0,T] induces at most $\epsilon(1+\lfloor T/\rho\rfloor)$ in the mean count: convolve with each subsequent cycle distribution, each of mass at most one, and sum only the terms that can fit before T. A packet beginning at positive $t_{\min}$ only controls that lower interval if it is handled separately. If all starting margins are at least $x_{\min}>0$, the omitted early first-hit mass is bounded by $F(x_{\min},t_{\min})$. For $x\downarrow0$ the first-hit mass can concentrate at time zero. Feedback from previous events that changes the coefficients or reset law calls for another transition model.

## Real time-domain classification

The fixed evaluation used the UCI Spoken Arabic Digit corpus with its 6,600 training utterances from 66 speakers and 2,200 test utterances from 22 different speakers. We standardized the 13 MFCC channels with training data, resampled utterances to 16 frames, and built 52 populations by assigning four positive margins to each of four successive time blocks and 13 coefficients. Each population's inputs are fixed nonlinear transforms of the MFCCs with equal mixture weights. The readout uses 19 off-knot deadlines per population. We fit one ridge classifier on unquantized exact CDF features, froze it, and varied the information transmitted across the interface. Packets contain one byte per stored probability. The payload calculation excludes transport headers and shared model constants. The deliberately simple frontend permits an isolated test of transmission error. [UCI dataset, Bedda and Hammami](https://archive.ics.uci.edu/dataset/195/spoken%2Barabic%2Bdigit) · [Official split and utterance order](https://www.archive.ics.uci.edu/ml/machine-learning-databases/00195/documentation.html)

| Transmission to the same classifier | Bytes per utterance | Correct / 2,200 | Decisions changed vs. exact features | Maximum held feature error |
|---|---:|---:|---:|---:|
| 19 exact queries in floating point | Precision dependent | 2,069 | 0 | 0 |
| 19 fixed queries, 8 bits each | 988 | 2,068 | 1 | .001961 |
| 3 log-time knots, 8 bits each | 156 | 1,970 | 195 | .080270 |
| 5 log-time knots, 8 bits each | 260 | 2,073 | 23 | .024863 |
| 9 log-time knots, 8 bits each | 468 | 2,071 | 8 | .007696 |
| 17 log-time knots, 8 bits each | 884 | 2,070 | 2 | .003384 |

A ridge classifier fitted directly to the 208 resampled raw MFCC coordinates got 2,070 correct. Ridge on their 52 within-bin means got 2,042 correct. Accuracy changes by a few examples as compression reverses both correct and incorrect decisions. The 9-knot packet halves the payload relative to the 19 quantized queried probabilities and changes eight exact predictions. The numbers concern an engineered speech feature interface and ordinary held-out class labels. Whole multimodal model learning, learned HCSN dynamics and biological spike prediction are different tasks.

## Receiver-side guarantees for each spoken-digit decision

For two classes, subtract their trained readout vectors. Within each of the 52 populations the exact-minus-packet score difference before rounding is the expectation of a known signed combination of the 19 query CDFs and the N knot CDFs. The transmitted input design confines every initial margin to [.01,.56]. Partition that interval into 4,096 subintervals. Because each CDF decreases with margin, its left and right endpoint values enclose the entire function on that subinterval. For every signed coefficient use the low or high endpoint according to its sign. Taking the smallest lower bound and largest upper bound over all intervals bounds the expectation over any admissible mixture. For rounding at the knot channels, the remaining score error is bounded by half a quantization step times the one-norm of the coefficients of those knot values. Sum the resulting intervals for the 52 populations. The interval construction uses only the frozen training-set head, known kernel and margin range. Numerical endpoint evaluations use binary64; the analytic argument is continuous, and directed floating-point interval arithmetic was not used.

At prediction time add the relevant precomputed correction interval to the received score for the predicted class minus the score for each competitor. A strictly positive lower endpoint in every such comparison guarantees that the full-precision classifier reaches the same decision. This test uses the received packet and fixed head and requires neither the true label nor the original input. For nine 8-bit knots the test established equality for 1,542 of 2,200 utterances. The observed equalities were 2,192. For five knots the corresponding counts were 684 guaranteed and 2,177 observed. For 17 they were 1,629 guaranteed and 2,198 observed. The receiver's assurance concerns agreement with the exact classifier rather than agreement with the spoken label. Three knots provided no provable decisions with this bound. All held continuous-oracle score errors fell into the computed intervals.

## Reproducibility

The numerical scripts read only the files specified below. The spoken-digits archive has SHA-256 3c8c83404289c49631605421830872be337d92d887e61798385aacbe9423010d. The UCI data license is CC BY 4.0. No raw utterances are distributed here.

```sh
OPENBLAS_NUM_THREADS=1 python horizon_packet.py
OPENBLAS_NUM_THREADS=1 python speech.py /path/to/spoken_arabic_digit.zip
OPENBLAS_NUM_THREADS=1 python speech_bounds.py /path/to/spoken_arabic_digit.zip
```
