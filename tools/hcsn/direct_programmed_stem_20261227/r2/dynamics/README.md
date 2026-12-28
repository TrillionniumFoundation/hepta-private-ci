# Stateful HCSN event skill

This profile compiles a declared, two-state continuous-time renewal model into
numeric event, prediction and finite-policy weights. It uses persistent posterior
state in every prediction and policy readout. The compiler accepts explicit model
coefficients, not training examples, labels, gradients or an optimizer.

It is a compact known-law skill for a typed stem. The dense 0.1B/0.5B/1B body,
raw multimodal encoders and production CellOwner are separate profiles.

## Public API

From repository root:

```python
from tools.hcsn.direct_programmed_stem_20261227.r2.dynamics import core

skill = core.compile_skill(core.default_spec(), horizon=3, generation_id="example-base")
session = core.start_session(skill, prior_ready=0.5, scope="example-cell")
session.observe("hold", "quiet")
session.observe("hold", "active")
forecast = session.predict("emit")
decision = session.decide()  # advisory, no effect authority
snapshot = session.snapshot()
restored = core.restore_session(skill, snapshot, "example-cell")
candidate = core.edit_cost(skill, [0.0, 0.15], "example-cost-edit")
edited_session = restored.rebind(candidate)  # explicitly preserve state under unchanged dynamics
rolled_back = edited_session.rebind(skill)
assert rolled_back.snapshot() == snapshot
```

`save_skill(skill, absent_directory)` writes every numeric table. `load_skill(directory)`
checks the retained law and source identities and returns immutable, bytes-backed
arrays. The loaded event/prediction arrays are the actual retained array payload.
`session.plan(horizon)` exposes the selected conditional tree. Horizons are decision
counts, bounded by the compiled horizon (maximum 4); H3 has 128 policy trees.

`Skill` exposes `generation`, `event_weights`, `prediction_weights`, `model_digest`
and `protected_digest`. `generation.generation_id` is the version label.
`Session.posterior` returns `(not_ready, ready)` as an immutable tuple. `revision`
counts accepted observations; `internal_time` and `log_evidence` are explicit state.

## Units and state contract

Actions are `hold` and `emit`; observations are `quiet` and `active`. The input action
means the action that actually elapsed before the new observation. Durations and
rates are model time and inverse model time. A physical-unit front end must declare
its conversion scale. `predict` returns five fields: endpoint ready probability,
first-hit CDF, expected renewal count, and both next-observation probabilities.
The count may exceed 1; it is not a probability.

Snapshots have an exact schema, model identity, generation, scope, revision,
posterior, internal time, log evidence and content digest, with a 4096-byte bound.
Restoration rejects extra fields, nonfinite/bool numeric values, wrong identity or
scope, invalid probabilities and inconsistent clock bounds. The content digest is
an integrity check; caller scope is not server authentication. A provider must
own access control, concurrent revision fencing, durable adoption and effect logs.
`rebind` permits an explicit objective-only replacement with the same protected
numeric identity. It neither adopts a global slot nor changes execution authority.

## Qualification

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 \
python3 -m tools.hcsn.direct_programmed_stem_20261227.r2.dynamics.qualify \
  --output /absolute/new/qualification-directory
```

The fixed protocol covers 3,100 histories, 6,200 physical predictions and 12,400
finite values, with 60-digit generator references, full latent-path summation and
independent scalar Bellman recursion. Shifted laws are explicitly recompiled from
declared coefficients; they are not unknown-law adaptation. The exact comparator
for a latest-observation-only policy enumerates all `4**H` time-dependent policies.
The report retains zero-advantage cases and compares the skill to an exact filter.

The scope, mathematical information bounds, actual receipts and all results are in
`research/hcsn_direct_programmed_20261227/r2/dynamics/`.
