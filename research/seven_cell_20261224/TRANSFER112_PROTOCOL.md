# Prospective transfer of seven learning methods across two chronological generations

This is a separate public task. No original HAR inputs, E, deployment approval,
old GO, progress or budget can be reused. A full result here cannot repair the
24 missing original V4 generations. Do not count the methods as seven roles.

## Population frozen before obtaining the new archive

Use UCI Bike Sharing (275), hour.csv, in archive order. Require 17,379 cases.
Supply only past observations. Each non-overlapping window is 17 consecutive
records. Use the first 16 to estimate whether count in the last record reaches
200. Do not use past counts or components of counts as inputs. Report non-hourly
gaps. The horizon is one record rather than a guarantee of one hour. Six inputs:

- centered hour (2 hr − 23)/23
- working day, mapped to −1 or +1
- temperature 2 temp − 1
- humidity 2 hum − 1
- wind speed 2 windspeed − 1
- weather (2 weathersit − 5)/3

Use exact decimal fractions and the existing even clipped Q24 grid. Use the
six inputs and six circular half differences as in the previous two sites.
First 256 windows train, following 64 validate and next 16 are used without
feedback to verify the selected head. Repeat with the next 336 windows. Last
350 complete windows are future transfer. Exclude the last five unused records.
No transfer labels are consulted before all training, selection, next uses and
all transfer forecasts are frozen. Report calibration and losses regardless of
performance. Randomness affects initialization, permutations and directions,
not which future records each seed sees.

## Methods

Use the 8 original schedule seeds 20261223101 through 20261223108. Load
the original fixed_schedule, exact_learning, baseline_common, box_lsq and
reverse_mode sources from the frozen V4 archive. Keep fixed Q and K per seed,
24 plastic coefficients and one bias, 1/1024 parent regularization and the
original steps, directions and label schedule. All learned arms start each
generation from the previous selected head. Model identities name domain,
method, seed and generation. The numerical profiles and actual heads must be
read back rather than inferred from their names.

1. Frozen. Reuse the initial parent at both selection opportunities.
2. HIA local. Four epochs, 16 batches of size 16 per epoch, actual signed
   eligibility and batch update on HIA, matched to physical Reader output.
3. Reverse mode. Same 64 batches. Original HIPS Autograd implementation on
   exact geometry from returned integer weights. Compare gradient independently.
4. Box LSQ. The full 256 cases, exact geometry from HIA, original SciPy BVLS.
   No training forward required from the Reader. Preserve solver failure.
5. Two sided. Two epochs, two actual Reader evaluations on the same batch
   using original perturbations. Use original projected objective and update.
6. Last row. Same HIA steps as local, with the final row credit transformation.
7. Shuffled credit. Same residuals and inputs, use the next record's eligibility
   within the batch cyclically. The unshuffled residual never moves.

Use a maximum of 1,024 training Reader scores per generation per method.
Retain all actual native calls, actual Reader scores, hashes and numerical
training transitions. No post-dispatch retries. If any of the 56 pairs of
generations cannot reach a recorded terminal state, keep the study incomplete.
Record actual wall and process costs, retained bytes and failed attempts.
Charge concurrent units separately. Apply a 1,200 second wall deadline per
two-generation unit and 512 MiB retained output limit per unit, with runtime
CPU quota 100 percent and memory limit 2 GiB for each independent process
group where available. Log real resource conditions. This harness has its own
setup and file layout. It does not reproduce V4's curator, controller, A2
process boundaries or complete accounting. Any portability checks on artificial
inputs before freezing the implementation do not enter this population.

## Selection and forecast

All selection in this harness uses the 64 strictly later validation labels.
Strictly lower summed Q48 Brier loss accepts the candidate. A tie keeps the
parent. Frozen is always held. A rejected solver without a candidate leaves
the parent unchanged. A broken execution stops its unit. A separate numerical
selection process must compare the two head identities and select based only
on this validation block. Invoke the selected physical head on 16 new records
and repeat from its immutable artifact in another process, checking that
the readback and head agree. The 16 labels never enter training or selection.

Freeze all forecasts of the initial, first-selected and second-selected
versions on the same last 350 windows. Use separate feature and outcome
views. Additional fixed controls are 1/2, smoothed training frequency using
both training blocks, and the six-mean plus six-trend ridge model from the
energy study fitted to those same 512 training cases. Compare arithmetic
means over eight seeds, plus the full paired table. Do not treat these seeds
as independent task replications. Primary success requires lower final mean
Brier for HIA local than **each** of the other six methods and all three
controls and an improvement over its own first selected version. Also report
improvements and reversals by generation and retention against previous
validation data. No general-purpose agent, RSI or publication inference.
