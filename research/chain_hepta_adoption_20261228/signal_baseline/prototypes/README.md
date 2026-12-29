# Fixed signal model with training-only prototypes

This is an exploratory cost and quality control on the two public held-person
experiments. The previous three-path allocation fixed the trained and initial
bodies. Here inference uses no neural encoder. Each arm was fixed before its
first scores were collected on these inputs. Earlier results on the same
people informed the design. This is not a fresh generalization study.

## Data flow

Use the original public DSADS torso or MHEALTH left ankle windows and their
unchanged labels, subject numbers and ordering. Preserve the original
adjacent pairs of subjects for test and the next pair for validation. Fit
only with the remaining people and do not select a checkpoint or tune a
coefficient by validation scores. Prior standardization followed by clipping
and float32 conversion matches the original test input bytes.

After the nine historical channels, append three triad magnitudes in this
normalized space. The 234 signal descriptors are 12 means, 12 log standard
deviations, 12 log RMS first differences, 72 log spectral band amplitudes,
60 normalized lag moments and 66 pairwise standardized moments. Standardize
and clip these descriptors on the fitting population. Average up to six
contiguous groups per available training subject and activity. The resulting
centres and standardization parameters form part of the model. Treat them
as data-derived artifacts under the applicable input permissions.

For squared distance per coordinate d to each centre, compute
0.5 (exp(-d) + exp(-4d)). Standardize each kernel column and regress
mean-centred one-hot targets with penalty 0.01 times the training count.
Fold kernel centring and scaling into the readout. This yields just a
coefficient matrix and one intercept vector after kernel evaluation.

## Checks

Local use requires a NumPy archive containing x, y, g and k as in the
original public study. The output file must be new.

```sh
python3 -IB compact.py path/to/windows.npz output.json
mkdir trained
python3 -IB members.py path/to/windows.npz trained 4
```

Use 4 folds for DSADS and 5 for MHEALTH. The independent public adapters
sports.py and motion.py run without the private experiment environment and
retrieve only the matching UCI archive. The code requires the frozen archive
digest and writes sports.json or motion.json. Confirm that records are
present before using a result. Each exported fold in model.bin contains two
9-entry normalization vectors, two 234-entry feature vectors, a K by 234
prototype matrix, a K by C matrix and C bias entries. All arrays are
little-endian float64 in C order. Pin the manifest separately at use.

| Task | Correct windows | Macro change | Minimum person change | Minimum class recall change |
|---|---|---|---|---|
| DSADS | 6,690 / 9,120 | +4.035 pp | +9.298 pp | +12.708 pp |
| MHEALTH | 2,230 / 2,681 | +14.853 pp | +26.295 pp | +25.417 pp |

Changes compare to the frozen GRU comparator in each previous study.
Both local and Colab executions agree in each of nine folds on window
input digest, prediction digest, group counts, model dimensions and
validation hits. These are two executions on the same public populations.
The group minima do not imply improvements for every person or activity.
No inference that a particular neural body has improved follows from
the fixed signal readout.
