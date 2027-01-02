# DSADS portable weights, storage ablation

Select the two remaining folds of COMPACT F. Keep the nine affine signal
means and nine standard deviations in little-endian binary64. Quantize
only the 2,755 coefficients and biases. The primary candidate stores those
entries as binary32 and widens once to binary64 on load. Binary16 is a
diagnostic. Keep the order, features, normalization and fit unchanged.
Require zero changed decisions, all per-window gaps larger than twice
the perturbation estimate plus its numerical allowance inside the factor
of two, and matching decisions on a separate implementation before a
positive portability recommendation. This is an empirical acceptance
test on fixed inputs. The numerical allowance is 1e-11 on scores and
the test of the seven receiver positions uses absolute tolerance 1e-8.
No speed, new-data quality or production claim follows from these checks.

For an exact feature vector x, the absolute score perturbations are bounded
componentwise by abs(x) @ abs(delta W) + abs(delta bias). Log the maximum
of the floating estimate, actual differences, the number with margin,
changed predictions, gains and losses. Record the packed and expanded
model digests separately. Export only binary32 packets and diagnostics.
The compact store uses 11,164 bytes per model before envelope overhead.
The reader still materializes a 22,184-byte view.

| Fold | Prior raw affine SHA-256 | Prior decision SHA-256 | Hits |
|---|---|---|---|
| 2 | 3d31b0fd56d8088a1f3aaaf17ce25c77872fc2ada9fe6699a168c274d9c67f23 | 147735417b78db50458575038a5a08b4451a9717d650a6383c1af5bd1fe6bd37 | 1688 |
| 3 | cee0d1768cd6d1d53dc6e903cb0d3e7b31631897763b3ac22691c9842da9cd20 | 3092f95f42dd388ed7ca68ddad0d3d657e0e44fb1ffcc691b9176e5e4f225e0d | 1541 |

Derived from Barshan and Altun, Daily and Sports Activities, UCI
10.24432/C5C59F under https://creativecommons.org/licenses/by/4.0/.
Transforms and data order follow the previously observed folds.
