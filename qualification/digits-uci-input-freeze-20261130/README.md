# Official UCI digits input freeze

This package downloads and validates public inputs only. It loads no model and computes no predictions.

The original UCI optdigits.tra partition is reserved as the new final evaluation pool for this experiment. All 1797 optdigits.tes rows must equal the already used scikit-learn 1.8.0 arrays exactly, including labels and order. SOURCE_PLAN.json records the filtering rules before downloads: exclude any tra pixels matching any of those 1797 images regardless of label; deduplicate identical tra pixels by first source row; refuse conflicting labels.

UCI states that 30 people supplied the original training partition and 13 different people supplied the test partition. This is source-provided partition metadata; the numeric files do not contain per-row writer IDs.

Sources:
- https://archive.ics.uci.edu/dataset/80/optical+recognition+of+handwritten+digits
- https://archive.ics.uci.edu/ml/machine-learning-databases/optdigits/optdigits.names
- https://scikit-learn.org/1.8/modules/generated/sklearn.datasets.load_digits.html

Attribution: Alpaydin, E. and Kaynak, C. (1998), Optical Recognition of Handwritten Digits, UCI Machine Learning Repository, DOI 10.24432/C50P49. The UCI page lists CC BY 4.0.

DOWNLOADS.json retains source URLs, HTTP metadata, byte sizes and hashes. INTEGRITY_REPORT.json contains the actual counts and equality results; EXCLUSIONS.json retains every excluded row. UCI_FINAL_ROWS.json contains the entire retained pool. The native experiment must freeze candidate selection on its existing development set before scoring this pool. If no development candidate passes, this pool must remain unscored.
