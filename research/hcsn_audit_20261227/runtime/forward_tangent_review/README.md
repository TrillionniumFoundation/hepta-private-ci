# Independent review of the frozen forward-tangent experiment

This review inspected the actual discrete `MovingImplicit` equation, the
independently assembled state/raw-control Jacobians, whole-sequence six-column
propagation, retained-action nullspace, actual-loss admission and execution
ledger. It did not rerun the scientific qualification or alter its code.

The analytical A/B Jacobians agree with elimination of the discrete recovery
equation and differentiation of the unique implicit root. The two-dimensional
exogenous inputs and one shared 3-by-2 weight matrix are fixed for all 64 steps.
There is no cell pullback in the forward sensitivity implementation. The
Gauss-Newton direction uses the projected output Jacobian, while acceptance
uses a complete actual rollout and the unaveraged squared output loss.

Three concrete issues identified during review were corrected before the
final qualification:

- The task identity is recomputed from all five numerical arrays, so replacing
  goals, inputs, initial state or retained design cannot silently reuse the old
  task identity.
- Local Jacobians validate the complete state and raw-control vectors, including
  coordinates that their analytical expressions do not otherwise read.
- The numerical Trace has a content digest verified before an update. Changed
  loss, predictions or derivative arrays are rejected. The incorrect-derivative
  control is now injected during forward construction, then tested by actual
  candidate replay. This is a consistency check, not object authentication.

The root ledger explicitly counts equations reported by successful steps.
Attempted failed steps are counted separately and their unavailable internal
equation work would be unknown. The final execution has zero failed steps,
and its independent wrapper matches 1,888 completed steps and 21,982 reported
root-equation evaluations. The training-only scope includes 1,088 steps and
12,683 root-equation evaluations. Setup includes four boundary-cost inversions
and 48 cost-excess evaluations. No cell pullbacks were called.

The final qualification passes all 35 checks: eight accepted updates reduce
the squared loss from 4.115007700996051 to 0.6296927975435112; the independently
replayed retained trajectory has zero observed drift. The scaled directional
finite-difference errors are 6.946243072707987e-11 for weights and
1.2495222157533072e-10 for initial state. All nine source/document hashes in
that receipt match the reviewed files; the four actually imported dependency
classes resolve to their expected source modules. See
`../FORWARD_TANGENT_REVIEW.json` for the frozen identities. The earlier
`results/local` receipt retains the 26-check run before these fixes;
`results/final_verified` is the current 35-check source-bound record. Their
trajectory NPZ files have identical bytes.

The qualified retention is a fixed-input linear action constraint plus a
separate retained rollout. The updater is a stateless candidate-returning API;
this review does not infer persistent atomic adoption, arbitrary-state
retention, gradient-free training, generalization or a speed advantage.

The report's closed-form Call, hitting and Risk equations agree with the
fixed-upper implementation. A dynamically relaxed actual boundary belongs
to the compatibility family with cost K(b); an external cost selects a target
boundary. This does not establish a nonstationary optimal-stopping solution
for a single fixed external cost. Both channels use endpoint extensions
outside their active spatial interval.
