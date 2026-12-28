# Integer PGP1 projection and recovery

`fast_projected_ridge.py` is a separate, opt-in research implementation of the existing `project` and `restore` interfaces. It takes a canonical PGX1 body for one through eight rows, with 48 features, the intercept and ten one-hot classes. It preserves the PGP1 header, increasing column choice, signed widths and field order. Use the original PGX1 merge rules after restoration. No runtime, distribution or admission path changes.

## Example and tests

From the module directory, with CPython 3.11 or newer and NumPy installed, use synthetic data.

```python
import numpy as np
import exact_ridge
import fast_projected_ridge as fast
import projected_ridge as reference

x = np.eye(8, 48, dtype="<f4")
original = exact_ridge.contribute(x, np.arange(8))
compact = fast.project(original)
if compact != reference.project(original):
    raise ValueError("projection changed")
if fast.restore(compact) != original or reference.restore(compact) != original:
    raise ValueError("recovery changed")
```

```sh
python3 -BO -m unittest -v test_fast_projected_ridge
```

From the repository root the package entry point is also available.

```sh
python3 -BO -m unittest -v tools.hcsn.pen_native_readout_20261228.test_fast_projected_ridge
```

## Exact pivot recurrence

Let A be the selected positive definite principal matrix with determinant d and adjugate H. Start with the empty matrix, d=1. A candidate column has existing cross terms u and diagonal a. Form w=Hu and e=ad−uᵀw. The bordered determinant is e. The Schur complement is e/d, so increasing-index selection skips exactly the dependent columns of the positive semidefinite Gram. Stop once the number of selected columns reaches the row count. A negative determinant is rejected.

For e positive, the new adjugate has upper-left block (eH+wwᵀ)/d, last column above the diagonal −w and final diagonal d. Multiplying these blocks by the bordered matrix gives e times the identity. All divisions are exact because the bordered adjugate has integer entries. The implementation checks each remainder. This recurrence touches at most the selected principal matrix and a candidate border during selection.

## Fewer target products

Let P be the selected indices, O their complement, A=G[P,P], X=G[P,O] and T=B[P,:]. The original reconstruction multiplies through A⁻¹. The pivot rows recover identically because AA⁻¹ is the identity. The corresponding Gram columns are their transposes. The remaining entries satisfy

    [G[O,O] B[O,:]] = (Xᵀ H / d) [X T].

Cancel the common divisor of d and all entries of XᵀH before forming the product. Evaluate only the upper triangle of G[O,O] by skipping columns preceding the current row of Xᵀ. The lower triangle is identical by symmetry. Divide every newly reconstructed integer by the reduced denominator and require zero remainder. Positive definiteness of A is checked by every leading determinant. With rank eight, 41 omitted columns require 861 distinct Gram entries and 410 target entries, in addition to the entries already carried by the wire.

The PGX1 upper-triangle index for zero-based i≤j is i(97−i)/2+j. It follows by subtracting the lower triangle from the first i rows of a 49-column matrix. The denominator 2 divides the product exactly. All matrix entries use Python integers including NumPy object-array products. The method uses no floating inference or tolerance.

## Compatibility and limits

Sending reuses the checked `exact_ridge._read` implementation behind `layout` to parse a PGX1 body once. This is a private dependency within the experiment. Revalidate it when the exact module changes. The sender runs the complete receiver and compares every recovered byte. The receiver checks the compact header, dimensions, length, increasing column indices, principal matrix, exact divisions and integer widths. It calls `exact_ridge.layout` on the complete restored PGX1 record, including the original minimal-width, range and sum checks. For stored entries and the mirrored lower half, the identities above establish integrality directly. No validation result is cached between calls.

The caller still verifies the original identity, origin, row assignment and authorization independently. The format exposes sufficient statistics and includes no privacy protection. Work and message size vary with rank, input distribution and integer widths. There is no general speed guarantee or network throughput claim. A CPU comparison must measure both the sender including its self-check and the receiver on matching inputs.
