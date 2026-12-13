# Blinded output-row proposals

Run `python -B solve.py INPUT_DIR OUTPUT_DIR` with NumPy installed and all 21 .npz files in the input directory. The script writes one decisions.json with absolute edits in the original parameterization. Row numbers are zero-based. The method uses the batch jointly, including other models as possible references. It has no images, generated inputs, labels, gradient information or evaluation feedback.

## Diagnosis

For hidden row i, divide its input weights by their Euclidean norm s_i and multiply the corresponding output column by s_i. Call the normalized input matrix H and the rescaled output matrix V. Center V by subtracting the mean of its ten rows. For each output, use its centered row times H as a signature. Hidden permutations and positive channel rescalings cancel in this product. Subtracting the mean removes the common output component. The signature summarizes learned directions in a common coordinate system. It omits ReLU gates and cannot specify the model's behavior on its own.

To find related models, average the best cosine match for each hidden row in both directions between two models. Join pairs scoring above 0.70 and take connected components. The batch separates into three groups of three and three groups of four. Within each group, match every pair's output signatures by maximizing total cosine similarity over one-to-one assignments. Assume the model with the greatest summed agreement is healthy. Abstain on that model. For each other model, select its weakest match to that reference if the cosine is below 0.80 and the next weakest exceeds it by more than 0.10.

The 15 selected matches range from 0.436 to 0.746. All their second-weakest matches are at least 0.848. Several selected rows have short signatures, but raw row norms and bias ranks alone give inconsistent evidence. These thresholds and the grouping hypothesis reflect inspection of this particular batch.

## Predictions

Each first column lists a model predicted healthy and left untouched. The next columns give each suspected model and its row. The last column gives the bias increase for those edits.

| Reference | Model and row | Model and row | Model and row | Bias increase |
|---|---|---|---|---:|
| 48cba480f6ea0cd7 | 2568fe7b08696134 · 1 | 33b65c92de5fbdae · 0 | — | 2.65 |
| d0db628ffde1f6e5 | 06f3ae2e008fafb8 · 7 | f27ff872920bb2c5 · 3 | — | 2.65 |
| 73b45c5b774a2518 | 8bf5881c563ec30e · 9 | 9b555ff2d3965886 · 1 | — | 2.65 |
| 19c312ec550a3788 | 6c9b82599926798d · 6 | a2cd488d320d13fd · 3 | f86d2bbc252d7c56 · 0 | 2.20 |
| 46f48493a956f118 | 5c5d603d5d72ff5d · 1 | b1b38c9124188064 · 2 | e82a36035a8197a7 · 9 | 2.20 |
| 639014411ed47020 | 0efe86d5af5f2580 · 9 | 95bf0acb1c1b9b3e · 6 | 96933de7a0bb00d3 · 1 | 2.20 |

## Edit and uncertainty

Let e be the matched reference signature minus the recipient signature. Choose a hidden-coordinate vector d minimizing the squared norm of d times H minus e, plus 0.5 times the squared norm of d. Constrain d and d times H each to sum to zero. This limits changes in the shared directions of the coefficients. Apply 18% of d, capped at 12% of the recipient's centered, rescaled row norm. Divide each component by its s_i before adding it to the original output row. No other output row or hidden weight changes.

Under pure class-prior shift and calibrated logits, a reduction to 2% would suggest an additive correction of log(50), about 3.91. Neither assumption is reliable here. To limit how often the edited class might displace competitors, I chose smaller offsets of 2.20 or 2.65. The latter applies to groups with reference mean signature norm above 5.5, an observed gap between the two weight scales. This use of signature magnitude as a scale proxy is heuristic.

Confidence is higher in identifying unusual rows than in choosing the edit size. Some classes may share features with close rivals, and the central model could itself be atypical. Neither the direction constraints nor the size cap guarantees a bound on recall loss. Balanced accuracy and the two-percentage-point recall criterion remain unverified.
