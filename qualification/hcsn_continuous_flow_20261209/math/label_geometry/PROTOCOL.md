# Different class states · prospective mechanism probe
Use all four dictionaries and same fit/validation/regression as label_boundary, no test tuning. This is a follow-up after its summary.
Every sample's physical state for class j is .03+.001*round(100 exp(-6D_j)), D_j mean squared distance between 16 normalized coordinates and fit-class centroid. Exclude that sample from its own centroid in fit only. No validation or public labels used to generate states.
For each dictionary compare the saved label_boundary logistic model and four new fits:
1. DYNAMIC: individualized x_j, all other FY settings identical.
2. STATIC: same gains and constraints, with B(v,x) held constant at v=.5 during both fitting and deployment, making it ordinary logistic with a constrained pair of extra features.
3. FREE: same midpoint pair of columns without sign or gain constraints, penalty unchanged. This is a stronger static-feature control.
4. DIRECT: target logit code ±1, actual x_j, triangle QP same as label_boundary.
Record true rankings and fixed-affine and midpoint counterfactuals, paired wins, errors, argmax changes, projected stationarity and physical root checks. Brier uses raw independent class roots. No model selection. Recompute all prior reference scores from frozen arrays. No full encoder training claim.
