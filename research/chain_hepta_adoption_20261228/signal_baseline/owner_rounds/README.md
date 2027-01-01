# Partitioned training on a frozen feature map

[已实现] The frozen classifier from ../PLAN_ZH.md is a useful test of local computation, delivery volume and arithmetic reproducibility. A training owner in this experiment means a partition for one person inside a process. No independent site, secrecy for a participant's statistics, remote orchestration or incentive claim follows. The two public tasks were evaluated earlier. All emitted scores refer to the same data, never additional independent subjects.

## Normalization and readout

[理论可行] For two disjoint sets with counts n and m, feature means u and v and class probability vectors a and b, the common mean is u + m(v−u)/(m+n). Write each feature as its within-group deviation plus its group mean. Since each group's deviations sum to zero, the centered feature scatter of the union is the sum of the two centered scatters plus nm/(n+m) times (v−u)(v−u)ᵀ. Replacing the second factor by (b−a)ᵀ gives the corresponding correction to the cross-product of centered features and one-hot targets. This also proves equivalence for any finite merge tree by induction in real arithmetic.

Let D be the diagonal of feature scales after the frozen small-scale rule, S the combined centered scatter and T the cross-product. With N training rows, solve

    (D⁻¹ S D⁻¹ + 0.01 N I) B = D⁻¹ T.

The data term is positive semidefinite and the second term is positive definite. Thus the solution is unique in real arithmetic. The prediction uses ((x−u) D⁻¹) B plus the training class proportions. Given a positive top-two gap g in a reference score vector and component discrepancies at most e, the reference winner's lead after the change is at least g−2e. The recorded comparison checks 2e < g directly on each validation/test union, in addition to comparing prediction digests and counts. This observed inequality does not bound unobserved examples.

Related work, [Fed3R, ICML 2024](https://proceedings.mlr.press/v235/fani-24a.html), also uses closed-form ridge learning on fixed representations. The partition layout, signal features, normalization schedule and tests here belong to this experiment.

## Accounting

[已验证] The first path serializes each owner's time-point count, nine means and nine sums of squared deviations into 152 bytes. It returns two vectors of nine float64 values per owner. The second submission uses 8 × (1 + d + c + d(d+1)/2 + dc) bytes for d = 144 and c classes. It carries the count, means, counts by class, upper scatter triangle and the cross-product. The reference for uncompressed upload is one 125 × 9 float32 tensor and one int64 label per training window. Counts include the actual fixed numeric payloads for the training procedure, with the coefficient broadcast priced by field width. They exclude transport, identifiers, RTT, testing and model distribution. Forwarding and downlink are counted as once per destination with no multicast.

The first implementation uses owner statistics in two rounds. Reconstructing a centered input this way changes the order of floating-point additions. On DSADS only two of four test arrays reproduced the expected bytes. Test and validation labels agreed for every reduction. On MHEALTH test arrays agreed, although individual training coordinates differed in two folds. Consequently the original path does not meet a general requirement of input equality.

[已验证] The compatibility implementation forwards an 80-byte accumulator in the recorded contiguous source order, first for sums, then for squared deviations, with the mean forwarded between passes. It reproduces nine full arrays including training and validation bytes. Every fold uses the same training/test split as the original baseline, and three readout reduction orders. All validation and test labels agree with the reference in both the local and public Colab checks. The maximum score discrepancy was below 2 × 10⁻¹³ in the ordered check on both machines.

| Study | First path bytes | Ordered bytes | Ordered / raw | Serial owner steps per fold for normalization |
|---|---:|---:|---:|---:|
| DSADS | 1,712,256 | 1,760,256 | 2.1408% | 152 |
| MHEALTH | 2,966,880 | 2,970,080 | 8.1916% | 12 |

The counts sum one training procedure per fold. The three numerical order checks do not triple the communication estimate. These bytes were encoded in memory with calculated broadcast totals. The timer includes reference calculations. The ordering penalty can dominate on a wide area network. The compatibility path belongs in migration and independent audit. A new release should explicitly bind its normalization semantics before it is trained.

## Rebuild locally

Use the original two frozen windows.npz arrays from the preceding public studies. The direct spectral baseline projection and the independent trigonometric baseline projection must be in REF. Name the former sports_direct.json and motion_direct.json, and the latter sports_least.json and motion_least.json. Run from a new output directory using the CPU NumPy environment. Here SRC is the directory containing this README. RELEASE must be a new path. All paths are absolute.

```sh
set -eu
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -IB "$SRC/aggregate.py" "$MHEALTH/windows.npz" "$DSADS/windows.npz"
python3 -IB "$SRC/ordered.py" "$MHEALTH/windows.npz" "$DSADS/windows.npz"
python3 -IB "$SRC/bundle.py" "$RELEASE" "$DSADS" "$MHEALTH" "$REF"
python3 -IB "$SRC/read_heads.py" "$RELEASE" "$RELEASE" "$DSADS" "$MHEALTH" "$REF" "$SRC/.." > original.json
```

[已验证] V1 contains four DSADS frames. V2 appends five MHEALTH frames. The first four remain immutable. Every frame carries a 16-byte little-endian header (four-byte SHR1, task, fold, number of folds, number of classes, uint32 feature width and uint32 payload length). Remaining arrays are little-endian float64 in C order. They are the two raw-channel vectors, the two feature vectors, row-major coefficients and class prior. V1 is 98,016 bytes and V2 is 179,936 bytes. The independent reader uses trigonometric projections and no training calls. It revisits V1 after V2, compares held-out inputs, per-person and per-class counts and ordered predictions. A second copy can be scored by pointing only the first parameter to the received directory. The manifest directory stays fixed.

[未解决 / 纯概念] This layout is research data with external pinned manifests. It is not a protocol extension. It requires an explicitly agreed codec and feature definition. No admission, model upgrade authorization, privacy protection, active network result or settlement follows from this local build.
