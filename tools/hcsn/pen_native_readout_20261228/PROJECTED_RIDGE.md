# Exact small Pen ridge contributions

Research only. This optional encoding applies to trusted PGX1 moments of one to eight
rows with the 48 Pen features, one intercept and ten one-hot targets. No solver,
model activation, networking or production policy is changed. Keep the original
assignment and separately verified PGX1 identity. Reconstruct PGX1 before merging.
This is lossless and offers no confidentiality or protection of per-example data.
Use only where disclosure of these moments is already permitted.

## Identity

Write X for the integer-scaled design and Y for the targets. G = XᵀX and B = XᵀY.
The intercept ensures positive rank. Let P be an increasing list of independent
columns of X spanning all columns. A zero diagonal in the positive semidefinite
Schur complement means zero residual norm. The encoder skips it. Fraction-free
elimination divides each update by the previous pivot, starting with one.
By the bordered minor identity these divisions are exact. At most n pivots are needed.

For U = X[:,P], the matrix U(UᵀU)⁻¹Uᵀ is the orthogonal projector onto the column
space of X. Left multiplication by Xᵀ absorbs this projector. Thus

    [G B] = G[:,P] (G[P,P])⁻¹ [G[P,:] B[P,:]].

Recovery uses a common integer denominator and exact division. The sender compares
the recovered bytes with its original. Validity of a particular partition and
independent agreement with a complete reference remain separate checks.

## PGP1 layout

All integer fields are little endian. The fixed ten-byte header comprises ASCII
PGP1, the row count (u16), PGX1 exponent, Gram width a, target width b and
rank r (four u8). Append the r column indices (u8). Emit the r rows of G in
index order, omitting in each row the columns of earlier pivots. Emit the r rows
of B in the same order. Entries are signed using the unchanged widths.
Total size in bytes is 10 + r + a(49r − r(r−1)/2) + 10br. With r = 8,
a = 7 and b = 4 this yields 2,886 bytes against 10,544 for PGX1. Rational
arithmetic and the sender round trip cost CPU. Measure both before choosing
this over sending PGX1 directly.

## Reproduce

Run `python3 -B -m unittest -v test_projected_ridge` here with Python 3.11 and
NumPy. Tests cover every possible small rank and row count, dependent columns,
mixed labels, exact integer reference products, binary32 range and regrouping.
This experiment makes no claim about how much information a sum reveals,
end-to-end throughput, or a change in native readout quality.
