# Sampled innovation headroom, revision 3: meter the complete runtime invocation

This is the current pre-execution protocol, with the machine-readable authority
`SAMPLED_INNOVATION_HEADROOM_PROTOCOL_V3.json`. The 38,400-request population,
all four original ancestors, 41 static candidates, source/draw allocations and
paired CAL controls are unchanged from revision 2. Revision 2 remains an
unexecuted design draft; the earlier 160-request qualification keeps its original
cost definitions, source and results.

## Primary cost boundary, fixed before formal data

The new collector measures each actual `execute_sampled` invocation from just
before entering its no-grad execution context until the function has returned
and that context exits. It prices the measured process CPU and wall differences
at the declared runtime tariff, adds the actual service charges, and records

\[
R_{\mathrm{invocation}}
= U_{\mathrm{readback}}
- C_{\mathrm{service}}
- c_{\mathrm{CPU}}\Delta t_{\mathrm{CPU}}
- c_{\mathrm{wall}}\Delta t_{\mathrm{wall}}.
\]

This includes the runtime's preflight model/observer/source snapshots, exclusive
episode-directory creation, actual encoded/generated/output operations, private
terminal observation and final episode receipt writes. The narrower historical
runtime and audit-close returns remain unmodified, visible secondary results.
The primary risk moment, ridge labels and TRAIN_STATIC selection all use
`full_invocation_return`, with gamma 2. Do not call the difference between this
new boundary and an older panel a policy improvement.

This boundary still excludes data construction, model loading, offline prefix
feature reconstruction, Q fitting/prediction, whole-population verification and
sealing. Those costs are measured in the whole-process receipt. There is no
claim that these research costs are zero or have already been assigned to a
deployed per-request tariff. A deployed public selector still needs its own
fresh actual-policy evaluation with its feature/head query inside the request.

## Whole-source cross validation, fixed before fitting

The public ridge rule is unchanged: float64, ridge `1e-3`, an unpenalized
intercept, and TRAIN-only population centering/scaling. Its precise objective is

\[
\frac1n\sum_{i=1}^{n}\|\widetilde x_iW+b-y_i\|_2^2
+10^{-3}\|W\|_F^2.
\]

There are four predetermined TRAIN folds, assigned by `source_id % 4`. That ID
is used only to form groups and audit their coverage. It is never a predictor
coordinate or an argument to prediction. All prefix draws, future draws and
suffixes from a source remain in the same fold. Each fold computes its own
normalizer and coefficients from the other sources; its held-out labels cannot
affect its predictions. The source-fold diagnostic selects no hyperparameter,
ancestor, view or seed. After reporting it, fit the declared final head using
all TRAIN and freeze it before opening CAL.

Ridge heads have matched public-vector dimensions and five outputs. Prediction
accepts only the public feature matrix and immutable fitted arrays, with no
target/source/observer argument. The exact head bytes, normalizers, source
identity, global static choices and conditional fixed suffixes are sealed before
CAL. Negative affine predictions are reported as a fit diagnostic, never used as
if they were a valid probability distribution or logged to construct a CE.

## Unchanged interpretation limits

The conditional-prefix question and the whole-episode prefix-purchase question
remain separate. The latter receives actual STOP0 and TRAIN_STATIC-selected
complete schedules that may omit `shared`. CAL interleaves all four ancestors
and the five conditional branches plus two global controls within the same
source/prefix/future block. All admitted failures and partial artifacts remain.

All interval and cross-validation statements retain the declared source-group
scope; they do not identify arbitrary hardware dependence or timing/failure
derivatives. Publicly predictable branch-table gains are not achieved deployment
gains. CAL is mechanism development, not the future final DEV. No formal TRAIN,
TRAIN_STATIC or CAL request had been executed when this revision was written.
