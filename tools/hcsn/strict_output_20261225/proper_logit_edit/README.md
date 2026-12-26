# Proper-logit robust editing

This stage moves the edit objective into the same logit/probability model used for classification. It minimizes worst-case cross-entropy over the **same paired interval probability target sets** as the earlier editors, plus a positive ridge penalty, while preserving the same protected anchor logits.

`PROOF_ZH.md` derives strong convexity, the entropy dual, explicit conditional weight solution, analytic Newton derivatives, target-ascent step size and a computable primal/dual gap. It also proves that no globally differentiable probability correction can fix the entire closed simplex. `NUMERICS_ZH.md` records and resolves the actual sub-ulp Newton loss-difference failure found before the SHD panel.

The solver uses fixed features and analytic derivatives, without reverse-mode autograd. The conditional update has a closed form; the coupled target/logit problem remains iterative. Dense Newton is explicitly limited to 2048 retained coefficients. This is a readout-layer experiment, not full-model BP replacement.

## Frozen 12-condition SHD panel

The protocol selects the smallest registered seed (151), one-shot case for each of the three speakers, protected and unprotected, physical12 and direct12. All **36 edits** completed and every baseline query/retention hit count reproduced phase1. Every new solution met the declared relative primal/dual gap **1e-8**; the largest was **9.67e-9**. No budget cap, solver failure or wall overshoot occurred. The full panel took **8.576333 s** on CPU4 with one thread per numerical backend.

| Method with fixed T=1 decoder | Query correct / 11,112 | Query NLL | Query Brier | Retention correct / 15,344 | Retention NLL | Retention Brier | Factor + edit time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Target-only linear edit | 8,871 | 2.577381 | 0.896866 | 8,898 | 2.660351 | 0.908652 | 0.589853 s |
| Strict-output linear edit | 8,817 | 2.599374 | 0.900156 | 8,865 | 2.672438 | 0.910364 | 2.780414 s |
| Proper-logit robust edit | 8,968 | 2.161970 | 0.804910 | 8,441 | 2.466251 | 0.874320 | 2.787188 s |

These are repeated exposures from the frozen conditions. The proper-logit query and retention NLL/Brier improve in **12/12 pairs** against each baseline. Query top1 improves in 8 pairs, ties in 1 and declines in 3. Retention top1 improves in only 4/12 pairs against target-only and declines in 8; its aggregate correct count falls by **457**. The method therefore fixes the objective/decoder mismatch and improves proper scoring losses in this panel, while leaving a measurable retention-accuracy tradeoff.

The recorded factor-plus-edit cost is approximately **4.73 times** target-only and **1.002 times** strict-output. There is no training-speed advantage over the cheaper baseline in this measurement. The three algorithms optimize different objectives; equal FLOP counts or equivalent regularization semantics are not claimed. Factors are reused across the two declared interval levels. Shared cache loading/protection, all evaluation costs and full wall time are separately included in the full result.

Protected anchor probability drift is at most **2.78e-16** for proper-logit, with logit drift at most **2.56e-15**. This finite-anchor protection does not freeze every retention example outside the protected feature span. Valid output probabilities also do not imply higher top1 accuracy. All twelve conditions, including every decrease, remain in `SUMMARY.json` and the full result.

## Reproduction and evidence

Use the exact cache SHA256 `11d2881fcade00b5e11876a920f1fb42d50bcf9d67d733d549ee20dc8a06f052` and the immutable editor dependencies restored by the parent `prepare_dependencies.py`. The frozen protocol SHA256 is `fb2ce537fd31638215b906f86242dacf31da3a7a7a64b57b1cb6d59da3ee13f0`. `PRE_RUN.json` binds the executable source and checks before the real panel.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  python3 tools/hcsn/strict_output_20261225/proper_logit_edit/check.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  python3 tools/hcsn/strict_output_20261225/proper_logit_edit/check_stable.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 taskset -c 4 \
  python3 tools/hcsn/strict_output_20261225/proper_logit_edit/replay.py \
  --cache /path/to/price-targets.pt \
  --baseline-root /path/to/fixed/baseline/tools/hcsn \
  --out /tmp/hcsn-proper-logit-fresh
python3 tools/hcsn/strict_output_20261225/proper_logit_edit/summarize.py \
  --result /tmp/hcsn-proper-logit-fresh/result.json --output /tmp/hcsn-proper-summary.json
```

NumPy, SciPy, PyTorch, threadpoolctl and mpmath are required for all checks; the solver itself uses only NumPy/SciPy. Main may lack the deleted paired-renewal dependency; do not silently use a replacement. Output directories must be fresh. The published full run records every consumed operation and retains the best completed feasible edit on numerical or budget failure.

## Remaining concrete questions

The current dense Hessian scales with retained support rank times class count. Larger-support panels need a matrix-free Hessian-vector implementation and measured memory/time behavior. The retention top1 loss also needs a separately specified preservation objective or protection contract; it cannot be erased by citing lower NLL. Encoder learning, multimodal quality, HIA numerical execution and production adoption remain separate work.
