# Affine readout programming beyond the fixed 64-dimensional projection

## Abstract

A fixed, source-bound experiment on two existing ScaleNet checkpoints tested direct affine ridge programming, matched gradient descent on the same quadratic, and ordinary InfoNCE training in the same physical parameter family. The family contains 47,552 writable binary32 words: the 692-by-64 projection, three 16-by-64 heads, and three 64-dimensional centers. A selector compiler represents arbitrary three-view affine readouts using those existing tensors, removing the fixed-projection row-space restriction without adding layers.

All six direct systems, all fixed 128-step controls, and all eight native compiler invocations completed. All original model words were restored. Direct ridge reached lower quadratic loss than its 128-step controls in every view. Nevertheless, every optimization endpoint worsened the original TRAIN InfoNCE and failed the frozen DEV gate. This is evidence against this particular shared-teacher quadratic as an end-to-end repair objective. It is not an impossibility result for the parameter family.

The complete experiment used 39.889449794 CPU seconds and 57.128134411 seconds of observed wall time, reusing previously qualified pooled activations. It made no original encoder calls and drew no new samples. The existing held set had already been observed and is reported descriptively.

## 1. Fixed inputs and decision rules

The parents are the previously selected full and noprice checkpoints. Their original 30-tensor state has 1,047,612 binary32 words. Both use the same fixed 2,048 paired TRAIN identities. DEV has 1,000 rows in each view; the existing held evaluation has 1,000 image rows and 5,000 rows in each other view.

The experiment consumes the original, already qualified pooled vectors \(U_j\in\mathbb R^{2048\times692}\) and normalized embeddings \(E_j\in\mathbb R^{2048\times16}\). The earlier capture compared \(U_jP\), the original returned features, the old feature caches, and the original embeddings word by word. Its acquisition cost remains separate from this incremental study.

The candidate sequence was fixed: KEEP, COMPILED_ORIGINAL, RIDGE, AFFINE_GD_32, AFFINE_GD_128, PHYSICAL_INFONCE_32, PHYSICAL_INFONCE_128. All programs for each parent were built before that parent's new DEV or held evaluation. Source, targets, formulas, seeds, endpoints, and order for both parents were frozen before either parent's execution. No DEV or held outcome chose a target, stopping time, regularizer, or candidate.

The read-only gate requires strict improvement in the original six-direction mean Recall@10 and no decrease in mean reciprocal rank on DEV. A rejection restores the complete original state. No model was adopted in production.

[All scalar endpoints](endpoints.csv) and [source and execution identities](PUBLIC_EVIDENCE.json) accompany this record. Private evidence retains complete models, arrays, journals, and original input identities; this publication contains scalar results and hashes.

## 2. Representability and floating-point scope

Write the original pre-normalization readout as
\[
z_j(u)=W_j(P^\top u-c_j),\quad P\in\mathbb R^{692\times64},\quad W_j\in\mathbb R^{16\times64}.
\]
With fixed \(P\), each effective map is restricted by its row space. Allowing \(P,W_0,W_1,W_2,c_0,c_1,c_2\) to change represents any three affine maps \(z_j(u)=A_ju+a_j\), where \(A_j\in\mathbb R^{16\times692}\).

An explicit compiler places
\[
P'=[A_0^\top,A_1^\top,A_2^\top,0_{692\times16}],
\]
makes \(W'_j\) select block \(j\), and stores \(-a_j\) in the same block of \(c'_j\). All other center entries are zero. In real arithmetic the result is exactly \(A_ju+a_j\). No full-rank assumption or decomposition is needed; arbitrary affine bias remains possible even if \(A_j=0\).

The targets have \(3\cdot16\cdot693=33,264\) intrinsic coefficients. Their implementation edits 44,288 projection words, 3,072 head words, and 192 center words: 47,552 physical words. The remaining 1,000,060 words are protected.

The qualified native selector copies the declared binary32 map words, writes exact zero/one selectors, and reverses bias sign bits. This is an exact word-compilation property. It does not prove equivalence to an older floating-point factorization. All 64 projected lanes were retained and checked finite before the original head and normalization ran. KEEP preserves the complete original words independently.

## 3. Frozen shared-teacher quadratic

The common target is the unnormalized average of the three original normalized TRAIN embeddings,
\[
T=(E_0+E_1+E_2)/3.
\]
It includes each view's own embedding. There is no theorem that this teacher improves contrastive retrieval.

Let \(X_j=[U_j,\mathbf1]\). The original ideal affine coefficients and fixed target parameters are
\[
\Theta_{0,j}=\begin{bmatrix}PW_j^\top\\-c_jW_j^\top\end{bmatrix},\quad
s_j=\frac{\lVert X_j\Theta_{0,j}\rVert_F}{\lVert T\rVert_F},\quad
Y_j=s_jT,\quad G_j=X_j^\top X_j/n,\quad
\lambda_j=\operatorname{tr}(G_j)/693,\quad n=2048.
\]
The implementation uses declared binary64 arithmetic. Nonfinite or zero required norms cause refusal. No adaptive epsilon, alternative teacher, or parameter sweep is used.

