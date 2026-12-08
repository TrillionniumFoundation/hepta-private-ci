# Periodic FIFO rebasing: arithmetic proof and long-horizon qualification

## 1. What was found, and which implementation it affects

The complete refractory FIFO can be retained while its two required linear observations are updated in constant work per tick. In exact arithmetic this is an identity. In floating point, the exponential observation has an unstable homogeneous error mode unless its accumulation is periodically restarted from the actual FIFO.

The existing Torch `neuron_fast.py` already implements that restart, for **both** age mass and the exponential observation, once per complete FIFO rotation. The unchanged source snapshot is [neuron_rebased.py](neuron_rebased.py); source hashes and repository provenance are in [SOURCE_PROVENANCE.json](SOURCE_PROVENANCE.json). This audit independently proves and qualifies an existing protection. It does not claim to have discovered or fixed an unrebased production training implementation.

A newly written NumPy hysteresis experiment initially omitted this protection. Its exact first failing source is retained as [FAILED_HYSTERESIS_CACHE_SOURCE.py](FAILED_HYSTERESIS_CACHE_SOURCE.py), SHA256 `ca6fd3b1399d0bd43fc21bcd56d15e95e31521c465ab518e6d0eee5241a6592e`. Re-execution reproduced the same failure; [REPRODUCED_FAILURE.json](REPRODUCED_FAILURE.json) records the cache and complete FIFO. The successful hysteresis results instead use direct complete-FIFO observations at every tick. A separate NumPy candidate, [numpy_rebased.py](numpy_rebased.py), adds periodic rebasing and is compared with that direct reference below.

The failure is material even though age mass stays accurate: at physical time 85.3875, the unrebased exponential cache was −297.3137820070998 while the direct FIFO value was 0.06869083938321643. The corrupted Risk observation drove a sigmoid evaluation to overflow. This is the first observed overflow, not the first onset of numerical error, and the corrupted observation had already affected the preceding feedback trajectory.

## 2. Exact identities, including FIFO order

Let the refractory delay be \(\tau=m\Delta\), discount \(r>0\), and let \(q_j\), \(0\leq j<m\), denote the current FIFO in increasing remaining-time order. The next release is \(q_0\); a newly fired mass \(h\) enters the last position. Define

\[
 w_j=e^{-r(j+1/2)\Delta},\quad a=e^{r\Delta},\qquad
 M=\sum_{j=0}^{m-1}q_j,\quad W=\sum_{j=0}^{m-1}w_jq_j.
\]

After the update \(q_j^+=q_{j+1}\) for \(j<m-1\), \(q_{m-1}^+=h\), one has exactly

\[
 M^+=M-q_0+h,\qquad
 W^+=a(W-w_0q_0)+w_{m-1}h. \tag{1}
\]

This follows from \(aw_j=w_{j-1}\) for \(j\geq1\). The complete FIFO is still necessary to supply the correctly delayed release. Two cached observations do not close the law or replace that delay line.

At every \(m\)-th tick, the ring pointer is again zero. Recomputing both sums from the stored FIFO in its native order is then valid. At other pointers, the array must first be rotated into increasing remaining-time order. The pinned Torch implementation rebases only at the zero pointer; its final diagnostic explicitly rotates an incomplete last block.

If an unrebased calculation has a pure exponential-cache error \(e_n\) and no new rounding error, (1) propagates it as \(e_{n+1}=ae_n\). Thus \(e_n=e^{rn\Delta}e_0\). At \(r=.5\), amplification over 85 time units is approximately \(e^{42.5}\), despite the bounded physical FIFO observation. After rebasing every \(m\) steps, the ideal amplification between resets is at most \(a^m=e^{r\tau}\), equal to approximately 1.051271 for \(r=.5,\tau=.1\).

## 3. Floating-point bound that includes rounded exponential coefficients

The preceding exact-exponential identity is insufficient by itself for a floating-point proof: the stored coefficients \(\widehat a,\widehat w_j\) need not satisfy it exactly. The following bound includes this coefficient defect, as well as arithmetic roundoff.

