# Three-participant affine readout

Run with Python 3.12 and the standard library. No training examples, labels, NumPy installation or external services are needed at the aggregator.

```sh
python3 -ISBO test_solve.py
# From a fresh input directory with the four files below
python3 -ISBO /path/to/solve.py
```

The fixed order is participants 2, 3 and 4. All must have used the same feature definition, transform and class order. The caller checks participant identities, expected counts and artifact digests against an independently supplied plan. A feature summary alone cannot establish which transform the sender actually used.

|Input|Encoding, little endian|Bytes|
|---|---|---:|
|header.bin|Nine channel means followed by nine scales in binary64|144|
|p2.bin, p3.bin, p4.bin each|One unsigned 64-bit count, then binary64 means of 144 features and 19 class indicators, the 10,440 upper-triangle entries of the centered feature Gram matrix in row order and 144 × 19 centered feature-to-class products in row order|106,720|

The aggregator reads 320,304 bytes. A header sent to three contributors would count as 432 bytes in a communication ledger. This process reads it once. The header is copied into the model without modification.

## Arithmetic

Merge the summaries in order (2,3), then 4. For counts n and m, let d and e be the second group's feature and label means minus the first group's means. Shift the first means by the respective differences times m/(n+m). Add the centered Gram matrices and correct by nm/(n+m) times the outer product of d with itself. Correct the summed cross products analogously with d and e. The two components of each outer product are multiplied before applying the count factor.

For pooled count N and centered matrices G and C, use the diagonal feature scales D obtained from population standard deviations. Replace any scale below 0.000001 by 1. The solver factors A = D⁻¹GD⁻¹ + 0.01 N I using Cholesky once and solves AZ = D⁻¹C for all 19 classes. The affine weights are W = D⁻¹Z. Subtract the mean feature vector times W from the mean label vector to obtain the intercept. A finite valid Gram matrix is positive semidefinite in exact arithmetic and positive regularization makes A positive definite. This implementation uses binary64 operations and compensated inner sums. Different factorization and summation methods can differ after rounding. Check the emitted identity against the intended reference separately.

## Output and checks

The command creates model.bin exclusively in the working directory, flushes the file, synchronizes its descriptor and reads it back. Use a fresh directory on each run. This is a local file operation with no publication or activation protocol. The 11,164-byte model contains the transform followed by 144 × 19 binary32 weights in feature-major order and 19 binary32 intercepts. Expansion retains the transform and widens these rounded coefficients to binary64, yielding 22,184 bytes.

A single JSON line gives subjects, counts, n, input_bytes, bytes and SHA-256 digests head, statistics (three in participant order), packed and expanded. The residual is the maximum absolute entry of AZ − D⁻¹C. The packed_residual uses the same equation with Z reconstructed as D times the rounded weights. Neither residual measures classification errors. The max_rounding field covers the largest absolute change to any weight or intercept at serialization.

The synthetic tests exercise a known positive definite system and a three-party fit with 1,140 samples per participant represented by weighted rows. An independent reference solves the active features in original coordinates by exact rational elimination from uncentered moments. It includes a constant feature, a low-variance feature, correlated features and uneven class frequencies. The test compares the entire output file against the reference after conversion to binary32, including the intercept and the last weight position. These functional checks do not establish the accuracy of any real model or guarantees about data removal.
