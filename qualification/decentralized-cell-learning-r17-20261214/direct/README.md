# Direct candidates with exact integer acceptance

This additive comparison addresses an observed cost in the completed R17
experiment. At width 256, Engine A spent 27.03% of its measured CPU time in
the inherited RLS recurrence. At width 8, that stage alone still exceeded the
complete floating-resolve control. The direct route replaces candidate
calculation while retaining the exact ridge state and Engine A certificate.
The protocol explicitly treats R17 results as known development evidence.

## What changes

The live binary-row state, identities, Gram matrix, RHS, ridge and query
schedule stay the same. After every insertion or deletion, DIRECT_A copies
that state's exact moments, converts them to binary64, and computes a fresh
Cholesky candidate. It stores no recursive inverse. Copying, conversion and
solving are inside the candidate-calculation cost and the total measured loop.

Before issuing an action, it transcribes the candidate with the frozen Q24
quantizer and applies the frozen exact-integer residual certificate. A
refusal remains an abstention. The route does not repeat the same fresh
solve as a nominal fallback; its zero-fallback policy and all refusals are
recorded explicitly. RLS_A retains the original candidate and fallback flow.

Changing the candidate can change Q24 rounding, proposals and refusal sets.
Those changes are recorded, including loss of previously accepted rows. The
two routes must agree whenever both certify an action at the same exact
state. Floating-resolve disagreements are reported as diagnostics and do not
become false-certificate counts by treating floating argmax as truth.

## Why the acceptance proof is unchanged

Let `G = lambda I + X^T X`, `T = X^T Y`, and `Wstar = G^-1 T` denote the exact
ridge system and solution. The floating solver produces only a candidate W;
its numerical error is unconstrained by the acceptance argument. For its
exactly transcribed integer candidate Q with denominator D, form
`R = GQ-DT` using the unchanged Engine A arithmetic. For actions a,b and a
binary query x,

\[
 D x^T(W^\star_a-W^\star_b)
 = x^T(Q_a-Q_b)-x^T G^{-1}(R_a-R_b).
\]

Since `G >= lambda I`, the second term is bounded by
`||x|| ||Ra-Rb|| / lambda`. The same strict squared integer inequality
therefore establishes the same exact-ridge action. The selected candidate
method is not a premise of that theorem. Zero RHS and exact first-index ties
retain the original special cases. A bad candidate can increase refusals;
it cannot bypass the integer predicate.

On this profile the moment entries fit exactly in binary64 before solving.
That fact does not make factorization or solve exact, and the code never
uses it as a correctness oracle. The independent test includes deliberately
zeroed candidate solves to check that the complete action loop still refuses
unsupported proposals.

The original block recurrence solves a matrix whose dimension is the batch
size b. A direct candidate solves the d-dimensional Gram system. Avoiding a
large b-dimensional solve when b exceeds d motivates the width-256 case;
it is not a claim of a universal speedup. Preserving state, certification and
other costs limits the achievable end-to-end gain. On the earlier R17 Kaggle
Engine A profile, holding every other measured cost unchanged, zero-cost
recurrence removal could improve that particular loop by at most 1.149x at
width 8 or 1.370x at width 256. These are conditional Amdahl bounds for that
old measurement, not universal bounds for another program or environment.
The new solve has positive cost. Those old bounds are not combined with,
or used to contradict, the new Colab results below.

## Reproduction

From this directory in the repository:

```bash
python run.py --mode full --output results
```

The runner locates the sibling `fast/` package, verifies the seven frozen R17
execution files and their original manifest, and uses the sibling historical
R13/R15/R16 artifacts through the unchanged recovery helper. For the temporary
workspace the corresponding sibling is `r17_fast/`. `--fast` permits an
explicit location. The inherited fast implementation is never rewritten.

To prepare an offline cloud bundle from a repository checkout:

```bash
python ../fast/make_cloud_bundle.py --output /tmp/r17_fast_inputs.zip
python make_cloud_bundle.py --base /tmp/r17_fast_inputs.zip --output /tmp/r17_direct_inputs.zip
```

Extract the bundle and run:

```bash
python direct/run.py --mode full --output results
```

