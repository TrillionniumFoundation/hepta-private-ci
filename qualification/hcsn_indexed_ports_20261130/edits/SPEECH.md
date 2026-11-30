# Speaker-held-out class addition with temporal speech features

The UCI Spoken Arabic Digit corpus consists of sequences of 13 MFCCs per frame. We used the authors' official 66-speaker, 6,600-utterance training and independent 22-speaker, 2,200-utterance test split. Each candidate uses 16 labels per incoming class and eight anchors per base class. Chronological summaries are the means of the 13 coefficients over each of four equal-duration intervals plus 12 global standard deviations. A frame-permutation perturbation keeps the observations and utterance duration intact. Each of 12 seeds is run in both class-arrival orientations.

| Model | Chronological, new/old | Shuffled, new/old |
|---|---:|---:|
| Exact boundary QDA at 50% shrinkage | 94.44% / 88.11% | 75.15% / 61.07% |
| Linear discriminant | 92.81% / 86.56% | 74.48% / 61.68% |
| Training-selected shrinkage | 93.95% / 87.89% | 75.19% / 61.53% |
| 64-wide price BP at 200 iterations | 90.18% / 82.03% | 66.31% / 46.35% |

The fixed quadratic network reached the paired one-percentage-point joint-BP threshold on both new and old accuracy in all 24 fits for each encoding. For chronological data its largest score residual against the ordinary dense Gaussian oracle, after removing a class-common offset, was 1.99e−13. Every predicted class agreed. The original sequence order contributes strongly to the fixed four-bin input representation. The resulting classifier is applied to those utterance summaries. There is no claim of raw-waveform to spike training or natural audiovisual pairing.

Post hoc capacity controls keep the same data, parent-building rules and class order. At width 92 with 800 BP iterations, price and ReLU banks achieved 90.58/84.18% and 91.16/86.20%. At width 120 with 800 iterations these values were 90.70/85.34% and 91.61/87.27%. The QDA model remained within the paired two-endpoint threshold in 23, 21, 21 and 19 of 24 fits, respectively. Ordinary degree-two kernel ridge had 94.70% new accuracy and 82.32% old accuracy. The simple Gaussian classifier with the same sufficient statistics yields the same decisions as its exact boundary realization; speed and statistical advantages exclusive to a neural architecture cannot be inferred.

The source data SHA-256s are cecd3ee9951658e5391f0342e9b6467ba7c0e7ecff5c9012b9c1ed9f81b97bc6 (training) and de40eac66ce18fca8924bad592002ee7ef646fc84d48b065ce21ac9f88946922 (test). The fixed speech protocol was committed at eaa4e0347564f814c81c7a601c4f60c1b4e4ec31. Extract Train_Arabic_Digit.txt and Test_Arabic_Digit.txt from the UCI archive. Set HCSN_EDIT_DATA to that directory and run speech.py, followed by speech_controls.py from the results directory using the equivalent file arrangement. The 48 principal fits and correctness digests are in speech_trials.json.gz (SHA-256 0658a15625a3deae40a1ba05c3e6e30e4d36fc32224afabd6ece7b36a8bcf387). The fixed protocol and capacity controls used the public source archive cached in the workspace.

Data-provider source and split documentation: https://archive.ics.uci.edu/dataset/195/spoken+arabic+digit and https://www.archive.ics.uci.edu/ml/machine-learning-databases/00195/documentation.html.