The objective is
\[
J_j(\Theta)=\frac1n\lVert X_j\Theta-Y_j\rVert_F^2+
\lambda_j\lVert\Theta-\Theta_{0,j}\rVert_F^2.
\]
For the real problem, positive \(\lambda_j\) makes the Hessian positive definite. Its unique global minimizer satisfies
\[
(G_j+\lambda_jI)\Delta_j=\frac1nX_j^\top(Y_j-X_j\Theta_{0,j}),\qquad
\Theta_j=\Theta_{0,j}+\Delta_j.
\]
Each view executes one binary64 linear solve. The coefficients are saved, quantized once to binary32, compiled, and evaluated in the original Torch model. Measured normal-equation residuals are numerical diagnostics, not exact KKT or global binary32 optimality certificates.

### Matched quadratic gradient control

Starting at \(\Delta=0\), the control reuses the same \(G,C,\lambda\) and performs exactly 128 updates:
\[
\Delta_{k+1}=\Delta_k-\frac{(G+\lambda I)\Delta_k-C}{\operatorname{tr}(G)+\lambda}.
\]
This is real gradient descent with step \(1/[2(\operatorname{tr}G+\lambda)]\), justified by \(\lambda_{\max}(G)\le\operatorname{tr}G\). The rounded implementation is not an outward eigenvalue certificate.

All 129 losses per view and the 32/128 coefficient snapshots are retained. Direct solving and this control differ in numerical method while sharing the objective, anchor, and affine domain. They do not optimize the original InfoNCE objective.

### Physical InfoNCE control

The second control trains the original projection, centers, and three heads in their original physical coordinates, explicitly adding projection and center buffers as gradient leaves. All other 25 tensors remain protected. It uses unchanged original cached/objective/chunk bodies, AdamW learning rate 0.002, betas (0.9,0.999), epsilon \(10^{-8}\), weight decay 0.01, clipping norm 1, and foreach disabled. Each parent uses seed 0, paired batch 24, microbatch 8, and exactly 128 updates.

This is a same-data, same-physical-family comparator. Its nonconvex InfoNCE objective and parameter coordinates differ from the affine quadratic. One negative 128-step trajectory cannot certify the best achievable InfoNCE in this family. The study does not change seeds or extend trajectories after evaluation.

## 4. Complete actual endpoint results

These are original-source metrics. Recall@10 and MRR are proportions. KEEP DEV/held values reuse the qualified original evaluation; its full TRAIN objective was measured once here. Every new endpoint is retained.

| Parent | Program | TRAIN InfoNCE | DEV R@10 | DEV MRR | Existing held R@10 | Existing held MRR | Frozen DEV gate |
|---|---|---:|---:|---:|---:|---:|---|
| full | KEEP | 7.348620415 | 0.029500000 | 0.017454013 | 0.020266667 | 0.011846588 | reference |
| full | COMPILED_ORIGINAL | 7.348619461 | 0.029500000 | 0.017454071 | 0.020266667 | 0.011846616 | reject |
| full | RIDGE | 7.442397118 | 0.022500000 | 0.014134407 | 0.019133333 | 0.011225353 | reject |
| full | AFFINE_GD_32 | 7.466991425 | 0.024166667 | 0.014868488 | 0.020033333 | 0.011339749 | reject |
| full | AFFINE_GD_128 | 7.458732128 | 0.023166667 | 0.014185537 | 0.019800000 | 0.011034912 | reject |
| full | PHYSICAL_INFONCE_32 | 7.501242638 | 0.017833333 | 0.012300352 | 0.014533333 | 0.009380133 | reject |
| full | PHYSICAL_INFONCE_128 | 7.397113800 | 0.020833333 | 0.013021538 | 0.015166667 | 0.009966150 | reject |
| noprice | KEEP | 7.367627144 | 0.030166667 | 0.018020946 | 0.020966667 | 0.012268292 | reference |
| noprice | COMPILED_ORIGINAL | 7.367627144 | 0.030166667 | 0.018020954 | 0.020966667 | 0.012268148 | reject |
| noprice | RIDGE | 7.449012756 | 0.026500000 | 0.015697255 | 0.019266667 | 0.011297321 | reject |
| noprice | AFFINE_GD_32 | 7.465646267 | 0.025666667 | 0.015155989 | 0.018633333 | 0.012039866 | reject |
| noprice | AFFINE_GD_128 | 7.460482597 | 0.025000000 | 0.015504823 | 0.019666667 | 0.011850496 | reject |
| noprice | PHYSICAL_INFONCE_32 | 7.401460648 | 0.021833333 | 0.013775237 | 0.017766667 | 0.010653733 | reject |
| noprice | PHYSICAL_INFONCE_128 | 7.369925499 | 0.027000000 | 0.015389703 | 0.020300000 | 0.012025439 | reject |