The protocol fixes widths 8 and 256, three repeats, and the three programs
RLS_A, DIRECT_A and FLOAT_RESOLVE, randomized with seed 17018. Every measured
run also supplies the complete output comparison, avoiding duplicate full
semantic-only passes. All 18 runs, arrays, refusal identities, candidate-solve
counts, stage costs, CPU/wall samples and hashes are retained. The cloud task
budget is 600 seconds, with one numerical thread; the program exits when the
specified work finishes. `--mode unit` runs only the independent small oracle.

## Local correctness result before formal cloud timing

The complete direct event loop passed 108 independently constructed systems
and 2,996 action queries against exact Fraction solutions: 2,806 accepted,
190 refused, and zero false certificates. One hundred systems use ordinary
Cholesky candidates; eight deliberately supply zero candidates, producing
171 refusals and 51 correctly accepted zero-state/zero-query/tie decisions.
Insertion, partial withdrawal, complete withdrawal, exact state rebuilding,
per-event candidate refresh and the declared zero-fallback policy are covered.
This is numerical evidence on small systems, not a model-quality result.

## Completed Colab experiment and local replication

The original frozen 18-run experiment completed on HeptaRuntime Colab. Its
existing outputs were recovered after a later collector-runtime error; recovery
did not rerun the experiment. An explicitly frozen local CPU fallback also
completed the same 18-run protocol. Both complete datasets are preserved.
The local fallback is a separate environment, not a substitute label for Colab.

The result artifacts are:

- [Colab independent analysis](results/colab_analysis.json), [execution receipt](results/colab_execution.json), [transport receipt](results/colab_transport_receipt.json), and [recovery record](results/colab_recovery.json).
- [Original Colab outputs](results/colab/direct_artifacts.zip), including all 18 NPZ files and the complete original JSON/logs.
- [Local independent analysis](results/local_analysis.json), [execution receipt](results/local_execution.json), [fallback protocol](results/local_fallback_protocol.json), and [all local outputs](results/local/direct_artifacts.zip).
- [Independent analyzer](analyze_results.py), which verifies complete artifacts without replaying training.

The Colab archive SHA-256 is
`2797a551a46aa7f52b762658e3af561cf7e33f53b72b3afe09e7c39144ca44f0`;
the local archive is
`ff79572451b388103a5f3e0000826032a83b68384e6be054bce04231b8f5ddc6`.
The cloud transport reconstructed the original frozen input package. A
collector failure after remote completion is not classified as a failed
experiment, and its original failure receipt remains in the recovery record.

### Output and coverage checks

For each environment, the independent analyzer verified the archive and all
22 declared members, all 18 randomized run identities, source/data hashes,
42 complete arrays containing 1,310,988 elements, all online cost closures,
and the reported 1,056 exact state-rebuild checks. There were **zero array
differences** from the frozen references in either environment, including all
three Direct arrays. The measured result is stronger than the protocol's
minimum requirement of matching RLS arrays and agreeing on jointly accepted
actions. It is still an observation on this development panel; Direct
candidates are not generally guaranteed to produce identical Q24 rounding.

At width 8, both certified routes accepted 31,199 of 31,214 phase/query
decisions and refused the same 15; at width 256, both accepted 31,208 and
refused the same 6. There were no lost/additional accepted rows, changed
proposals/statuses, or jointly accepted action disagreements. Direct made
3,943 and 169 fresh candidate solves respectively. It made no fallback
solves; RLS retained its 15 and 6 fallback attempts. Refusal identities and
all repetitions remain in the raw outputs.

The complete Fraction-based local oracle also reproduced 2,806 accepted,
190 refused and zero false certificates out of 2,996 queries. Floating
argmax agreement is retained only as a diagnostic; it is not the source of
the certificate claim.

### CPU results, separated by environment

Every ratio below compares programs within the same environment. Values are
the three-repeat median CPU seconds under the frozen online-loop boundary.

| Environment | Width | RLS_A | DIRECT_A | FLOAT_RESOLVE | RLS / Direct | Direct / float |
|---|---:|---:|---:|---:|---:|---:|
| HeptaRuntime Colab | 8 | 4.454047 | 4.489145 | 0.498607 | 0.9922 | 9.0034 |
| HeptaRuntime Colab | 256 | 1.304758 | 0.608558 | 0.049443 | 2.1440 | 12.3083 |
| Local CPU fallback | 8 | 3.564089 | 4.100682 | 0.443950 | 0.8691 | 9.2368 |
| Local CPU fallback | 256 | 0.529927 | 0.391854 | 0.032251 | 1.3524 | 12.1500 |

