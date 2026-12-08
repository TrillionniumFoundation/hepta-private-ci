# Existing AudioMNIST hidden-site editor: exact-JVP increment

Frozen design date: 2026-12-08. This protocol is written before this new editor
has been fitted on the original calibration/development data. Historical test
scores have already been inspected; resulting historical replay scores are
not a new unexposed external benchmark.

## Estimand and change

The estimand is whether replacing the original central finite-difference
Jacobian with exact within-piece forward sensitivities improves the
quality/time curve of the same 144-weight hidden receiver. All layers,
normalizations, parent parameters and the financial table remain fixed.
This is no-reverse-pass optimization, not a derivative-free algorithm.

Primary arms: original finite-difference direct, analytic-JVP direct, original
full-site BP. Original rank-3 LoRA is a restricted-rank secondary reference.
The two direct arms share directions, ridge, norm cap, line-search, development
selection and clock implementation. The only mathematical difference is the
Jacobian. A faster Jacobian does not guarantee better final accuracy.

## Data and target

Use the original frozen parents 271/577/911 and original old/new calibration
and development NPZs. Fit keys use the original deterministic balanced
subsampling function. New targets are one-hot labels; old calibration targets
are scores of the parent, as in the original direct method. No test labels,
speaker outcomes or test metrics enter fitting or candidate selection.

Old/new test inputs already used without labels for a derivative/kernel probe
are declared. Those probes supplied no fitting signal. A subsequent test replay
is descriptive on the historical splits; a new generalization claim requires
a separately frozen, previously unused cohort.

## Budgets and selection

Each arm starts from the same parent, separately at 3, 15 and 45 seconds of
single-thread process CPU. Run primary 3-second comparison first, then the
prespecified 15/45 rungs if data and execution remain available. Within each
seed rotate arm order to reduce systematic host-load effects. Record wall time
separately, together with complete common preparation and evaluation clocks.

Keep the original development rule: new accuracy at least parent +2 pp and old
accuracy at least parent -2 pp. Rank admissible candidates lexicographically by
new accuracy, old accuracy, and negative new Brier. If no candidate passes,
retain parent unchanged. The confirmation rule must pass for each parent;
averaging cannot rescue a failed parent.

The direct arms use directions from the same generalized covariance problem;
16 directions per round; original finite difference step .018; coefficient
ridge .02 trace(cov)/16+1e-7; norm cap 1.5; steps .25/.5/1; the same calibration
line-search. JVP transports the entire recurrent chain and returns the exact
selected-piece Jacobian. Branch knots and clip endpoints can be nonsmooth.

## Evaluation and timing

Write all candidate matrices and fit receipts, then seal their hashes together
with code/data/table/parent hashes before loading test labels in a separate
evaluation process. Evaluate KEEP and every frozen arm on the same records.
Report each parent new/old accuracy, new/old Brier, target/retention gates,
directional-Jacobian calls and score calls for direct methods, updates where
available for BP, and end-to-end wall and CPU breakdown.

Report paired speaker bootstrap intervals for differences, with 5,000 draws
and fixed seed 81208. This is uncertainty conditional on three parents, not a
large-population seed guarantee. No threshold, rank, architecture or endpoint
changes based on historical test outcomes.

Acquisition and original parent pretraining are shared sunk inputs and recorded
as excluded. Preparation includes frozen-parent load and cal/dev key creation.
Actual reused raw waveform preprocessing costs must be identified separately;
if only cached feature arrays are available, call the result cached-feature
editing cost, not raw-to-trained-model cost. Final test scoring time is
recorded and added when reporting complete replay pipeline cost.

## Acceptable conclusion

The implemented JVP can close correctness and kernel-cost questions. A training
speed claim requires a successful common-quality endpoint, retention, and the
complete timing denominator. A billion-parameter or multimodal pretraining
speedup cannot be inferred from this small hidden-site comparison.
