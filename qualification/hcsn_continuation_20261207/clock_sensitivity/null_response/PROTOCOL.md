# Exposed-data causal zero-payload response diagnostic

The complete geometry/time/event failures are sealed at `6dca15a9`.
This is a zero-fit diagnostic on those already observed original arrays, not
a new qualification. No fresh population, head choice, target-derived offset,
query-time lookup or additional trainable parameter is introduced.

## Fixed common intervention

Use HCSN, ordinary tanh and ordinary linear, seeds 860201/860203, theta=1,
and both already frozen original/changed-metric heads. The transported head's
equivalence question is closed; do not repeat it. Keep both existing normal
and paired-extra-write streams, six times and two actual meshes.

Two target-free reference fast trajectories start from the same frozen model
initialization as the real trajectory:

1. zero_fast_input: all five fast input channels are zero. One reference can
   be shared across this synchronized batch's two regimes and 128 trajectories.
2. zero_payload_same_markers: set payload channels 0 and 2 to zero and preserve
   the observed marker/timing channels. This requires a separate reference
   trajectory for each real trajectory; no statistical averaging is performed.

The reference head's two slow values are zero, while its two event ages are
the same already observed ages as the real head. For the matched-marker case
this is the actual slow state of the zero-payload counterfactual. For the
zero-fast-input case it is a component intervention: fast marker drives are
removed while the existing slow-context contract is held fixed. Label it as
that ablation, not a full empty-world trajectory for every component.

Subtract each reference prediction from the saved real prediction with exactly
the same frozen head. Both corrections cancel the common intercept, TRAIN
center and pure-age contributions. Verify the direct identity

    corrected = ((feature_real-feature_reference)/scale) @ W[:-1] * output_scale

within 1e-10. The existing 116 head coefficients stay frozen; the resulting
response uses 26 active feature coefficients per output (24 fast differences,
two slow values), hence 104 active coefficients. This restriction and the extra
trajectory are explicit changes in the prediction rule, not intrinsic memory
retention by one cell.

The two fixed simulated worlds satisfy f(0,0)=0 and begin at zero; their markers
alone are not physical forces. Thus the true zero-payload world response is
zero. This is a domain-specific premise from the declared equations, not a
general property of agent tasks. Targets enter only the later error metrics;
reference generation accepts input/markers and frozen parameters only.

## Causal decomposition and cost

For the same frozen head, raw_error equals the zero-fast reference plus the
marker-only reference difference plus the remaining payload-response error.
Verify this arithmetic identity. Report actual MSE after each subtraction,
reference squared amplitude and the cross term with raw error; component
energies are not assumed additive. The heldout-error mean is used only to
describe squared bias and centered error, never to construct a correction.

There are six shared zero-fast reference encoders and twelve matched-marker
reference encoders: eighteen new checkpoint calls, zero fits. The twelve real
encoders are reused byte-for-byte from the preceding study and their original
cost remains visible. Show measured real/reference time, actual batch sizes,
sharing assumptions, and the total real+reference cost of each candidate.
For an independent online trajectory, either response candidate maintains two
fast states: HCSN 448/480 scalars at coarse/fine meshes, tanh/linear 448, plus
the common eight slow floats and two booleans. The full diagnostic comparison
uses both reference types but neither gets hidden additional fit budget.

Keep all priors, backends, seeds, strata, event cases and meshes. Any apparent
benefit here is an exposed-data mechanism finding that requires a later frozen
fresh protocol with the true two-trajectory costs. The original six-seed clock
gate remains five observed and one UNKNOWN.
