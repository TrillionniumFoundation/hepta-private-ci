# Fixed-H HCSN: sealed five-seed PenDigits pilot

The [protocol](PROTOCOL.json) was fixed before this pilot's first real fitting
and published with commit `ccaabb0d4453510bca6dafca8fc5385127727dab`.
Its SHA256 is `386c2f2fb3e8bf538934b9939c2c7e6c9a1c9435155b739077403ade588cce7f`.
This is a new architecture/protocol, independent of the unresolved historical
normalized-BP execution request. Earlier fixed-L and readout outcomes were
known when this follow-up was designed.

## Executed result

All five seeds completed once on task-owned Colab CPU and their allocations were released.
The full saved-data audit passed 10,475 checks; fixed-checkpoint physics replay also passed.
Mean development accuracy was 54.6875% for joint HCSN and 60.6250% for the fixed reservoir.
See [RESULTS_REVIEW_ZH.md](RESULTS_REVIEW_ZH.md) for all endpoints and phase costs,
and results/ for the collected archives and independent audits.

## Question and fixed design

Does the new conservative fixed-wall temporal graph support actual task
training, and how do its fixed-feature head solvers compare with joint BP
and a same-dimensional fixed reservoir?

Seeds are 11, 29, 47, 71 and 101. Each uses the same predetermined 128 fit
and 256 development rows, selected from the pinned original PenDigits
fixtures. Each of eight original observations advances one step; no tenfold
repetition is used. The network has three cells, 16 active bins and four
refractory slots per cell, 72 controller parameters and a 70-parameter head.
Its six final Call/Risk features are standardized using initial fit features
only; those statistics remain fixed during joint training.

| Arm | Learned coordinates and rule |
| --- | --- |
| Initial | Common initial controller/head |
| Frozen HCSN CE | Fixed features, regularized CE/Newton head |
| Frozen HCSN Ridge | Fixed features, one-hot square objective, exact linear solve |
| Joint HCSN | Controller and head, 60 fixed Adam updates with full temporal VJP |
| Tanh reservoir CE | Six fixed recurrent features, same head dimension and CE solver |

These arms have different objectives or trainable spaces where stated. The
comparison is not a matched-parameter proof that all solvers solve the same
problem. Every seed and negative endpoint is retained. The development rows
were already exposed in previous research and are not an independent test
set. They do not select endpoints, hyperparameters, arms or seeds here.

## Data and reproducibility

The public source is [Pen-Based Recognition of Handwritten Digits](https://archive.ics.uci.edu/dataset/81/pen+based+recognition+of+handwritten+digits),
Alpaydin and Alimoglu (1996), DOI `10.24432/C5MG6K`, CC BY 4.0.
The transformed inputs preserve the original repository fixture values.
The preparation manifest pins the original archive, fixture members, all
selected row IDs, array types and payload bytes. No private checkpoint is
included. The official training file membership and five-feature transform
were independently checked in cloud preparation; the official test file
was not opened for this pilot.

UCI's eight coordinate points are resampled at equal arc-length intervals,
not supplied with their original physical timestamps. The fixed step here
is the network's declared model clock. This classification pilot therefore
does not measure an advantage on physically irregular-time observations.

`prepare.py` only decodes and selects inputs. `qualify_synthetic.py` checks
head gradients/HVPs, Newton stationarity, Ridge/RLS equivalence and the joint
CE chain on synthetic data. These qualification results are not real fitting.
`run_seed.py` executes one predetermined seed and preserves its trajectory,
parameters, endpoint logits, failure details, work counts and timing.

```bash
python tools/hcsn/fixed_upper_pilot_20261222/run_seed.py \
  --seed 11 --data tools/hcsn/fixed_upper_pilot_20261222/data \
  --out /tmp/hcsn-fixed-H-pilot-seed11
```

Use a fresh output directory. Scientific work has a 555-second budget and
45 seconds reserved for preservation inside the 600-second cloud profile.
Each new cloud request has one fixed identity; uncertain execution is
reconciled rather than automatically resubmitted. Results must be read from
the collected seed artifacts. This file makes no unexecuted quality,
training-speed, independent-test or hardware-energy claim.
