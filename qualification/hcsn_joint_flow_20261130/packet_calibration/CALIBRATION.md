# How output calibration changes the direct-fit and gradient comparison

The direct one-hot ridge head fitted to five boundary-time features per group classified 2,073 of 2,200 held spoken digits correctly at eight bits. Its uncalibrated cross-entropy was 1.7103. Two epochs of joint gradient training improved uncalibrated cross-entropy to about .615 but classified fewer held utterances correctly. Ridge scores from a squared-error fit and logits fitted directly to cross-entropy have different natural scales. Multiplying each classifier's logits by a single positive constant resolves this scale freedom without changing any class prediction.

We selected every scale using only the original 6,600 development utterances. For all 18 gradient-trained models we fitted temperature on their training scores and applied it on the official speaker-disjoint test partition. The direct heads used the same in-sample fitting rule and an additional exact leave-one-utterance-out fitting rule. For each direct feature representation we fitted the same ridge weights to all 6,600 utterances. If $X_c$ is the centered feature design, its ridge hat matrix including the unpenalized intercept has diagonal $h_i=1/n+x_{ci}^\top(X_c^\top X_c+I)^{-1}x_{ci}$. A rank-one deletion gives the exact ridge prediction excluding utterance i,

$$
s_i^{(-i)}=y_i+(s_i-y_i)/(1-h_i).
$$

A single Cholesky factor supplies the weights and all leverages. Three explicit independent deletion refits per precision agreed within $1.60\times10^{-14}$ per class score. This leaves out an individual training utterance with the shared unsupervised MFCC normalization held fixed. Other utterances from the same speaker can appear in its training set. The official final partition consists of different speakers. No official-test scores enter temperature selection. [UCI source and split](https://www.archive.ics.uci.edu/ml/machine-learning-databases/00195/documentation.html)

For scores $s_i$ fit a positive inverse temperature $a$ by minimizing $\sum_i \log\sum_j e^{a s_{ij}}-a s_{iy_i}$. Its derivative is the sum over training cases of the softmax-weighted average score minus the true-class score, and its second derivative sums nonnegative softmax-weighted score variances. Bisection or a scalar safeguarded root gives the optimum on the preselected interval. All reported optima were interior. A positive scale preserves every deterministic prediction.

| Training procedure | Precision | Test CE after calibration | Test Brier | Correct / 2,200 |
|---|---|---:|---:|---|
| Direct ridge, leave-one-out scale | float64 | .19170 | .08803 | 2,071 |
| Direct ridge, leave-one-out scale | 2 bits | .28989 | .13076 | 2,016 |
| Direct ridge, leave-one-out scale | 8 bits | .19231 | .08834 | 2,073 |
| Joint float gradient, source scale | float64 | .20847 | .10709 | 2,035 / 2,042 / 2,052 |
| Float head-only gradient, source scale | float64 | .20133 | .10348 | 2,040 / 2,051 / 2,057 |
| Stochastic straight-through, source scale | 2 bits | .28585 | .14605 | 1,960 / 1,980 / 1,993 |
| Stochastic conditional gradient, source scale | 2 bits | .27786 | .14034 | 1,985 / 1,991 / 2,004 |
| Stochastic straight-through, source scale | 8 bits | .20858 | .10720 | 2,034 / 2,042 / 2,052 |
| Stochastic conditional gradient, source scale | 8 bits | .20861 | .10720 | 2,034 / 2,042 / 2,052 |

Gradient rows give three-seed mean losses and all three correct counts on the same fixed test set. The direct leave-one-out scales at float, two and eight bits were 15.0283, 14.2439 and 15.0197. Applying the *same in-sample* temperature rule used for the iterative classifiers gave direct held CE .19397, .29383 and .19460. The relative comparisons therefore persist with either direct calibration design. At two bits the conditional gradient improves CE relative to direct fitting, and the direct head retains more correct predictions and a smaller Brier score. At eight bits the calibrated direct fit improves both top-one and CE relative to the specified short gradient schedule. The comparison concerns these frozen input features, 52 trainable upstream gains in the joint alternatives, and two training epochs.

Direct feature extraction, all ridge leverages, weight fitting and leave-one-out scale fitting took .735 s, .549 s and .497 s at float, two and eight bits respectively in one local CPU run, excluding the common data parsing and final test scoring. The eight-bit conditional method took a median 1.708 s for its update and calibration when the shared 19-query initialization was already available. Including preparation of that initialization gives 3.876 s. The corresponding eight-bit straight-through totals were 1.624 s and 3.792 s. Direct-fit wall times include a separate feature extraction for each run. All figures concern this local problem; other optimizer budgets, feature choices, compute devices and tasks can change the comparison.

```sh
OPENBLAS_NUM_THREADS=1 python calibrate.py /path/to/horizon-extension /path/to/packet-fit /path/to/spoken_arabic_digit.zip
```
