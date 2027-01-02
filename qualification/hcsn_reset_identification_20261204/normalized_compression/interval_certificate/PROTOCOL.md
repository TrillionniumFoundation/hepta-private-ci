# Independent directed-Decimal certificate protocol

This code and protocol must be sealed before the new compressed candidate table is produced or read by this verifier author. The already published 257-atom fine reference is known from prior stationary qualification; the new candidate has not been read. There is one candidate, no LP call, no optimizer and no selection among candidates in this verifier.

## Exact objects and inputs

The two operators are
F_c(u)=sum_j exp(l_j-u*q_j)*f_jc / sum_j exp(l_j-u*q_j),
with the corresponding real input derivative -Cov(f_c,q). Every stored binary64 log weight, slope and feature is interpreted as its exact dyadic real value, using Decimal.from_float without preliminary rounding. All stored log weights must be finite, so stored atoms have strictly positive real exponential weights. Zero-weight atoms must be absent. Require q,f in [0,1], a nonempty support and exactly three feature columns.

Files in the new isolated task directory:
- reference.npz: original normalized_flux/arrays.npz, SHA256 36192439c6d11a3162274350f906371d472e80d579c66b59bca46a01422b7fb0; keys fine_log_weights, fine_slopes, fine_features.
- candidate.npz: the sole new normalized_compression/arrays.npz; keys compressed_log_weights, compressed_slopes, compressed_features. Its SHA256 is entered in INPUT_CONTRACT.json after the one frozen producer has finished and before certificate execution.
- INPUT_CONTRACT.json contains these two filenames and SHA256 values plus provenance. It does not change source, precision, nodes, gates or algorithms.
- SOURCE_SEAL.json hashes this protocol, certify.py, SOURCES.md and INPUT_CONTRACT.example.json before candidate production.

NumPy is used only to decode NPZ binary64 arrays. All mathematical evaluation, enclosures and gate decisions use Python standard-library Decimal. The verifier imports no producer numerical function and invokes no LP or training.

The reference and candidate each must contain exactly one refractory atom with q=0 and feature (1,0,0), with identical exact log weight. This preservation check is separate from the numerical uniform-error bound. A positive log-weight table alone cannot prove how the producer handled an earlier LP vector; the producer's no-clipping history remains separately auditable.

## Frozen node set and gates

Use exactly 6701 rational decimal nodes u_k=-40+k/100, k=0,...,6700, constructed exactly. The entire closed interval is [-40,27]. The gap is exactly h=0.01.

For each of three coordinates retain outward enclosures of both kernels' values and real-u derivatives, and of their differences, at every node. Let B0 and B1 be the largest certified absolute nodal error bounds by coordinate. Add the exact interpolation tails:
- h^2/16 = 0.00000625 for values;
- 7*h^2/64 = 0.0000109375 for derivatives.

Both resulting uniform bounds must be <=0.00002 in all three channels. This is a new fixed-finite-kernel compression gate; it does not alter the prior independent fine-kernel/BVP 1e-5 gate. It does not certify continuous physical accuracy.

## Arithmetic enclosure contract

Use precision 50, exponent bounds [-999999,999999], separate ROUND_FLOOR and ROUND_CEILING contexts for every addition, subtraction, product and division; use explicit context methods rather than implicit default-context arithmetic. Binary64-to-Decimal conversion is exact.

For each exact node u and atom:
1. Bound u*q downward and upward.
2. Bound l-u*q by subtracting the upper/lower product in opposite order.
3. Decimal.exp is documented as correctly rounded with ROUND_HALF_EVEN, regardless of a requested FLOOR setting. Evaluate the lower and upper logit endpoints in a HALF_EVEN context and widen with next_minus and next_plus in precision-50 contexts. The lower exponential endpoint may be replaced by max(0,lower), using known positivity.
4. Sum positive exponential, q-weighted, f-weighted and f*q-weighted moment intervals with directed operations. Precomputed f*q products themselves get directed enclosures.
5. Divide positive moment intervals by the positive denominator interval, rejecting any nonpositive lower denominator.
6. Evaluate F'=F*E[q]-E[f*q] with nonnegative product intervals and opposite-endpoint subtraction.

All gate constants are exact Decimal literals. Use upward rounding for final bounds. copy_abs/copy_negate and ordinary exact comparisons avoid accidental default-context rounding of endpoint magnitudes. Record context flags and exceptions. Overflow, underflow, invalid operations and division by zero are fatal rather than silently discarded.

Two small analytic arithmetic controls are part of the one run: a single atom at three declared inputs has constant features and zero derivative, and a two-atom equal-weight kernel at u=0 has specified exact means and covariance derivatives. These are interval implementation controls, not new physical benchmarks or candidate-selection experiments.

## Execution, completeness and archive

One ordinary-account ROG CPU process, one numerical thread, cap 600 seconds, no packages, no GPU. No retries or precision/grid changes after candidate inspection. Compile-only checking before seal is allowed; no candidate numerical execution occurs before the seal.

Save exact parameter Decimal strings, input hashes, source/seal identities, every node enclosure, per-coordinate maxima and locations, all gates, warnings, exceptions, Decimal/libmpdec/Python/NumPy versions, CPU and wall time. Node records are JSON lines in deterministic gzip members of 100 nodes (last member may be shorter). Each complete member is flushed and fsynced; progress records the number of committed nodes and committed bytes. A hard timeout is incomplete and cannot pass. All failed gates are retained; no early exit on a merely large numerical difference.

A complete run writes results.json and node_bounds.jsonl.gz. A file may exceed the repository's blob limit and can later be split into <=400000-byte raw parts with exact reassembly hashes. That storage transformation does not rerun or alter the certificate.

## Proof being applied

For any fixed positive normalized kernel with f,q in [0,1],
F'=-Cov(f,q),
F''=E[(f-Ef)(q-Eq)^2],
F'''=-E[(f-Ef)(q-Eq)^3]+3Cov(f,q)Var(q).
Thus |F''|<=1/4 and |F'''|<=7/16. Two kernels' difference d has |d''|<=1/2 and |(d')''|<=7/8. Linear-interpolation remainder is h^2 sup|g''|/8. The proof and exact-node caveats are archived in POSITIVE_KERNEL_UNIFORM_COMPARISON.md (Git blob 24e906b02dc92bffd5cdadfe2859a0af8b67a5f9).

This certifies a comparison of two declared real functions defined by finite stored tables, subject to the documented Decimal arithmetic contract. It does not prove a smaller training cost, preserve unknown downstream task quality, or establish a new global PDE/free-boundary certificate.

