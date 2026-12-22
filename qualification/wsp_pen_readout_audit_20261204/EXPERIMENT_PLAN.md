# Frozen experiment plan — 2026-12-04

Source main: `494689d10dde0883f9140b9ed6c42f1c97833fac`.
Model SHA256: `2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74`.
UCI archive SHA256: `1e02bea023613c2b11c9492f6f34caf975420455934f3527d270cee9a1f03b64`.

This plan is fixed after reproducing the baseline and before evaluating any edit
on the official test set. The baseline and independent scalar replay have been
observed; no candidate test score has been observed. This is a new readout-only
experiment on a real committed HCSN PenDigits checkpoint, not a trading experiment
and not a replication of a general-purpose LLM weight-programming result.

1. Use the original 7,494 training and 3,498 test examples. Keep the original
   test set out of fitting, normalization, hyperparameter choice and stopping.
2. Make three stratified 80/20 splits inside training, using seeds 17, 29 and 43.
   The trained encoder had access to the original training set; the internal
   validation split is independent of new readout fitting, not of the original
   encoder. The original test set is the final generalization check.
3. Freeze the first 2,174 F32 model words (normalization, price table, input
   embedding, bias and both gains). Only the 480 readout weights and 10 intercepts
   are editable. Reevaluate serialized F32 candidates through the complete
   independently reproduced scalar forward, not just cached F64 features.
4. Candidate A: standardized-feature closed-form ridge to one-hot targets. Choose
   lambda from 10^(-12),...,10^(-1) using validation accuracy, breaking ties by
   validation MSE then larger lambda. Refit on all original training rows using
   the selected lambda. This uses labels and a linear solve, with no gradients.
5. Candidate B: L-BFGS optimization of exactly the same ridge objective and
   selected lambda, initialized from the original head; at most 1,000 iterations.
   Shared hyperparameter choice is explicitly reported; this isolates solver
   convergence and cost, not autonomous hyperparameter search quality.
6. Candidate C: conventional multiclass cross-entropy head fine-tuning with
   L-BFGS, at most 300 iterations, regularization 10^(-4),10^(-2),1. Choose on the
   same internal validation accuracy, breaking ties by cross-entropy then larger
   regularization. Refit on all original training rows with selected setting.
7. Negative control: fixed-seed random parameter perturbation with the same
   Frobenius norm as Candidate A's total raw head change, normalized jointly over
   its 490 parameters. No search for a favorable random edit.
8. Numerical control: replay the original F32 head using F64 accumulation on
   fixed F32 encoder features; this changes arithmetic only, not learned weights.
9. Report accuracy, MSE, corrected old errors, newly broken old successes,
   changed raw F32 words, head norms, full-forward cost, solve/optimization cost,
   paired bootstrap 95% intervals for accuracy delta (2,000 resamples, fixed
   seed), and McNemar exact two-sided p value. Also report results by class.
10. Candidate rankings are descriptive. No production checkpoint is overwritten,
    adopted or claimed repaired based on this benchmark alone. Head-only gradient
    fitting must not be described as full-network BP. Any modification prompted
    by candidate test results requires a separate fresh held-out dataset.
