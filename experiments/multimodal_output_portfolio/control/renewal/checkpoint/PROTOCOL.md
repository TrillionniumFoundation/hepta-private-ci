# Frozen checkpoint reset diagnosis, v1

## Question and scope

Measure the local difference between the existing interval-end reset mean and
the instantaneous-reset renewal mean at actual states visited by the already
trained Hepta checkpoints. No generator, controller, parameter, action, utility,
or selection rule changes. The alternative mean is a diagnostic and is never
fed back into a subsequent forward call. This is not a quality, training,
generalization, continuous adaptive-neuron, or deployment experiment.

## Frozen inputs

- Research snapshot: `4c62cad15ce0080c4bb55a1ef58c9d3450a0d1f5`.
- Three original Hepta seeds: 11, 23, 37; both residual arms `latest` and
  `initial_only`, giving six models. Ordinary sigmoid models are outside the
  Brownian first-passage comparison and are not silently relabelled.
- Original manifest SHA256:
  `520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d`.
- Residual manifest SHA256:
  `9dcc3b00f5b2f62b870779073c4a7a389060e6f57ede680d6d4ed795fc8a8b0a`.
- Each of the nine selected checkpoint files must match its own manifest bytes
  and SHA256 before the narrow non-executing tensor reader is called.
- The previously opened conditional data has 32 requests, 73 H2 history nodes,
  and width 12. File SHA256:
  `f30eae742adf3f0ca33277bfee59b1c7e9fe76a251e699667c809d744fcca218`.
  These requests were already used by the recursive and gradient studies;
  they are not a new sealed test set. Posterior labels and utility are unused.
- `frozen_numpy_forward.py` SHA256:
  `8cb91c2bd48b2b90cc5300ec39127af4da1f9f752105da54fe205fa178009e83`.
- Narrow checkpoint reader SHA256:
  `b11c5ec8aa07394701d46e9b9c85c5f302f0b70ed5ab5c440fa4276c6f0db5f5`.
- Frozen renewal reference SHA256:
  `662be979fdec1eebaef3817ea63d7ba04452bc678d648f31e0adc9e179f2d7f1`.

## Schedule and accounting

Replay the entire existing 73-node H2 tree with the original branch signs
`[-1,+1]`, noise amplitude 0.2, and the original float32 rounding of observations
and noise directions before float64 evaluation. Children and depth arrays define
the node identities. There are 73 core invocations per model: one shared initial
core and 72 residual transitions. The four initial copies are not counted as
four independent core evaluations. This gives 168,192 scalar input states over
six models (73 x 32 x 12 x 6), including repeated history states as repeated
executions, not independent statistical observations.

Run the unchanged forward twice per model: a plain reference and an observational
subclass that records pre-core voltage, drift, sigma, barrier and the returned
old voltage. Require bit-for-bit identical latent/core outputs. Hash parameters
before and after. Report ordinary forward linear MACs separately from extra
diagnostic affine MACs; neither is training or an inference speed measurement.

For each admissible scalar state with b>0, sigma>0 and v<b, call the frozen
`renewal_mean` at dt=0.5, tail tolerance 1e-12 and maximum 100000 terms. Record
the old mean, exact-law partial mean, count-mean partial sum, count tail bound,
first-hit probability, probability of at least two crossings, and term count.
Report inadmissible states explicitly; do not project them into the domain.
The old reference mean must agree with the observed old voltage within 2e-12.
This tolerance verifies algebraic implementation consistency, not a closed
floating-point error enclosure of the renewal mean.

## Reporting fixed before execution

Retain six NPZ files with every scalar input/output and eligibility bit. Report
all six models and each depth, signed/absolute mean differences, median, 90th,
99th percentiles, maxima, the same differences divided by the barrier, first-hit
and multiple-hit statistics, expected crossings beyond the first, parameter
ranges, maximum analytic truncation tail and maximum term count. Retain failures
and partial summary if any check fails. No model/seed/arm selection.

Single CPU thread; no GPU, optimizer or training. Scientific wall bound 300 s,
outer process bound 330 s; memory target below 1.5 GiB. Colab/Kaggle are reserved
for the concurrent actual training protocol; this bounded NumPy diagnostic uses
the existing CPU environment without allocating or altering a cloud quota.
If interrupted, retain the original attempt and its status rather than calling
an unobserved attempt successful. Bind this protocol and runner as Git blobs
before the first diagnostic forward.

## Interpretation limits

Frozen instantaneous reset and the trained mean-state recurrence are different
models. A large local difference does not identify the cause of semantic errors,
prove that replacing the recurrence improves output, or establish that the mean
state is sufficient. The separate equal-mean counterexample already shows that
distributional information can matter. Adaptive drift, refractory dynamics,
double barriers, cross-neuron noise and cross-step distribution propagation
remain outside this reference. A future changed recurrence needs a separately
frozen training comparison; no such replacement is performed here.