Assume standard rounded elementary arithmetic with unit roundoff \(u\), no overflow or underflow in the relevant operations, and \(ku<1\) for every \(\gamma_k=ku/(1-ku)\) used below. The proof applies componentwise to each neuron and batch member. It compares the observer with the exact linear observation of **the same stored FIFO**, not a separate trajectory that would have arisen under different feedback.

Suppose each stored FIFO is nonnegative and its total mass is at most a fixed \(M_*\). Set

\[
 w_* =\max_j|\widehat w_j|,\quad
 d_* =\max_{1\leq j<m}|\widehat a\widehat w_j-\widehat w_{j-1}|,
 \quad W_n^*=\sum_j\widehat w_jq_{n,j}.
\]

All products in the definition of \(d_*\) are understood as real products of the stored coefficient values; when \(m=1\), its empty maximum is defined to be zero. Let \(\widetilde W_n\) be the cache and \(e_n=\widetilde W_n-W_n^*\). The implemented update has the exact error decomposition

\[
 e_{n+1}=\widehat a e_n+
 \sum_{j=1}^{m-1}(\widehat a\widehat w_j-\widehat w_{j-1})q_{n,j}
 +\xi_{n+1}. \tag{2}
\]

Here \(\xi\) is arithmetic roundoff in the at most five elementary operations of the weighted update. The usual product/sum error expansion, bounding each input contribution by its absolute value, gives

\[
 |\xi_{n+1}|\leq\gamma_5\left(
 |\widehat a|\,|\widetilde W_n|+
 |\widehat a\widehat w_0q_{n,0}|+
 |\widehat w_{m-1}h_n|\right).
\]

The same bound remains conservative when an implementation uses fewer roundings through a fused operation. As \(|W_n^*|\leq w_*M_*\), each release and birth is at most \(M_*\), and the nonnegative old FIFO has total mass at most \(M_*\), equation (2) implies

\[
 |e_{n+1}|\leq A|e_n|+\eta M_*,\quad
 A=|\widehat a|(1+\gamma_5),\quad
 \eta=d_*+\gamma_5(2|\widehat a|+1)w_*. \tag{3}
\]

An ordinary finite dot product used at a rebase has error at most

\[
 E_0=\gamma_{2m}w_*M_*, \tag{4}
\]

which is a conservative bound for the products and a sequential or pairwise reduction. Therefore after \(0\leq\ell\leq m\) recursive updates since the most recent rebase,

\[
 |e_{n+\ell}|\leq A^\ell E_0+
 \eta M_*\sum_{k=0}^{\ell-1}A^k
 =A^\ell E_0+\eta M_*\frac{A^\ell-1}{A-1}. \tag{5}
\]

The final expression has its continuous geometric-sum interpretation if \(A=1\). This bound depends on a single block length \(m\), the coefficient errors and the bound on stored FIFO mass. It does **not** grow with the number of elapsed rebase blocks. The floating-point amplification is \(A^m\), approximately \(e^{r\tau}\) with additional rounding factors; it should not be described as exactly \(e^{r\tau}\).

For the mass cache, with \(M_n^*=\sum_jq_{n,j}\), two rounded operations give

\[
 |e^M_{n+1}|\leq(1+\gamma_2)|e^M_n|+3\gamma_2 M_*.
\]

Its rebase error is at most \(\gamma_{m-1}M_*\); the same geometric-sum argument bounds every subsequent block uniformly in the number of blocks. Thus rebasing both quantities is justified even though only the weighted observation exhibits the strong \(e^{rt}\) mode.

The assumption on stored FIFO mass is a local arithmetic condition. In exact arithmetic, the conservative positive FV/FIFO scheme supplies \(M_*\leq1\). In floating point, mass diagnostics provide evidence for a slightly enlarged bound in a particular run. Formula (5) does not prove uniform long-time accuracy of the nonlinear feedback trajectory: feedback can amplify any persistent local perturbation for separate dynamical reasons. Nor is it uniform as \(m\to\infty\) at fixed precision; the reduction error grows with \(m u\).

