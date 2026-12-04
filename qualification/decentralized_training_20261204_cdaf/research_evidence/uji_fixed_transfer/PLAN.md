# Frozen transfer evaluation on UJI digit samples

This is a single evaluation of four immutable PenDigits checkpoints on an
external public handwriting dataset. It performs no fitting, editing, teacher
query, temperature calibration, candidate selection or GPU work. It does not
claim a secret future cohort, real AI-agent users, or proof of learning from
those users. The UJI data has not been downloaded or evaluated in this branch
when this plan and its implementation are sealed.

## Primary data facts and task definition

Official source: https://archive.ics.uci.edu/dataset/160/uji+pen+characters

DOI: https://doi.org/10.24432/C5731G . Attribution: D. Llorens, F. Prat,
A. Marzal and J. Vilar (2007), UJI Pen Characters, CC BY 4.0.

The official page identifies eleven writer files, `UJIpenchars-w01` through
`UJIpenchars-w11`, with two examples per character. Its coordinates increase
rightwards and downwards. Character identity is the quoted `.SEGMENT` character;
the separate 35-class `.COMMENT` label merges digit zero with lowercase and
uppercase letter o. Therefore this protocol takes **only literal segment
characters `0` through `9`**, with digit labels 0..9, and excludes letters.
It expects exactly 220 samples: twenty for each of eleven writers, two per digit.

All eleven writers form one external evaluation cohort. No UJI writer or sample
is used for training, validation, selection or a random split. Identity is scoped
to `(UJI dataset 160, original writer filename)` and is not linked to PenDigits
source-group tokens. Report the complete cohort, never a favorable subset.

The dataset is approximately 282.3 KB compressed according to the official page.
Download only the linked official archive:
https://archive.ics.uci.edu/static/public/160/uji%2Bpen%2Bcharacters.zip

Require a ZIP no larger than 1 MiB and a total expanded size no larger than 4 MiB.
Read members in memory, require exactly one file for each named writer, and
hash the archive and members before model evaluation. Reject malformed segment
boundaries, unclosed pen strokes, noninteger coordinates, a zero-length complete
trajectory, or unexpected sample/character counts instead of adapting the task.

## Frozen model identity and provenance

| Model | SHA256 |
|---|---|
| Original | `2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74` |
| Ridge seed 17 | `3ed3db2c13fecc2cb29584bbbdde982abca75457593eb5942a1b09c920953411` |
| CE seed 17 | `62da56b145c3502626cee28bf259aec90a75945262bf28f33143c71c2ce48335` |
| LDA seed 17 | `50a6a076fd5fe97d628f04cae6d4979fb476fdac711bc3888f6a0ddfc887cfa3` |

The original checkpoint's 610 learned F32 parameter words match the exported
`phase` state in the repository's pinned `gpu_pen/gpu_result.json` bit for bit.
At source commit `bba0205d677fb42bbecf570df7d08dc55883b30b`, `direct_bias/study.py`
reads only the hash-pinned PenDigits archive; `gpu_pen/experiment.py` initializes
the model randomly and fits its readout and 64 Adam updates using only the
PenDigits training arrays. Its official PenDigits test data was repeatedly
scored, so that old test is historically exposed. The later three heads were
also fitted on PenDigits training features. The inspected training and export
path has no UJI input. This source-and-artifact link is recorded separately in
`../pen_training_provenance/RECEIPT.json`; it is not an attestation of every
possible historical action outside that path.

## Exact preprocessing reuse and unresolved orientation

The `transform_paths` body in `preprocess.py` is extracted **literally** from
the previously executed source-group probe, and its block hash is recorded.
It concatenates strokes in their recorded order, preserving repeated points,
interpolates eight equal-arc-length points including endpoints, floors the
interpolated coordinates, normalizes each sampled coordinate axis to 0..100,
then uses nearest-even integer rounding. A constant axis stays zero. This same
block independently matched every original PenDigits row uniquely within one
quantization unit; it is not claimed to reproduce the original author's entire
implementation exactly. The representation connects pen-up stroke boundaries
because the existing PenDigits input has no pen-up channel.

UJI's downward Y direction is explicit in the primary documentation. PenDigits'
primary metadata inspected here does not explicitly certify its Y direction.
Accordingly, fix **two sensitivity arms before any UJI prediction**:

1. `as_stored`: use the original X and Y coordinates.
2. `y_reflected`: replace Y by negative Y before passing the path through the
   exact same transform. The subsequent normalization removes its translation.

Every candidate is evaluated under both arms: eight forwards in total. Do not
pick the better direction, select different directions per writer/model, or
pool scores across directions. There is no certified primary alignment arm.
Conclusions may describe each arm and relative comparisons that hold in both,
while the axis ambiguity remains an explicit limit. No preprocessing choice
may change after observing a UJI prediction or score.

## Evaluation, failure and budget

Pass only the sixteen transformed coordinates to the complete existing C F32
model forward. Labels and writer names never enter the model. Require finite
logits, unchanged checkpoint hashes/prefixes, and feature-bit equality across
all four heads within each orientation. Save transformed input hashes and all
F32 outputs. For each arm report every model's correct count, accuracy, NLL and
multiclass Brier, by writer and pooled. For each candidate report paired old
errors fixed and old correct predictions broken against both original and CE
references, with worst and median writer differences. Eleven writers with
twenty records each are not 220 independent users; no population significance
claim or independent-example bootstrap is made.

The plan, preprocessing, runner, model identities and provenance receipt hashes
are locked before archive download. The runner creates a single access marker,
refuses to overwrite outputs, and preserves failures. Format/size/count failure
produces an inapplicable result without model scores. It will not trigger a
format or parameter search to rescue the experiment.

One CPU process, one BLAS thread, zero teachers, zero accelerators, no optimizer.
Use a 20-second process CPU limit, with 30-second bounded download timeout;
combined model-probe CPU use including the preceding historical diagnostic must
stay below 60 seconds. Record CPU, child CPU, wall time and exact timing scope.
Download latency, research and report writing are not training speed evidence.
