# Trained representations on two held-out activity tasks

[已验证] An independent numerical exercise at the level of a small Hepta encoder. The task is offline classification from short windows. The three seed runs are repeated trainings with shared subjects. No external consumer, large-model quality claim, private blind task, payment, deployment or consensus result is implied.

## Evidence

Source bodies were trained on [UCI HAR](https://doi.org/10.24432/C54S4K) using the unchanged task code at Hepta commit `3e2ac602a52807d3a1181944bc8659ed6d6206e0`. The two transfer studies pin each source checkpoint and keep the bodies fixed. Each dataset has its own preprocessing, newly trained ridge heads and validation temperatures. The outcomes below compare initial versus selected bodies with those heads, averaging within person over three seeds before averaging people. The ordered data, decisions and scoring rules are in the adjacent plans. No pooling of people across tasks.

| Representation | DSADS initial → selected | MHEALTH initial → selected | MHEALTH mean change | MHEALTH positive people |
|---|---:|---:|---:|---:|
| HCSN | 48.55% → 61.14% | 65.53% → 58.46% | −7.07 pp | 2 / 10 |
| GRU | 67.38% → 64.81% | 67.26% → 60.69% | −6.57 pp | 3 / 10 |
| Transformer | 46.24% → 51.04% | 57.04% → 59.10% | +2.05 pp | 6 / 10 |
| LIF | 35.00% → 51.87% | 44.19% → 54.71% | +10.52 pp | 10 / 10 |

[已验证] DSADS consists of 9,120 torso windows from 8 people and 19 classes. Four folds generated 100 representation/fold pairs, 400 ridge choices and 700 temperature scores. The HCSN improvement was positive in all eight people but four activity recalls decreased. On MHEALTH, 2,681 nonoverlapping left-ankle windows from 10 people and 12 activities yield 125 representation/fold pairs, 500 ridge choices and 875 temperature scores. All three HCSN changes on MHEALTH are negative. Omitting any one person still gives a mean between −8.45 and −5.79 pp. Transformer and LIF pass the predeclared positive-direction criteria on both transfer tasks. Neither exceeds the mean of the initial GRU here. Their MHEALTH recalls fall for five and three classes respectively.

[已验证] The DSADS subset analysis is exploratory. The `mean_8` mixture averages within-seed-group probabilities then averages the selected groups. Against the three initial GRU probabilities it goes from 6,322 to 6,584 correct, with 642 gains and 380 losses. A separate time measurement repeats the two calls in four paired trials in AB, BA, AB, BA order. All 204 call records match their feature, logit and probability identities. Median paired wall-time factor is 5.2462, CPU factor 5.4464 and correct windows per second factor 0.19889. The median wall times per method are 11.9214 and 64.4706 s. Timing covers model setup, forward execution, readout, probability combination and in-loop digest work. It excludes process startup, initial data preparation and the final comparison to saved arrays. Peak process RSS includes startup. These are exploratory single-host costs.

[已验证] On MHEALTH this mixture rule was fixed before evaluation, including all 1,275 subset scores and selected masks 70, 14, 137, 70, 175. There are 54 logical calls and 50 different bodies summed within folds for the mixture, compared to 15 and 15 for GRU. Hits change from 1,835 to 1,837, with 123 gains and 121 losses. Person average changes from 68.22% to 68.36%, the minimum person from 42.23% to 51.39%, and minimum class recall from 30.00% to 28.33%. Loss decreases from 1.31295 to 1.15165. The prespecified three-part criterion fails.

[未解决 / 纯概念] Stable benefit across tasks is unestablished. Both tasks are public and folds reuse training subjects. An improvement relative to the same untrained architecture does not establish an advantage over another starting architecture. The two results do not isolate sensor position, sampling rate, class mix or protocol as a cause.

## Reproduction

Use a Linux CPU host, Python 3.12, NumPy 2.3.5, Torch 2.16.0+cpu and the same source and task dependencies. Preserve UTF-8 and LF. Use new absolute paths outside the checkout. Historical HAR archive SHA-256 is `c00b803081a5c797cd5e4b83700a9810b38d53d9d84e01917e090e1fdbc81031`. For DSADS use [UCI](https://doi.org/10.24432/C5C59F) and [data.zip](https://archive.ics.uci.edu/ml/machine-learning-databases/00256/data.zip). For MHEALTH use [UCI](https://doi.org/10.24432/C5TW22) and the [dataset archive](https://archive.ics.uci.edu/static/public/319/mhealth+dataset.zip). Their digests are checked by reproduce.sh. The plans credit the source datasets and describe feature transformations. No participant rows or checkpoint payloads are shipped here.

From the Hepta source root export HAR_RUN, HAR_ZIP, DSADS_ZIP, MHEALTH_ZIP, OUT and the absolute path TRANSFER to this directory. Build a new HAR_RUN only if the original HAR run is unavailable.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2
mkdir "$HAR_RUN"
python3 -m tools.hcsn.event_encoder_task_20261228.data --archive "$HAR_ZIP" --output "$HAR_RUN/data"
python3 -m tools.hcsn.event_encoder_task_20261228.run_suite --data "$HAR_RUN/data" --output "$HAR_RUN/run" --device cpu
python3 -IB "$TRANSFER/har_review.py" "$HAR_RUN" > "$HAR_RUN/run/review.json"
sh "$TRANSFER/reproduce.sh"
```

[已实现] reproduce.sh consolidates separate invocations and is syntax checked. The two DSADS exploratory scripts pin this run's metadata including timings. For fresh runs repin.py creates separate copies with explicit local hashes after numerical review. Replaying the original hashes reproduced both scripts, decisions, results and cost report exactly. New timing and output pins must stay separate.

[已验证] DSADS frozen decisions `6ff4780a327d79ca376055f23a647b057c0d9942f980f9a5b6e15dd180e55fbe`. MHEALTH plan `08e2dcc7501ea2076d0c48035724f4cf1fc1d293c575e51acfa6d5a1280bdb39`, frozen heads `e5b30bdd39a1fd34cc14c32fcfaa56cbb0cdd4e6003e52234f4490ee8d26af33`, mixture decisions `3b3f4d9f7d380d359cdac83bebaaff36ec8897f5c28b5e8a06ff0a8e6d9977f3`. The MHEALTH selection command requires a fresh study without saved test outputs. Use review mode to verify existing selections.