## 4. Computational work and exact differentiation

Each ordinary update uses constant work for \(M,W\). A rebase costs \(O(m)\) once every \(m\) steps, giving amortized \(O(1)\) work per tick for these two observations. The algorithm still stores the full length-\(m\) FIFO and advances the active FV array. This does not establish an overall training-speed advantage over another network architecture.

The rebase decision depends only on the integer clock, not on a trainable value or input amplitude. In real arithmetic, equations (1) and the dot-product rebases are identical functions of all births and network parameters, with \(a,w_j\) generated from the same \(r,\Delta\) as in §2. The identity also differentiates with respect to a shared physical coefficient when those exponential relations remain enforced; it would not hold if \(a\) and every \(w_j\) were instead treated as independent trainable coefficients. The present qualification fixes the physical coefficients and varies the 166 neural parameters and input amplitudes. Consequently the two forms have identical derivatives on every fixed finite sequence. The pinned code keeps every FIFO tensor attached to autograd, replaces Python-list entries without modifying tensor storage in place, and does not detach at a rebase. The claim is exact functional equivalence and finite-horizon differentiability; it is not an assertion that floating-point autodiff computes derivatives of rounding discontinuities.

## 5. Qualification layers and observed errors

All numerical results below retain the complete FIFO and compare against it. Each layer tests a different claim and should keep that scope when cited.

### 5.1 Isolated observer arithmetic: FP32 and FP64

[qualify_numpy_rebase.py](qualify_numpy_rebase.py) uses prescribed positive bounded births in eight channels. The reference re-evaluates the full FIFO in FP64 at **every tick**, including a partially rotated ring. It runs one million ticks at \(m=8\) in each precision, plus 100,000 ticks each at \(m=32,128\). These are 2.4 million total observer updates, not a claim of a million-tick trained network. Raw results, thresholds crossed by the unrebased negative control, and runtime are in [NUMPY_REBASE_RESULTS.json](NUMPY_REBASE_RESULTS.json).

| Precision | Age bins | Ticks | Maximum weighted error before rebase |
|---|---:|---:|---:|
| FP64 | 8 | 1,000,000 | \(6.94\times10^{-17}\) |
| FP64 | 32 | 100,000 | \(2.50\times10^{-16}\) |
| FP64 | 128 | 100,000 | \(3.89\times10^{-16}\) |
| FP32 | 8 | 1,000,000 | \(3.23\times10^{-8}\) |
| FP32 | 32 | 100,000 | \(1.51\times10^{-7}\) |
| FP32 | 128 | 100,000 | \(5.12\times10^{-7}\) |

The largest mass-cache discrepancy was \(1.95\times10^{-16}\) in FP64 and \(1.05\times10^{-7}\) in FP32. The reference uses unrounded FP64 exponential weights; the proof in §3 first bounds error against stored coefficients. Their difference is additionally bounded by \(M_*\max_j|w_j-\widehat w_j|\).

For the canonical \(m=8\) unrebased negative control, exponential-observer error first exceeded 1 at physical time 72.8 in FP64 and 33.375 in FP32. Its error first exceeded 1000 at times 86.6125 and 47.1875, respectively. All threshold states are retained rather than suppressing this failed control.

### 5.2 Actual nonlinear scalar FV/B3/FIFO: one million ticks

[qualify_million_neuron.py](qualify_million_neuron.py) advances the actual scalar feedback law with canonical \(h=.05,\Delta=.0125,m=8\), gains \(g_C=.7,g_R=14.5\), fixed bias −4.65 and initial boundary −.4. It compares direct complete-FIFO observations with periodic rebasing for **one million ticks**, physical horizon 12,500, in FP64. Both retain permanent upper escape. It builds no autograd graph.

[MILLION_NEURON_RESULTS.json](MILLION_NEURON_RESULTS.json) records a maximum difference over stored state/observation samples of \(1.82\times10^{-10}\), and a final active-array maximum difference of \(3.52\times10^{-15}\). Samples were stored every 1000 ticks; the first figure is not asserted to be the maximum over every intervening tick. Mass diagnostics were evaluated throughout and stayed below \(4.66\times10^{-12}\), with nonnegative probabilities. Final escaped mass was \(5.48\times10^{-7}\). Complete final arrays and sampled traces are retained in the two `MILLION_NEURON_*.npz` files.

