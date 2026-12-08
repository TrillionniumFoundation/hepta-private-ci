# Native backend handoff contract (research adapter)

`codec.save` writes the complete capsule; `codec.load` requires the parent-held
anchor path and its exact SHA. `Engine` accepts only verified primitive arrays
and metadata. `Engine.step(observed_input)` consumes one clock-aligned input;
`Engine.read()` computes the prediction and protected memory reads without state
mutation. `Engine.export()` supplies the next complete state for an owner to seal.
The test worker uses a new `python -I -B` process and never calls original model
constructors or reopens trained weights/geometry archives.

The complete dynamic identity is more than R and a model version. It includes:

- Physics/operator tables, actual effective R, both basis directions and eta,
  input/bias weights, two full probability/tanh tracks or the ordinary one-track
  equivalent, and each track's two accumulated parameter eligibilities.
- Exact prediction weights, feature/output scales, regularization metric and
  learning objective, plus protected slow readout/normalizers and all mutable
  slow write aggregates (including previous marker and observed age).
- Integer clock tick, dt, input hold ratio, after-full-step phase, numerical dtype,
  source closure, target coordinate identity and the existing utility evidence.

The worker's fixture SHA pins this comparison's observable event stream. It is
not a production requirement to know future events: the underlying `step` API
accepts subsequent observed events. A native event owner must enforce sequence
and clock alignment when replacing the replay harness. This slice supports
checkpointing after an input-aligned full step, not inside an integrator stage.

An external anchor is essential. Rehashing a modified zip must not carry forward
an old scientific qualification. Component fingerprints distinguish clock,
normalizer, readout, parameter, geometry, prior, source, target and state changes;
the snapshot manifest additionally binds all metadata and bytes. A runtime owner
that intentionally changes any component must establish the appropriate new
qualification. This experiment does not manufacture that authority.

Restoration integrity and task qualification are separate results. All HCSN
snapshots carry research/HOLD, including when cold continuation is byte-identical.
Ordinary linear quality in two declared linear-world views is retained as scoped
evidence; it does not authorize arbitrary tasks. The seven project roles are
unchanged: the eight numerical populations here are internal backend state.

The zero-payload reference and zero-intercept head require the declared coordinate
contract, including zero input / zero target for these particular world equations.
They must not be reused silently for tasks with a nonzero autonomous target.
Protected memory ownership prevents this predictor from altering its readout;
this is not an adversarial sandbox or a global feedback/learner stability proof.

Python/core NumPy binary identities, build metadata, versions, architecture and
thread settings are bound. Actual byte identity is tested on the same host.
This does not establish cross-hardware equivalence or hash every external shared
library. No optimizer moments or training corpus are included: this resumes a
sealed learned candidate and its forward eligibilities, not an interrupted fit.
