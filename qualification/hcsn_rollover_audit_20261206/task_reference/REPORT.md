# Explicit-rule observability reference

This post-evaluation diagnostic reads the two already archived attribution
populations. It does not generate new data, fit parameters, select a Hepta
candidate or change any original score.

The synthetic task supplies two binary message masks and a query sign
q in {-1,+1}. Let a_bar and b_bar be the means of the respective value
channels over their four marked samples. The task-informed estimator is

    y_hat = ((1-q)*a_bar + (1+q)*b_bar)/2.

It is an explicit rule using the known task semantics, not a generic
architecture baseline or evidence that a general encoder can be trained
without representation learning.

## Actual archived-population results

| Condition | Population 860501 MSE | Population 860503 MSE | Mean MSE |
|---|---:|---:|---:|
| ID | 0 | 0 | 0 |
| Amplitude x1.5 | 0 | 0 | 0 |
| Changed timing | 0 | 0 | 0 |
| Value noise, sigma=.03 | 0.000205028270684 | 0.000247803011433 | 0.000226415641058 |

These values show that the shifted-timing target remains observable from the
provided input. The original HCSN timing failure therefore cannot be
attributed to missing target information. The large original noise error
also has an attainable task-specific estimator reference far below it.

## Theoretical risk, with its exact scope

For four samples X_j = a + epsilon_j, where the epsilon_j are independent,
zero-mean Gaussian noises of variance sigma^2, the untruncated sample mean
has conditional squared-error risk

    E[(a_bar-a)^2 | a] = sigma^2/4 = 0.000225.

The query selects one of two identically constructed estimators, so the
same risk applies here. This is the risk of this specified estimator. It
is not the global Bayes risk, an information-theoretic lower bound, or an
optimality theorem over all estimators. The task's bounded prior, clipping
or shrinkage can lower expected risk. Likewise the exact zero-error
noiseless reference uses known message masks and query semantics and does
not constitute a trained multimodal model.

Repeating a constant input sample on a finer physical grid does not create
additional independent noise samples. The variance formula must use the
four independently corrupted message observations, not the number of
duplicated numerical substeps.

## Reproducible identity

The accompanying script accepts an archived results directory and explicit
population IDs; it never invokes the generator.

- hcsn_task_reference.py SHA256:
  f65d32c4a3bf7370fc31e205df6b1b39ca6740ba35ac3a84080df7abe50c9d36.
- hcsn_task_reference.json SHA256:
  ef8ed2c002cfb02ab3a3adf0cc37bf85533d3371438c536ff0cec808a4c9cd67.
- Population 860501 archive SHA256:
  8ede58ec7cb140eb0ea8b0bc068cacab7139ccba14d30d5d4ef03668b7b2b099.
- Population 860503 archive SHA256:
  2a85c77279613cea78423362ce99f76e0091a0ed02d06b5d1aae44bdfa66c5be.
