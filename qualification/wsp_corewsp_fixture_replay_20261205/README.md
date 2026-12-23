# CoreWSP: exact replay of three fixed author programs

The three released author fixtures reproduced successfully: **18 builds and 21
forward batches**, with all portable author checks and the prospectively fixed
stricter checks passing. The 290 full-network weight and bias values and all
4,499 full-development logits were identical as F64 words. An independent
standard-library audit passed 406 checks without running a model.

This is a replay of selected **development fixtures**. It does not reproduce
the original agent search, the paper's outer-test comparison, or its gradient
controls. The inspected programs perform supervised statistical construction
without gradient descent. They still use labels and previously designed rules.

## Complete fixed result

All tasks use split 4 and the original five folds. No task or round was selected
after the replay. CV-AUC is the mean of the five fold AUCs; pooled AUC combines
the out-of-fold scores and can differ because different folds fit different
score scales.

| Fixed task | Original round | Development rows | Positives | CV-AUC | Pooled out-of-fold AUC | W/b values | Nonzero W/b | Preprocessing values |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| blood-transfusion-service-center | 3 | 499 | 119 | 0.750309877955759 | 0.7466497125165856 | 210 | 106 | 55 |
| churn | 2 | 3,333 | 471 | 0.9267693756411562 | 0.9097471665472306 | 34 | 19 | 34 |
| credit-g | 1 | 667 | 467 | 0.7711130176161062 | 0.7699785867237687 | 46 | 46 | 90 |

The 179 preprocessing values are reported separately from the 290 W/b values.
Some preprocessing is label dependent and belongs to the learned predictor;
the table does not claim that the complete predictors contain only 290 learned
numbers. All 15 fold AUCs, preprocessing objects and canonical preprocessing
JSON matched the author artifacts. Every reported weight and full-logit maximum
absolute discrepancy was zero. The complete fold values and exact rational
AUCs are in `SUMMARY.json` and the retained independent audit.

The original portable gate was not changed: CV-AUC absolute tolerance 1e-9,
equal reported network size and layer count, and W/b `rtol=1e-9, atol=1e-8`.
Before execution, the strict diagnostic was clarified to require exact mean,
pooled and five fold AUCs, equal canonical preprocessing, flags and parameter
words, and equal full-development logit words. The original preseal files and
the exact clarification patch are retained.

## What the programs do

