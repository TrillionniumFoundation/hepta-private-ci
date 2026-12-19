# Two-host frozen-feature ridge qualification

Protocol fixed before either Gram execution, 2026-12-14 UTC.

## Scope and frozen inputs

This is one real ROG (Linux x86_64) plus Mac (Darwin arm64) column-sharded ridge solve. The hosts share the same observation rows and response matrix. They are administrator-configured operator hosts, not independent operators, and this is not private federated training or full-model decentralized training.

R1 training NPZ is the public file at hepta-private-ci commit eb2b6f88976e225af4990f8b0408251a4d9d27e3, qualification/pft-single-input-20261213/evidence/r1/fresh_training.npz. Expected bytes 862163; SHA256 7d4ea6b231b9a4e231609d6de5c98d31232913ea186f2c5d6d2860f729968b82. No calibration or test examples are read.

The exact R2 static_head.py is from f43565c98ac0a56221043e04374deb23c16ed5a6, SHA256 b8104668f5f5c6efa4e47fcc217e9a44586136bc1fd0a578379998bbe56a922a. Its problem(observed, rank=0, rho=0.001) defines X, S, alpha. Dimensions must be n=268, d=512, q=46; alpha=rho*sum(X*X)/n. There is no intercept or additional bias term. Rows comprise 244 positive training prefixes and 24 negative anchor states. Labels, gaps, row order and class order remain unchanged.

## Actual computation and transport

ROG owns columns [0,256); Mac owns [256,512). Each computes the unregularized FP64 G_k = X_k @ X_k.T. Both source and data bytes and array descriptors are hashed. The Mac Gram matrix and receipt are actually relayed through HeptaRuntime binary_read/binary_write to ROG; the local ROG matrix remains local.

ROG verifies exactly two distinct, complete column shards and matching source/data/X/S/class hashes and alpha, then forms G=G_left+G_right, adds alpha*I exactly once, and solves A=(G+alpha I)^(-1)S by Cholesky and triangular solves. The actual dual array and receipt are relayed to Mac. Each host computes its own B_k=X_k.T@A. The Mac B_k and receipt are actually returned to ROG. ROG concatenates B_left and B_right in column order.

The controller records each RPC start, duration, returned status, source/destination file sizes and hashes. Chunk reads pin immutable version; base64 relay preserves bytes. Actual host shell execution job IDs and terminal observations are retained. No unknown execution may be resubmitted under a different key.

Environment requests one BLAS/OpenMP thread before NumPy import; the receipt states whether threadpoolctl can observe actual pools. Python/NumPy versions and CPU architecture are reported. Equal hardware or identical BLAS implementations are not assumed.

## Comparison and predeclared checks

On ROG, compute the central comparator with the unchanged static_head.direct(X,S,alpha). Report true primal residual ||X.T@(X@B-S)+alpha*B||/||X.T@S|| for both, objective (||X@B-S||^2+alpha*||B||^2)/2, relative/max parameter error, and prediction differences. Report per-output residual as well.

Numerical qualification requires both relative primal residuals <=1e-8, relative objective difference <=1e-8, and relative FP64 parameter difference <=1e-6. These are qualification gates, not claims of exact arithmetic equality. Different summation orders and host BLAS may produce small differences. FP32 conversion is reported through maximum/relative difference and bitwise word difference count, without a required equality gate. These are FP32 deltas B, not a loaded parent-plus-delta model.

Reject wrong source/data/X/S/class/alpha/run, duplicate/missing/overlapping shards, wrong array dimensions, file hash mismatch, nonfinite arrays, or any Gram receipt that says regularization was already applied. Receipt rejection examples may be simulated locally and must be labelled logical mutations, not additional host executions.

Time each host's Gram and recovery kernels, the coordinator's solve and central comparator, and all RPC/orchestration. A single cold run is not a speed benchmark. The full NPZ is present on each host to bind inputs, so this experiment does not demonstrate data confidentiality, full-model training, end-to-end language-model benefit, autonomous fault tolerance, or independent operator consensus.

## Evidence

Keep source, this protocol, preflight results, actual stage receipts, raw arrays and final comparison on ROG and collect a copy to the shared experiment directory. Root alone publishes the Git ref.