There are ten optimization endpoints and two factorization controls. All ten optimization endpoints have higher TRAIN InfoNCE than their KEEP and fail DEV. Both COMPILED_ORIGINAL controls preserve Recall@10 but have small MRR changes. For full, TRAIN InfoNCE also changes by one binary32 spacing. These observations reinforce the distinction between real affine identity and actual floating-point execution.

Direct ridge has lower loss than its matched GD endpoints in all six quadratics. Full view 0 moves from 43,865.158931 at the anchor to 14,614.432811 at GD32, 14,306.104809 at GD128, and 14,186.504304 for the direct solve. Noprice view 0 gives 77,572.914938, 17,655.075472, 17,157.739884, and 16,956.369205 respectively. The six measured normal-equation residual norms range from approximately \(6.86\times10^{-14}\) to \(2.82\times10^{-13}\).

[Quadratic endpoints](quadratic_endpoints.csv) and [all six complete curves](complete_quadratic_curves.json) retain these comparisons. Expanded losses and direct residual losses are separately computed floating-point diagnostics, not exact certificates.

The failure cannot be explained solely by stopping the matched quadratic solver early: solving this surrogate more accurately did not improve the source objective or DEV retrieval. Teacher averaging, self-distillation, scale allocation, and normalization remain possible mechanisms. This experiment does not isolate which is responsible.

## 5. Execution and cost

Complete-owner cost was 39.889449794 CPU seconds and 57.128134411 seconds of wall time. The final resource gate includes the completed child tree and owner lifetime and verifies that the protocol is unchanged.

Measured work includes:

- Six direct solves, 768 affine GD updates, and 256 physical optimizer updates.
- Eight native compiler calls with complete emitted-word checks.
- 4,584 training projection calls and 4,584 training readout calls over 36,672 rows.
- 7,608 evaluation projection calls and 7,608 evaluation head calls over 241,728 rows.
- 36 six-direction evaluations, 216 rank calls, 2,784 rank chunks, 483,456 queries, and 1,213,989,888 similarity entries.
- Fourteen original full-TRAIN InfoNCE evaluations.
- Zero original encoder calls, zero new samples, and zero entropy draws.

Generation CPU cost was 1.131090302 seconds for full and 0.833506771 seconds for noprice. These include both direct and matched GD work; they are not direct-only timings. Physical-training helper CPU cost was 4.272103668 and 2.694860233 seconds, respectively; these are helper body scopes, not whole-study cost.

The reused U692 acquisition cost 168.087931 CPU seconds and 118.918109932 wall seconds, with 1,268 encoder calls over 40,288 rows. Cache reuse does not erase this first-use cost. Reported device event spans are not claimed to measure active GPU kernel time.

## 6. Restoration and evidence

Both parents restored every original tensor word, parameter/buffer identity, gradient slot, requires-grad flag, training mode, feature method, selected namespace, temporary hook, and RNG state. Final validation rechecked 20,672,000 normalized input words and 320,000 mask bytes per parent. Original disk inputs were unchanged.

Each candidate has a complete 30-tensor snapshot and binding receipt. Each projection/readout retains arrays, row/index order, source identity, and costs. Private evidence retains all six binary64 systems, coefficients, complete loss curves, native inputs/outputs, physical steps 0/32/128, and raw evaluations. The unchanged cached function emitted a tensor-to-scalar UserWarning; no execution error occurred and the warning is preserved.

Scientific RESULT SHA256:
6001c3734a6ad43bb461da5c0e49a14a4a7f4895434ac1a171357378b4c35cbe

Outer receipt SHA256:
6f7ac462bed650108c843ba20d620bb1fa791a62120770f6aee1d29d15ccc4a9

Frozen protocol SHA256:
1a11f792bf7a307d497794e92254e32668e85963b12543cd2735b12494c6203b

## 7. Interpretation and limits

The existing model layout can receive arbitrary three-view affine targets without new layers, and both direct and gradient controls can execute with full accounting and restoration. The substantive negative result is that this fixed shared-teacher ridge repair fails the original objective and DEV gate even after removing the fixed-projection restriction.

This does not prove that the restriction caused earlier failures, that direct editing generally fails, that all 47,552-word repairs fail, or that a different gradient configuration would fail. One seed and 128 updates characterize only the frozen comparator.

The held set is not independent confirmation. No claim about fresh data, global Hepta Neuron NDU, live trading, or market profit follows from these retrieval metrics. Future candidate generation must state its own objective and numerical contract, preserve these failed endpoints, and validate actual model behavior rather than relabeling lower surrogate loss as quality improvement.

