# Offline proximal update for the native Pen readout

This experiment operates on the existing 48-dimensional frozen features of
HCSNPD01 and the 10-class parent logits. It handles only the final 1,960 bytes
of an independently verified fixture. It has no release, adoption, payment or
model-loading authority. It does not turn six-feature pilot outputs into native
weights. The production runtime is unchanged.

## Local tests

Use Python 3.11 or later and NumPy. From this directory run

```sh
python3 -BO -m unittest -v test_native_step
```

The tests generate their own examples. They require no samples or credentials.

## Fit contract

1. In an approved data domain, bind the fixed basis, training row set, class
   order and parent artifact before computing any statistics. The caller
   checks disjoint coverage and supplies a positive row count for each slot.
   The in-memory statistics provide no confidentiality or proof of origin.
2. For each slot, compute the features and unmodified parent scores through
   the same numerical profile. Call `contribute` once with features of shape
   (n, 48), logits of shape (n, 10) and n integer labels from 0 through 9.
   The final column of ones is added here. Every feature and the bias share
   the same penalty.
3. Call `fit_trial` with the exact prior suffix, packets, expected row counts,
   and a deterministic function that scores a proposed suffix. It returns
   summed cross entropy over the exact same fit rows in the deployment
   arithmetic, without the penalty. Repeated scoring requires additional
   work. Do not call a development or test scorer here.
4. A missing slot retains the prior. The first improving rounded proposal
   at full step or up to eight successive halvings is returned as a research
   candidate. A non-improving or numerically unchanged step retains the
   parent. An exception is an aborted trial. The caller must hold its prior
   unchanged and handle the error.
5. Use the native reader separately to evaluate a candidate, keeping the
   prefix and version lineage fixed and storing new observations separately.
   A fit decrease gives no guarantee about future data, previous skills,
   peak memory, application policy or equivalence across machines.

## Derivation

Let X be the design with a bias column and Z the actual parent logits.
For one row of logits the Hessian of cross entropy is the covariance
of a one-hot class vector with probabilities p. Its quadratic form in
a vector v is the variance of the corresponding entries of v. This is
at most one quarter of the squared range, hence at most half of the
squared Euclidean norm. For an ideal score change X D the summed loss
increase is therefore bounded above by

```text
inner(G, D) + ||X D||_F^2 / 4
G = X.T @ (softmax(Z) - Y)
```

Adding half the squared Frobenius norm of D makes the bound strictly
convex. Its minimizer solves `(I + X.T @ X / 2) D = -G`. Both statistics
are additive. A finite precision native calculation need not satisfy the
ideal score-change equation. The final decision evaluates the actual
rounded suffix and its actual parameter displacement on the fit set.
This is a local numerical check, with no claim of a distributed agreement
protocol. Equal prediction counts never identify a unique artifact.