This is a qualified long nonlinear trajectory under one constant drive. It does not establish arbitrary-input accuracy, nonlinear stability of every branch, or long-horizon task performance.

### 5.3 Existing Torch network: cloud qualification

[qualify_torch_rebase.py](qualify_torch_rebase.py) qualifies the unchanged existing Torch implementation against the original complete-age source. It checks FP64/FP32, `qvi`/`frozen`, both complete and incomplete FIFO rotations, all seven parameter arrays and input gradients; a separate FP64 check uses all 166 parameter coordinates plus four input directions. Long forward runs use all eight neurons for 16,000 ticks in each precision, without a large autograd graph.

The qualification completed on Kaggle CPU and was collected with source and artifact verification. The publishable [CLOUD_EXECUTION_SUMMARY.json](CLOUD_EXECUTION_SUMMARY.json) retains the verified terminal state, source and artifact hashes, CPU execution details and successful stage status; account identities, private notebook identifiers and host paths are omitted. Original plan and collection receipts are retained privately and excluded from the publication manifest. The complete artifact SHA256 is `fe688e01490ef05b40ecb324c8105fb9978ff77fca242f7948cade2e7af4afc1`. All returned source snapshots matched their local pinned bytes. [TORCH_REBASE_RESULTS.json](TORCH_REBASE_RESULTS.json) and the [raw stage log](qualify_torch_rebase.py.log) retain the actual outcome, using Torch 2.11.0+cpu and Python 3.13.18. The qualification computation took 77.62 seconds; this is validation cost, not a training-time comparison.

All eight finite-horizon parity cases passed. The maximum gradient discrepancy across the seven parameter arrays and inputs was \(1.39\times10^{-17}\) in FP64 and \(1.49\times10^{-8}\) in FP32. The all-coordinate FP64 finite-difference check had maximum parameter error \(4.35\times10^{-11}\), and the four input directions had maximum error \(5.30\times10^{-11}\), with central-difference step \(10^{-5}\). The 166 coordinates include all 76 hidden/controller coordinates and 90 affine-readout coordinates; the complete and partial rotation lengths were 80 and 83 ticks.

For the full eight-neuron, 16,000-tick runs, the input was a fixed five-channel sinusoidal signal, seed 911, with physical horizon 200 and 2000 rebases:

| Quantity compared with direct full FIFO | FP64 | FP32 |
|---|---:|---:|
| Final boundary maximum difference | \(1.12\times10^{-16}\) | \(5.97\times10^{-8}\) |
| Feature maximum difference | \(4.45\times10^{-16}\) | \(3.58\times10^{-7}\) |
| Final active-array maximum difference | \(5.83\times10^{-16}\) | \(1.57\times10^{-7}\) |
| Cumulative event-count maximum difference | \(5.69\times10^{-13}\) | \(2.45\times10^{-4}\) |
| Largest pre-rebase weighted-cache discrepancy | \(1.12\times10^{-16}\) | \(5.22\times10^{-8}\) |
| Final true total-mass defect | \(1.56\times10^{-14}\) | \(6.44\times10^{-6}\) |

Final mass and weighted-cache discrepancies were zero at the completed rotation in both precisions. The larger FP32 accumulated event-count and mass errors are explicitly retained: rebasing controls observer accumulation, not every floating-point accumulation in the full solver. These are two precision-specific full-network trajectories, not a theorem for all long input sequences.

## 6. Practical conclusion and remaining limits

Periodic exact FIFO rebasing closes the exponential cache-accumulation defect while preserving the existing real-arithmetic forward map and its finite-horizon derivatives. The complete refractory distribution, active law, reset deposition and permanent escape remain part of the model. The result supports the existing fast observer implementation; it does not collapse the full law to two observations, prove nonlinear network stability, or establish a training or multimodal scaling advantage.