The source is pinned to author commit
[`996acb066e45753a0e597afefd0709a8b194ee98`](https://github.com/CORE-COgnitive-softwaRE-Labs/corewsp/tree/996acb066e45753a0e597afefd0709a8b194ee98).
The actual interface is `corewsp.rounds.evaluate(program_path, task_dir,
full=True)`, also exercised by the author's fixture test. Each task builds on
four folds five times, predicts the held-out fold, and then builds on all
development rows. This replay additionally predicts all development rows with
the stored network and the serialized, reloaded full rebuild.

| Program | Direct construction in the inspected source | What this does not establish |
|---|---|---|
| Blood donation | Donor-type and recency grouping, smoothed observed rates and gated piecewise-linear ReLU curves | Discovery of the rules without development feedback |
| Churn | Four domain rules compressed into three hidden units, with label-derived thresholds and smoothed rule log odds | General repair of an unrelated pretrained network |
| Credit-g | Smoothed categorical/bin evidence accumulated in a small network | Label-free construction or a new generalization result |

None of these three programs calls a gradient optimizer, numerical parameter
solver or teacher model. This describes the inspected replay path, not every
historical action of the author's agent. The original program-search agent was
Claude Opus 5.5; this run made **zero LLM calls**. It is not a new GPT discovery
or an independent rediscovery of the programs. The author fixture generator
exports development rows and discards the outer-test partition. The released
materials do not provide the secondary gradient-control execution needed for
a matched training comparison here.

For Hepta, the supported mechanism is compiling a specified statistical rule
into inspectable weights and checking the serialized result. This replay alone
does not locate a defect in a private checkpoint or establish a retained-value
improvement. That requires its own state semantics, objective and guard.

## Actual costs and environment

| Stage | Actual work | Measured wall time | Scope |
|---|---|---:|---|
| Public small fixture acquisition | 102,006-byte fixed release asset | 4.243138 s | No build or forward |
| First Arrow acquisition | Timed out with 16,384,000-byte prefix retained | 120.009033 s | Failed transport, not a model failure |
| Frozen Range successor | Retrieved remaining bytes and checked complete wheel/records | 464.163308 s | Transport and isolated extraction |
| Fixed author replay | 18 builds, 21 forward batches | 2.761640 s | 1.181253 CPU s; peak RSS 200,980 KiB |
| Independent saved-output audit | 406 checks | 0.098156 s | No author imports, forward or fitting |

The 21 batches score 13,497 row instances. The builds process 22,495 row
instances. Both counts reuse 4,499 distinct exposed development rows. There are
78 complete STARTED/RETURNED journal records. No build or forward threw an
exception. All 47 sealed source/input identities were unchanged after execution.

The 2.76 seconds include dependency loading, instrumentation and serialization.
Per-build author timers exclude the wrapper overhead; the retained CV/wall
timers include it. These measurements do not price the original agent search,
historical training, acquisition or author baseline construction. There is no
matched search-cost or training-cost claim.

Execution used one CPU, no GPU, cgroup memory 1 GiB and a distinct address-space
limit of 2 GiB. Actual versions were Python 3.14.4, NumPy 2.3.5, pandas 2.3.3,
SciPy 1.16.3 and isolated PyArrow 26.0.1. They differ from the author's locked
Python 3.13.12, NumPy 2.5.4, pandas 3.1.1 and SciPy 1.18.1. Word equality is an
observed result in this environment, not a claim of matching the author stack.

## Independent evidence and storage

The independent verifier imports neither NumPy nor producer/author helpers.
It parses NPY/NPZ data, checks the fixed journal and fold ordering, verifies
saved parameter words, gathers the out-of-fold scores and recomputes AUC using
integer concordance and tie counts. It does **not** independently recompute
the model's predictions from feature rows. Exact mean-fold fractions and the
floating display discrepancy are retained separately from the author gate.

This directory stores 125 exact original files as individually compressed
artifacts, with raw and stored SHA256 identities in `ORIGINALS_INDEX.json`.
These include all 111 remotely collected scientific files, their original
manifest and 13 local history/transport files. No frozen original is rewritten
for publication. The archive includes the author MIT license and attribution.

The table rows, Arrow binary wheel/expanded libraries and the original failed
download prefix remain external. Their exact identities and acquisition URLs
are retained. This bundle alone is sufficient for byte and retained-result
verification; feature-based replay needs the original public data and scientific
dependencies. See [REPLAY_GUIDE.md](REPLAY_GUIDE.md).

```bash
python verify_archive.py
python reconstruct_artifacts.py --output /an/empty/destination
```

The publication verifier performs no model call. It checks all stored originals,
the fixed journal, result/source/plan bindings, saved checkpoint words and the
consistency of the retained exact AUC counts. It does not claim to replace the
earlier 406-check audit against the external label and fold files.

## Identity anchors

| Artifact | SHA256 |
|---|---|
| Final replay plan | `cafb9f2bcaa11d5278929247f28457051704c68e279b51a4040dde1c193b607b` |
| Executed replay source | `c36c3c3aabb20ff90b49062f1f287b151ca594805a1e65662b116188cea3a53c` |
| Primary result | `0291b072ac1fd134a72308df92b4a331b60abcb8597451562847527049d7d276` |
| Independent source | `0a5b9dcd2b45f61f1caeafd85b388923448db8b946f7a5b91d6a6fac5b6bd256` |
| Independent result | `a229c8baa028fb4d6f839568914715297c51940f447dc3eacf31819485c5a11e` |

Scientific jobs were `1a244c03a36-e37d-dd2c` and
`1a244c0a517-e37d-dd33`, both successful with complete durable output. The source
review and final seal preceded the first author build. The archive collection
and publication checks produced no additional scientific observations.
