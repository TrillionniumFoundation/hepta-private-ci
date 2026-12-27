# Release counts of whole structural paths

Follow-up after the [flow experiment](../flow/PLAN.md). Cold-start hit
was .109081 with a 54-byte noisy position prior vs .134409 with the raw
146-byte position table. Test changing the statistic. Retain all original
Mini rotations, fifth-action cut, 585 legal paths, blinded task splits,
calibration draws, tie rule, and 4/(m+4) mixture. No new sources, task
labels for choosing the method, validation or per-recipient tuning.
The public grouping uses categories explored in previous studies.

## Count once per trial

Each eligible trial contributes one complete path. Replace a fixed donor
slot of at most four trials including the all-empty slot. Bound sensitivity
by eight, irrespective of path length. Use ideal independent integer noise
as in [position](../position/PLAN.md). Deterministic public simulation only.
Compare unprotected and noisy alternatives. Fixed groups use b=2. Adaptive
groups take the top k of an independently perturbed 585-vector at b=4,
then release newly perturbed group counts at b=4 on the same data. Derive
the cost for composing both stages even when only the selected IDs are sent.

* Primary fixed eight singletons are all triples of reply or read.
  Partition the residual by presence of END, uniform within each part.
* Control fixed three singletons are all reply, all read, and immediate
  END. Compare k=3 and k=8 selected by donor frequencies with smaller
  path ID breaking ties. Send selected IDs sorted in ten bits each.
  Include clean adaptive controls that expose the support.
* Group counts are nonnegative six-bit integers in fixed steps of four
  rounded half up, saturating at 63. Retain the 19-byte header. Bill
  padding and any support names. Compare the unquantized nonnegative
  fixed-eight clean counts. Reconstruct separate donor pseudo-count
  vectors, add 2.5 mass per donor evenly over its k+2 groups then uniformly
  over members. Sum both, then normalize. Test valid support, canonical
  encoding and an explicit aliasing counterexample.
* Include original 54-byte (b=6) and 146-byte position, local, uniform
  and pooled controls. Compare m=0,8,16 and the three successive donor
  withdrawals at their final snapshot for m=0,16, fixed eight and
  adaptive three, R=1,2,4, with each b multiplied by R.

## Evaluation

At m=0 require the fixed-eight b=2 primary to recover at least half
the prior cold hit gap, improve mean Brier relative to the 54-byte
position signal, and lose at most .02 hit or .005 Brier per domain
versus this noisy signal. At m=16 require the same noninferiority
margins overall and per domain relative to the raw 146-byte position
control. Apply both margins jointly. Keep all failures. Use 64 draws
rooted at 2412802, independently by donor, release schedule, version,
mechanism stage and support size. Report task-weighted hit/Brier,
population hit, draw quantiles and paired 4,000 task bootstrap intervals
(seed 2412803) after averaging deployments. Evaluate all original unseen
combination cohorts plus a fixed subgroup with a non-read tool in the
future path. Audit how often each true path gets a singleton at either
donor or remains hidden in both tails. No private data, live deployment,
operational privacy, real utility, or independent external validation.
