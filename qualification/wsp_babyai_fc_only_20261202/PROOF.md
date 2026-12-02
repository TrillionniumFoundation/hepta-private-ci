# Fixed-epsilon counterfactual: proof and limits

This is the root-reviewed follow-up, authorized for one execution after source/Git freeze. The previous experiment has already completed and remains immutable.

The fc/32 tensors and actual dtype are held fixed. Switching only epsilon from eps_new=eps_old/1024 back to eps_old leaves every operation through fc unchanged. The existing absolute input-product bound therefore still applies to the same stored probe preFC values. Actual preFC and preLN must match the previous dtype-specific arrays word for word; this is an executable premise, not assumed from source identity alone.

For a fixed real fc vector u, let v be its centered variance and z=(u-mean(u))/sqrt(v+eps_new). The original fixed-epsilon normalized vector equals r*z, where

r = sqrt((v+eps_new)/(v+eps_old)), 0 < r <= 1.

Keeping gamma and beta unchanged gives normalized affine outputs gamma*z+beta and gamma*r*z+beta. ReLU is1-Lipschitz in each coordinate. For a final linear readout W, the ideal real logit perturbation is bounded by

|Delta logit_c| <= (1-r) sum_j |W_cj gamma_j z_j|.

If the old predicted class's margin over each competitor exceeds the sum of their two bounds, the real argmax is preserved at this fixed vector. This is not an actual Half/F32 rounding theorem; native outputs and caches must be measured. Returned rounded caches do not expose exact internal variance.

The variable r proves that the fixed-epsilon transform is generally not an exact global functional reparameterization. Nevertheless, on inputs whose variance is large compared with eps_old, the discrepancy may be small enough to preserve task behavior. Only a separately registered actual counterfactual can determine this for the disclosed trajectories.

The exponent is already fixed by the earlier range rule, not chosen using a new task score. Both dtype outcomes and all failure details must be reported. There is no hyperparameter search, no gradient update, no new independent environment set, and no access to final1024. A favorable outcome can support finite-corpus weight-only sufficiency, never a universal identity or production value-control guarantee.