A ratio above one in the RLS/Direct column favors Direct. The Colab width-256
case improved in all three paired repetitions, by 2.1384, 2.1539 and 1.5144.
At Colab width 8, the paired ratios were 1.1399, 0.7514 and 0.9922: there is
no consistent improvement. The local paired ratios span 0.7444–1.5990 at
width 8 and 0.8811–1.5544 at width 256, crossing one in both cases. Preserve
this variation rather than selecting a favorable run. Three repeats on a
known panel do not establish a universal performance advantage.

Colab recorded Python 3.13.18, NumPy 2.4.6 and SciPy 1.16.3; the local run
recorded Python 3.12.16, NumPy 2.3.5 and SciPy 1.17.0. Each reported NumPy
and SciPy numerical pool used one thread. Complete backend descriptions,
CPU/wall samples, minima/maxima and pairings are in the two analyses. No
cross-host absolute-time ratio or multiplied speedup against the earlier
Kaggle experiment is computed.

### Remaining measured costs

The following decomposition uses the actual median-CPU Direct run in Colab
for each width; it does not sum unrelated component medians.

| Direct phase | Width 8 CPU seconds | Share | Width 256 CPU seconds | Share |
|---|---:|---:|---:|---:|
| Exact integer state update | 0.583162 | 12.99% | 0.248364 | 40.81% |
| Moment copy, conversion and fresh solve | 0.548081 | 12.21% | 0.028252 | 4.64% |
| Q24 transcription and witness | 1.327143 | 29.56% | 0.059824 | 9.83% |
| Exact action decision | 1.854751 | 41.32% | 0.238710 | 39.23% |
| Other measured loop work | 0.176008 | 3.92% | 0.033407 | 5.49% |
| Total | 4.489145 | 100% | 0.608558 | 100% |

At width 256 the state update and decision together account for about 80%
of the measured Direct loop. The fresh solve is only 4.64%. Even removing
that solve for free, while holding the other measured terms fixed, would
improve this representative loop by only about 1.049 times. A further large
gain therefore requires reducing the retained state/certificate work or
changing the method and qualifying the resulting behavior.

The separate sparse-state derivation reports algebraic term counts, not
measured speedups. Candidate construction and witness creation both copy
moments, but these measurements do not isolate copy time. They do not justify
claiming that redundant copies explain a particular performance fraction.
Likewise, changes in other measured phases mean the whole observed Colab
gain cannot be causally attributed to recurrence removal alone.

The online loop includes state ownership and mutation, candidate copies and
conversions, certificate creation/decisions, refusal/fallback work and
boundary snapshots. Complete qualification costs are also preserved:
the Colab process used 268.250465 child CPU seconds and 270.936983 wall
seconds; the local process used 149.578428 CPU and 151.211795 wall seconds.
These larger totals include exact state reconstruction checks, Fraction
oracles, array comparisons, serialization and other work outside the online
loop. The online median table must not be presented as the complete
qualification-job duration.

### Recheck the retained results

From this directory in the published repository:

```bash
python analyze_results.py \
  --artifact results/colab/direct_artifacts.zip \
  --sha256 2797a551a46aa7f52b762658e3af561cf7e33f53b72b3afe09e7c39144ca44f0 \
  --environment heptaruntime_colab_original_v2 \
  --execution results/colab_execution.json \
  --output /tmp/r17_direct_colab_analysis.json

python analyze_results.py \
  --artifact results/local/direct_artifacts.zip \
  --sha256 ff79572451b388103a5f3e0000826032a83b68384e6be054bce04231b8f5ddc6 \
  --environment local_cpu_fallback \
  --execution results/local_execution.json \
  --output /tmp/r17_direct_local_analysis.json
```

The analyzer checks the existing R16 reference arrays in the repository's
historical sibling directory when the temporary offline bundle's local
`fast/expected/` copy is absent. It verifies their original hashes in either
layout. This recheck reads the retained outputs and does not launch a new
training or timing experiment.

