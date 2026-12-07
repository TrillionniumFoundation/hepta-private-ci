# Development decomposition after the retained delay failure

The sealed six-seed v2 study is unchanged. No missing confirmation is rerun.
This study uses previously exposed train 880001 (256 latent examples) and
validation 880003 (128), hidden seed 860201, and all nine original arms.

## Separate decoder drift from retained state information

For legacy32, strengthened ordinary native x2 and half-Euler/native, run all
nine arms at four additional gaps: 0, 0.25, 0.5 and 1 second. For the same event
markers, query, clock and payload pair compare F(a,b), F(a,0), F(0,b), F(0,0).
Retain the original fixed heads. Report raw task error, matched-blank subtraction,
centered common/query slopes, offsets and R-squared, and the factorial ab residual
F(a,b)-F(a,0)-F(0,b)+F(0,0). No label-derived mean subtraction corrects predictions.
Repeat the original full case to verify replay and retain its feature arrays.
This costs 3 profiles x 9 arms x 4 gaps x 4 interventions = 432 encoders, zero fits.

The earlier through-origin query gain changed sign because of a large query
offset and a nonzero target mean. Its centered slope remained positive. Preserve
both observations; do not call this an information inversion or irrecoverable
state loss. Fixed-head failure alone does not establish either assertion.

## Ordinary persistent-state controls

`hold` maintains two payload values using observed input write markers. A new
marked event replaces the corresponding value; during that event its payload is
averaged with physical-duration weights. Outside a write event the values stay
unchanged. Query never updates memory. State comprises six real scalars and two
booleans including write-episode accumulators. The output features are
(a_memory,b_memory,q*a_memory,q*b_memory,q); the readout learns the routing.
This is a task-specific ordinary persistent-memory mechanism, not biological
evidence or a general-purpose agent. Explicit event semantics are supplied.

`decay` has the same features and write rule but decays inactive values with a
fixed 0.5-second time constant. `arm_plus_hold` concatenates each frozen arm's
24-dimensional fast observation with those five protected features. Its state
parameters stay frozen. Every family gets the same 32 ridge/mesh-head fits on
the six original train/validation views. Eleven families cost 352 new fits.
Seal selected heads before scoring the transformed cases.

Score the four gaps, reversed write order, unmarked payload interference, a new
marked a overwrite, and an early query that must not change stored values.
The original frozen candidate head for every arm remains a comparator. Reuse
the already computed gap features; the four other cases cost 36 encoders.
Do not attribute a hybrid gain to HCSN if the much smaller Hold control explains
it. Report state size and actual additional work.

## Decoder-relearning diagnostic, separately labelled

For each arm and each of four gaps fit eight ordinary ridge decoders using only
the original 256 training latent pairs; choose among eight on the exposed
128-pair counterfactual validation set. That is 32 fits per arm, 288 total.
The gap-specific heads are a diagnostic family, not one deployable invariant
decoder and not an independent fresh test. Report the selected raw weight norm
alongside error: linear recoverability with a highly sensitive readout does not
establish robust memory. Reuse gap-zero train features and retained validation
features; three other training gaps cost 27 encoders.

Total new work is 495 encoders and 640 head fits, excluding explicitly logged
trace computations, compilation and analysis. All original data, failures and
partial-confirmation qualifications remain separately available.
