# Mergeable readout summaries

This module merges a fixed-feature readout objective without revisiting the
original observation matrices. All participants must share the same feature
basis, vocabulary ordering, model revision and observation definition. Use one
coordinate identifier for that complete contract.

For known hidden rows H and complete finite output log probabilities, center each
row of log probabilities across the vocabulary to obtain D. The objective is

    || H (C W).T - D ||_F^2,

where C removes the vocabulary mean. Each leaf retains a QR factor R, projected
right-hand side G, orthogonal residual e, original row identities and the
coordinate identifier. The summary represents the objective for every field W:

    || R (C W).T - G ||_F^2 + e.

Merging QR factors and right-hand sides preserves this identity. It also adds
each child's residual and the new orthogonal residual. Dropping e would produce
an incorrect objective whenever the observations cannot be fitted exactly.

## Use

Run from the repository root with NumPy installed:

```python
import numpy as np
from tools.parameter_field.mergeable_readout import leaf, merge, recover, objective

hidden = np.array([[1., 0.], [0., 1.], [1., 1.], [2., -1.]])
field = np.array([[1., -2.], [-1., 1.], [0., 1.]])
centered_log_probabilities = hidden @ field.T
left = leaf(hidden[:2], centered_log_probabilities[:2], [0, 1], "example-v1")
right = leaf(hidden[2:], centered_log_probabilities[2:], [2, 3], "example-v1")
summary = merge(left, right)
recovered, diagnostics = recover(summary)
squared_error = objective(summary, recovered)
```

The example supplies already-centered scores. For probability observations,
normalize the complete log-probability rows before calling this module, then
subtract their vocabulary mean. The separate observable_readout module validates
normalization when a direct, unmerged solve is needed.

recover(summary, prior=...) returns the closest-to-prior minimizer in the retained
singular subspace. It preserves the prior's vocabulary-constant component and
unobserved feature components. A declared rcond truncates small singular values;
the returned objective includes the resulting residual. Short or rank-deficient
leaves are supported.

Duplicate observation identities, mismatched coordinates, inconsistent shapes,
nonfinite inputs and invalid residuals are rejected. Row identities are labels
supplied by the caller. They do not authenticate observations or prove honest
computation by an untrusted participant. Summary arrays are read-only output
copies; a Summary manually constructed by the caller remains caller-supplied data.

## Qualification and cost

The unchanged numerical core was qualified on the retained Colab environment with
NumPy 2.4.6. Ten mathematical controls passed. Five topology cases used 256 saved
hidden rows, feature dimension 128 and vocabulary size 50,304. Balanced 2-, 4- and
8-leaf trees, unequal leaves and a left fold matched a central SVD solve, with
maximum field difference 2.75e-15. The nonzero minimum squared residual, about
4.39147e-6, is retained. No label, candidate weight file or holdout observation
was an input to this solve.

The numerical payload for a full-size summary is 51,642,376 bytes: R and G occupy
51,642,368 bytes and e occupies another 8 bytes. Observation identities and
transport framing add more. A recovered field alone occupies 51,511,296 bytes.
Modeled child-edge payloads on the 2-, 4- and 8-leaf panels were respectively
103,284,752, 206,569,520 and 309,854,320 bytes, excluding a subsequent field
broadcast. These panels ran in one process, so no network speedup was measured.
With only 256 original rows, this qualification does not establish a communication
advantage.

This solves a quadratic centered-score objective. The R17 mean/CVaR gate and
unknown backbone weights require other methods. It does not replace those
objectives or change any model admission decision.

Run the packaged controls with:

```text
python -m unittest tools.parameter_field.test_mergeable_readout -v
```

Research source: hepta-papers commit 137df8e4ca88e72f2b9e4f915f4691fe187d6578,
research/pft_fbsde_hepta/r17_risk_boundary_20261228.
Observed result identity:
00efcb2b7e906ba2c092e0c56b48c379ac5ea6c6b007ed35d3bd07f2dfd781e1.

The algorithm extends established tall-skinny QR with a right-hand side and
objective residual. See Demmel, Grigori, Hoemmen and Langou, SIAM Journal on
Scientific Computing 34(1), A206-A239 (2012), DOI 10.1137/080731992.
