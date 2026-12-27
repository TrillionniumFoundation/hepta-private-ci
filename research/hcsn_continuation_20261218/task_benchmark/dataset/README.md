# UCI HAR: frozen official source and subject split

This directory publishes preparation code, frozen source identities, subject
partitions and verification evidence for the six-class UCI Human Activity
Recognition Using Smartphones dataset. The unstandardized NumPy package and
original metadata were retained in task-owned data directories; the 43.47 MB
package and downloaded source documents are regenerated from the pinned official
archive rather than committed to Git. This directory contains no training result.

The source is the [official UCI dataset 240 page](https://archive.ics.uci.edu/dataset/240/human%2Bactivity%2Brecognition%2Busing%2Bsmartphones)
and its [official download](https://archive.ics.uci.edu/static/public/240/human%2Bactivity%2Brecognition%2Busing%2Bsmartphones.zip).
Dataset citation: Reyes-Ortiz, Anguita, Ghio, Oneto, and Parra (2013),
*Human Activity Recognition Using Smartphones*, UCI Machine Learning
Repository, DOI [10.24432/C54S4K](https://doi.org/10.24432/C54S4K).
The archive also requests the Anguita et al. ESANN 2013 paper citation;
the original request is preserved in `UCI_HAR_README.txt`.

## Package and preprocessing

`uci_har_official_v1.npz` is 43,466,769 bytes, with SHA256
`9603bf9a53b8b5f4073d669b0d7737309cb75841a4a61ef21ca8c92a3d21aa34`.
It was independently prepared locally and on the configured HeptaRuntime
`rog` host. Both preparations produced identical archive, member, array,
and package hashes despite different Python and zlib versions. The runtime
process completed with exit code zero; `runtime_receipt.json` retains its
original job identity and durable terminal result.

| Array | Train shape | Test shape | Encoding |
| --- | --- | --- | --- |
| `signals_*` | 7352 × 128 × 9 | 2947 × 128 × 9 | float32 |
| `features_*` | 7352 × 561 | 2947 × 561 | float32 |
| `y_*` | 7352 | 2947 | int64, classes 0–5 |
| `y_original_*` | 7352 | 2947 | int64, original classes 1–6 |
| `subject_*` | 7352 | 2947 | int64, original subject IDs |

The benchmark uses `signals_*`. Each window has 128 time samples and nine
channels in this fixed order: body_acc_x, body_acc_y, body_acc_z,
body_gyro_x, body_gyro_y, body_gyro_z, total_acc_x, total_acc_y, total_acc_z.
The separately retained 561 engineered features are not a time axis.
The original inertial windows already include the authors' filtering and
windowing; “unstandardized” describes this preparation stage and does not
mean unprocessed continuous sensor recordings.

Preparation preserves official row order and every window. It parses decimal
text as float64, casts signal and feature arrays to little-endian float32,
and stacks signal channels last. It fits no normalization or model, performs
no shuffling or imputation, and preserves original labels alongside their
zero-based counterparts. `dataset_manifest.json` records all ten array
identities and all 28 used source-member SHA256 hashes.

## Frozen subject partition

`subject_split.json` is the authoritative subsequent validation protocol.
The preparation manifests preserve the earlier state before validation was
selected; their `validation_selection_pending` field is historical.

Sort the official training subjects in ascending order. Subjects at
zero-based indices satisfying `i % 5 == 4` form validation. This rule was
frozen before training and uses neither label frequencies nor model results.

| Subset | Subjects | Windows |
| --- | --- | ---: |
| Training | 1, 3, 5, 6, 8, 11, 14, 15, 17, 19, 21, 22, 25, 26, 27, 28, 30 | 5,962 |
| Validation | 7, 16, 23, 29 | 1,390 |
| Official test | 2, 4, 9, 10, 12, 13, 18, 20, 24 | 2,947 |

These subject sets are disjoint. Random splitting of the overlapping windows
is not part of this protocol. The frozen benchmark runner must compute a
separate mean and population standard deviation for each channel over all
time samples of the 5,962 training windows, floor each standard deviation
at 1e-6, and reuse those statistics for all models and all subsets. It must
save the fitted statistics in run artifacts. This data package has not
computed or applied those statistics.

## Source identities and verification

| Source | Bytes | SHA256 |
| --- | ---: | --- |
| Outer official ZIP | 61,005,872 | c00b803081a5c797cd5e4b83700a9810b38d53d9d84e01917e090e1fdbc81031 |
| Inner UCI HAR Dataset.zip | 60,999,314 | 2045e435c955214b38145fb5fa00776c72814f01b203fec405152dac7d5bfeb0 |
| Original README.txt | 6,304 | eaee53f45825f349681a1a1b92a997a0082648f9b5bf93ddb3290caeede4b3a8 |

`verify_dataset.py` independently reparses every label and subject ID,
checks all source-member and array hashes, checks the frozen partition and
its ordered index hashes, and compares 288 signal/feature cells against
directly parsed original text to check row, time, and channel alignment.
`dataset_integrity.json` records the successful local and runtime comparison.
All ten arrays are finite. This is data-integrity evidence, not a learned
accuracy or performance result.

To reproduce from the repository root, using only Python and NumPy:

```sh
python -B research/hcsn_continuation_20261218/task_benchmark/dataset/prepare_uci_har.py \
  --cache-dir /tmp/hcsn-uci-har-cache \
  --output-dir /tmp/hcsn-uci-har-reproduction \
  --expected-outer-sha256 c00b803081a5c797cd5e4b83700a9810b38d53d9d84e01917e090e1fdbc81031
cp research/hcsn_continuation_20261218/task_benchmark/dataset/subject_split.json \
  /tmp/hcsn-uci-har-reproduction/subject_split.json
python -B research/hcsn_continuation_20261218/task_benchmark/dataset/verify_dataset.py \
  --cache-dir /tmp/hcsn-uci-har-cache \
  --dataset-dir /tmp/hcsn-uci-har-reproduction
```

The original archives remain in task-owned caches. No GPU was allocated,
no large dependency was installed, and no other runtime task was modified.

## License observation

The current official UCI page labels the dataset **CC BY 4.0**. The downloaded
November 2013 README also contains the sentence “Any commercial use is
prohibited.” These source statements differ. `license_observation.json`
records both; this preparation makes no claim to have adjudicated commercial
use rights. The preparation script preserves the original README byte for byte,
including its non-UTF-8 text encoding; the published hash identifies that
downloaded file.
