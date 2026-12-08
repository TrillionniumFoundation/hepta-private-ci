# Observability intervention, frozen before new TRAIN or future results

The previous oracle lower bound concerns only eight populations times three
financial/refractory observables plus two held values. It does not describe all
information in HCSN's complete state. Test the observability bottleneck before
changing the dynamics or adding cells.

## Inputs and immutable dynamics

Use the original eight contexts, seeds 860201/860203, HCSN/ordinary, physical
dt 0.025/0.0125, at the original 1-second complete checkpoint. No recurrent,
input, bias, eligibility, slow-state or old readout parameter changes. Preserve
the exact original first 40 physical input frames and all four original members.

New continuation seeds are **930823 and 930827**. Each 8-frame block chooses
one of two event channels for each member and a uniform [-1,1] payload; the first
three frames contain that write. TRAIN is frames [40,104), future [104,168).
The TRAIN collection generates only its prefix. The future suffix is generated
and executed only after the TRAIN heads and projection are sealed. The full
suffix rule is already fixed here; no result may change it.

Original independent target definitions and output scales remain fixed. Verify
RK4-10 versus RK4-20 to 1e-9. Every label is associated with one physical time;
two dt views share it. Each new stream provides 256 unique TRAIN labels and
512 view rows. No label is fed to recurrent state. No online updates occur while
evaluating future. Every new model step, even a failed run, is charged.

## Readout arms and dimensions

All predictive arms expose 24 fast observables plus two original held values,
have 26 TRAIN RMS scales, and fit 26 x 4 = **104** readout coefficients without
an intercept. Compare all of the following for each seed and stream:

- Original three-observable HCSN, with a newly fitted head.
- HCSN with the fixed state projection below, with a newly fitted head.
- Original three-observable ordinary reservoir, with a newly fitted head.
- Ordinary reservoir with the identical fixed state projection and fitting rule.
- The original frozen heads as separately labelled reference predictions.

The fixed projection is a shared **28 x 3** orthonormal Gaussian matrix, RNG
930829, obtained by one reduced QR with positive R diagonal. It is fixed before
TRAIN, reused for every population, seed and backend, and never optimized.
There are 84 generated constants, zero fitted projection parameters and one QR
cost. Do not try another matrix, choose another rank or select channels after
viewing future. Both original and replacement observers require 28 x 3 products
per population at the common state width. Save the full projection bytes/hash.

HCSN has 28 states per population at coarse dt and 30 at fine dt: 26 active bins
plus 2/4 refractory-age bins. It has real and matched tracks, hence 448/480
stored fast scalars per member across eight populations. The effective response
is real minus matched, retaining 224/240 coordinates. The ordinary reservoir
has one track with 28 states per population: 224 scalars at either dt.

For the fixed observer only, sum pairs of fine H age bins into the two common
physical age intervals. The aligned response has 224 coordinates; with two
held values the diagnostic design has 226 columns. This aggregation is not
called a complete unaggregated fine state. Preserve all native fast track
bytes at every sampled time, including all 240 fine H effective coordinates,
and preserve every eligibility/parameter/state component in the final capsule.
No array is replaced by a digest or converted to a small fixed-point vector.

## First stage: supervised TRAIN diagnostics only

For each stream/backend/seed, compare the global two-view old 26-column design,
the fixed 26-column design and the aligned 226-column design by target-informed
orthogonal projections. Also compare old and unaggregated native designs
separately within each dt view; native width including two held values is
226 coarse H / 242 fine H / 226 ordinary. This separates the observation loss
from the explicit physical queue aggregation.

Use each design's TRAIN RMS scale (floor 1e-12) and numerical rank cutoff
max(shape) * eps64 * largest singular value. Retain all singular values, rank
thresholds and target projections, not just a rank or a score. Verify the old
observables reconstruct from the aligned state to 2e-12. Numerical truncation
can make two finite precision projected subspaces slightly non-nested; report
that residual rather than silently selecting a different cutoff.

These projections use targets. They are supervised diagnostic computations,
not predictive candidates or future benefit evidence. They will not choose
the fixed matrix, fitting rule or future evaluation.

## Subsequent fitting and single future evaluation

For both predictive representations, independently fit the same augmented
least-squares objective on all TRAIN view rows: mean normalized squared target
error + 1e-4 times squared coefficient norm + 10 times mean paired-dt prediction
disagreement. TRAIN RMS feature scale floor is 1e-12; output scale is original.
There is no hidden hyperparameter search, threshold tuning, or future selection.
Retain all 16 heads, even if TRAIN or later future performance is poor.

After all heads/projection/source pins are sealed, a new process restores each
TRAIN-end complete capsule, verifies its exact input-history prefix, advances
the new suffix, and uses all sealed heads. It then evaluates future once.
Success for the observability hypothesis requires fixed-state H to reduce both
family future NMSE by at least 10% relative to refitted legacy H at both dt
views for every model seed and continuation, with mesh NMSE <= 1e-4. Report every
failure and every comparison to both ordinary controls, including any extra
cost. This tests the intervention, not universal HCSN superiority.

Old-capability retention is **not assessed** by this new-TRAIN fit. No predictive
head may be adopted from this result; native Dataset/CURRENT/ModelUpdate and
retention tests remain separate blockers. This is not RSI or an automatically
generated descendant optimizer. The exact state history does continue across
TRAIN and future, but no claim of native application consumption is made.

## Cost and scope

Charge both backends' actual state steps and kernel calls, all copies/hashes,
complete-state export bytes, queue additions, projection multiplications,
one fixed QR, every target-informed SVD/projection, every new head fit, all
reference predictions, restoration, archive and evaluation. Capture per-context
wall time; do not infer H/ordinary wall ratios from kernel counts. Diagnostic
exports are separate from possible deployment costs. Do not equalize accounting
by pretending an avoidable sidecar must run in a natural baseline.

Cloud priority has unresolved original Colab allocation and Kaggle access
receipts. This small CPU study uses the original ROG Python 3.14.4 / NumPy 2.3.5
runtime, single BLAS thread. No old UNKNOWN is resubmitted. The original clock
claim stays 5 observed + 1 UNKNOWN; HCSN utility stays HOLD unless the relevant
predeclared utility gates actually pass. All research state remains UNANCHORED.

## Execution-lineage addendum, before any observed new TRAIN result

The initial launch `1a254f84d60-e37d-1b714` returned `launch_unknown`. Its source
and workload output directories were not found in read-only reconciliation.
The original identity is now immutably fenced against future launch; fence SHA
`137867627358316eb6a398dbfe702939106d87f061244d0cfbe444a1b0ed9519`.
Historical execution/cost and business effects remain UNKNOWN; quiescence and
reversion are not claimed. Complete receipts are under `evidence_launch_v1`.

A separately authorized controlled replacement may collect the same frozen
scientific protocol under directory `observability_train_controlled_v2` and a
new execution identity, explicitly linked to that fence. It must check that the
old custom workload directory is still absent before and after execution. If
old artifacts appear, stop any attempt to combine two result sets. The original
request must not be replayed. Replacement results cannot erase or price the
unknown historical cost at zero; net budget claims retain that limitation.
