# Fixed signal baselines on held-out people

[已验证] The existing HAR transfer study compared learned bodies. This separate check asks what a small hand-engineered feature map and a fixed linear head can do on the same two follow-on tasks. The design was fixed after observing the previous neural results. It does not use new blind data. See PLAN_ZH.md for the complete rule. A separate fold uses different people for training, validation and testing. No validation subject was moved into training.

| Public task | Windows | Mean and standard deviation | Spectrum and covariance | Equal-person accuracy, spectrum | Worst recall |
|---|---:|---:|---:|---:|---:|
| DSADS, torso | 9,120 | 3,494 | 6,141 | 67.34% | 11.46% |
| MHEALTH, ankle | 2,681 | 1,630 | 2,039 | 75.89% | 25.97% |

[已验证] The middle columns are correct held-out windows. Relative to the moments-only baseline there were 2,859 gains and 212 losses on DSADS, and 460 gains and 51 losses on MHEALTH. The fixed spectrum method was −0.05 and +8.63 percentage points relative to averaging the accuracies of the three initial GRU seeds, equally across people. The DSADS sign changes with the person omitted. All ten one-person omissions on MHEALTH were positive (+7.24 to +9.68 points). The older probability-averaged three-seed GRU got 6,322 and 1,835 windows right. Its subset mixture got 6,584 and 1,837. This is an aggregate comparison with the neural methods. The new method has a weaker worst activity than either ensemble on both tasks.

[已验证] The NumPy normal-equation path was compared with a separate trigonometric projection and an augmented least-squares solution. Test input bytes and the complete ordered integer prediction arrays agreed by SHA-256 across all nine folds for both views. Validation counts, per-class counts and per-person counts also agreed. MHEALTH additionally ran via Colab on the public archive. The DSADS cloud input check is separate from the descriptor run. A runtime reservation was released without dispatch and subsequent plans for the direct DSADS descriptor job did not get an account. The two local programs used the complete pinned archive and its frozen NumPy windows. Two partial downloads did not match the required archive and were excluded.

## Rebuild

Use Python 3.12 with NumPy, one BLAS thread, and a fresh directory for the outputs. The test used NumPy 2.3.5 locally and 2.4.6 on the remote MHEALTH check. First build the original transfer windows under the two study roots by following ../transfer. Each individual public script fetches a UCI archive. A short or unavailable download produces a status object, which is not a score. The local least-squares path only reads the prepared arrays.

```sh
set -eu
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -IB "$SOURCE/sports.py"
python3 -IB "$SOURCE/motion.py"
python3 -IB "$SOURCE/least.py" "$DSADS" "$MHEALTH"
```

[未解决 / 纯概念] Two fixed public tasks are insufficient to qualify a model for automatic adoption. The lowest class recall, independent consumption, host cost and previously unseen domains matter. These classifiers carry no deployment authority. No private weights or raw participant windows are bundled here.

Public datasets, UCI Machine Learning Repository
- [Daily and Sports Activities](https://archive.ics.uci.edu/dataset/256/daily+and+sports+activities)
- [MHEALTH](https://archive.ics.uci.edu/dataset/319/mhealth+dataset)
