# Same-regularization ablation on the original development panel

Generate the public-data program with `python3 -ISBO build.py ../subject_minimax/select350.py select354.py` and run it with NumPy and the original UCI data source accessible. It ignores kernel arguments. The cloud entry outputs select354.b64.

Keep F and R and all four fold assignments frozen. A is precisely the initial uniform-participant solution in the same solver as M. Both A and M use the same coefficient sqrt(0.01 × 0.1), no intercept penalty, two statistical exchanges and the same FP32 representation. A changes only the amount of ridge regularization from F in the mathematical objective. M changes the weighting of squared training losses relative to A. The evaluation retains M as an independently matched reference with the same model and decision digests as the prior experiment. Counting how often labels change distinguishes switching between wrong labels from a change in correctness.

The third slot records A. The per-column optimization diagnostics still refer to the whole trajectory from A to M, with the A field giving the objective at the rounded uniform solution. Runtime covers both A and M. The paired count identity for each class and test person is M−F = (A−F) + (M−A). This decomposition follows one path and does not identify a global causal effect. The public panel has already been analyzed. No additional model may be selected for deployment on this evidence.

Public data are from Barshan and Altun, [UCI Daily and Sports Activities](https://doi.org/10.24432/C5C59F), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Projection, normalization, grouping and model fitting are specified in the adjacent subject_minimax protocol.
