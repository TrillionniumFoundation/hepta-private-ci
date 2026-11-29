# Symmetric score-moment edit on the frozen HCSN heads

## Frozen comparison (exploratory reuse)

Parent study `0aaf0136d4f126474a3b3bdf5f3320ebdb909179`, seeds 137, 311, 557, unchanged 72 original labels, three archive SHA-256 identities and member hashes as pinned by the parent. Use the train/dev bundle for fitting. Select and hash all float32 heads before opening the held bundle in a separate command. Results are exploratory because this split has a public research history.

## Writer and controls

Work in the positive square-root coordinates of the parent metric WWᵀ. Normalize training and text rows at the parent. Fit a symmetric additive metric H to centered score residuals by one supervised quadratic solve. On target rows the desired logit increment is 2(onehot(label) − softmax(parent logits)). On protected rows it is zero. Give each group total mass one. Freeze the parent cosine denominators during this regression. Enforce symmetry in the normal equations and use a trace-scaled ridge of .001 times the mean product curvature. Convert the symmetric metric to a valid native head by clipping the eigenvalues of I+H to [.05,5] and taking its positive square root. Score with both deployed cosine denominators recomputed. Rescale the nonzero native displacement to .19999 of the parent Frobenius norm; measure the float32 admission of each candidate. Development selects KEEP/.25/.5/1 with the same retention and tie rules as the parent.

Prespecified controls: wrong target label shifted cyclically within its original six-class block; omit protected rows from the moment equation; a same-radius random symmetric direction seeded by 20661129+seed; one exact supervised head-gradient direction at the parent (a derivative-using comparator); full-head functional Adam128 from the prior source, with identical candidate scales and common F32 admission. Do not refit the feature encoder. Report target NLL and protected NLL/top-1 per split and parent. A seed requires at least .10 target NLL improvement, at most .10 protected NLL worsening and at most .02 protected top-1 decrease. Report both per-split and joint results. Gates are fixed.

## Accounting

Report load/verification, head fit, F32 selection, held scoring, fresh-process time and output verification separately wherever actually timed. Reused encoder compute is outside the cached-feature scope. Record forward data use, matrix dimensions, solver convergence and projection. No new labels, independent production cohort, inference energy or all-layer acceleration is implied.
