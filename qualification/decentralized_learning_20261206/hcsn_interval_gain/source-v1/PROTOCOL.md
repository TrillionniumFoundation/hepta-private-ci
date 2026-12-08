# Fixed HCSN interval gain qualification — frozen protocol v1

## Question and scope

Can a predeclared conservative real-reference gain certificate certify the exact fixed FP32 tables and cached recurrence weights used by the receiver study?

This is a mathematical-bound qualification, with no network forward, no fit, no teacher/provider call, no fresh task generation and no selection of new weights. The parent artifacts, original receiver source, receiver qualification/fit and current unpublished-fresh gate are untouched. It does not evaluate accuracy, runtime speed advantage, foundation-model emergence, provenance, authorization or useful-work rewards.

The result applies to real arithmetic with the exported IEEE754 binary32 values interpreted as exact dyadic constants. It does NOT certify the actual NumPy FP32 update, intermediate divisions, libm, Thomas rounding, numerical mass preservation or asynchronous implementation. Those differences remain explicit numerical/domain obligations.

## Source and input freeze

Source closure: bounds.py, export_tables.py, outer.py, PINS.json, PROTOCOL.md. SOURCE_MANIFEST.json records the SHA256 of these exact five files; both phases require the externally supplied manifest SHA and recheck it after work. Immutable native source publication precedes table export and bound calculation. Git publication is pending normal API quota recovery and is not falsely claimed by this native freeze.

PINS.json names all seven original upstream source files at commit 951e6f06b6b5a0595a3714df7767426f8e71c546 and all twelve parent artifacts from the already published ingress fit 5b6aec2971b1a75e3132296e32867f23453e79c4. These are frozen baseline/program16_11 parents at seeds 65201, 65203, 65209, 65311, 65317, 65323. Their SHA256 values are independently checked before and after export. No trained head or task label enters the new calculation.

Numerical reconstruction environment is the existing receiver venv: Python 3.12.3, NumPy 2.3.5, SciPy 1.17.0, little endian, single-thread BLAS/OMP/MKL/NUMEXPR. Bytecode writes are disabled. Certifier arithmetic itself uses only Python stdlib Fraction and integers.

## Phase A: one fixed-table reconstruction/export

Import the pinned Network32 class in one fresh process and construct Network32("hcsn") exactly once. This reconstructs its fixed public tables from the pinned source/runtime; these are not claimed to be table bytes retained from the old fit process.

Export the binary32 bit patterns, little-endian contiguous encoding, dimensions and dtype for:

- 26 force values and 26 reset values;
- the actual 28×3 message feature matrix;
- binary32 DT, DIFFUSION, TOP, REFERENCE, dx and drive limit 30;
- all twelve original 8×24 param_recurrent arrays, without editing or recasting a different dtype.

Check finite values, exact dimensions and original artifact hashes. Source and parent objects remain unchanged. TABLES.json and EXPORT_RECEIPT.json are create-only/fsynced. Their full SHA256 values must be pinned and supplied to Phase B. Export logs, actual imports/geometry-construction wall/CPU/RSS and failures are retained. No call to initial(), step32(), forward(), a task generator, a head solver or an optimizer is made.

## Phase B: one exact interval calculation

### Reference rate intervals

Let h, D, X, a, dx be exact reals represented by the exported binary32 values DT, DIFFUSION, TOP, REFERENCE and dx. For each force value, over the full drive domain u∈[−30,30], compute exact rational pe endpoints

z−=(a−force)dx/D−30dx/X; z+=(a−force)dx/D+30dx/X.

The continuous reference Bernoulli function is B(z)=z/(exp(z)−1), with B(0)=1. It is not the discontinuous/rounded implemented piecewise FP32 evaluation.

For exp(x), the following choices are fixed before table inspection:

- Taylor degree N=24.
- Dyadic outward rounding with 512 fractional bits.
- Refuse |x|>256 as an unsupported declared domain; do not adjust the cap after seeing a result.
- For x>0, divide by 2^k until 0<x/2^k≤1/2. Sum exactly through degree N. Bound the positive tail by next_term/(1−reduced/(N+2)).
- Round the lower partial sum down and upper partial-sum-plus-tail up, then square k times with outward dyadic rounding after every square.
- For x<0, enclose exp(−x) first, invert endpoints and round outward; x=0 is exactly [1,1].
- For positive/negative Bernoulli arguments, use denominator monotonicity. If the exp enclosure cannot separate a tiny argument from 1, use the proved derivative bounds B(z)∈[1−z,1] for 0<z<1, or B(z)∈[1,1−z] for z<0. This is a predeclared conservative branch, not a fitted tolerance.
- Refuse any exact rational numerator/denominator exceeding 262144 bits. No clipping, floating underflow replacement or silent widening beyond the formulas occurs.

Retain each unique exponential interval's exact argument, reduced Taylor sum/tail, scaling count, outward dyadic stages and result, including partial records on failure. All rational outputs use exact hexadecimal numerator/denominator strings; no very small epsilon is rendered only as a floating zero.

Obtain up/down lower/upper bounds from the appropriate B endpoints, set top up=0 as in the source, and compute:

r_min = minimum of positive lower bounds on all active adjacent up and down edges;
lambda = maximum over grid columns of the upper bound up+down;
theta = h*r_min/(1+h*lambda);
c_R = theta^25/(1+h*lambda);
epsilon = min(1/2,c_R,26*c_R^2);
beta = 2*h*D/(dx*X).

The reset table must be exactly 1/4,1/2,1/4 at zero-based indices 2,7,12, and zero elsewhere; its exact total must be 1. Epsilon is the fixed common active-row minorization from the Neumann-path proof. We do not improve the horizon or replace the predeclared coarse lower bound after seeing results. Exact log2 brackets retain epsilon's scale without decimal underflow.

Beta must be computed from the exported bit values. The script records whether it happens to equal 1/325; it does not substitute that ideal decimal-source coefficient.

### Feedback and matrix decision

For each of the twelve unchanged parent recurrence arrays, compute exactly

C_ij = max_k (F w_ij)_k − min_k (F w_ij)_k,

where the product/additions are rational operations on the original binary32 bits. Verify that only self edges and source 0/1→sink 7 are nonzero. This is an exact real linear-map gain, not a claim about the rounded BLAS message operation.

The conservative matrix is M2=(1−epsilon)I+2*beta*C+beta²*C². Define d=max diag(C), R=max row_sum(C); these give lower and upper bounds on rho(C).

- If 2*beta*d+beta²*d²≥epsilon, record not_schur_for_this_conservative_M2 and the diagonal witness. This rules out a strict positive-vector certificate for THIS bound, not actual nonlinear/FP32 stability.
- Otherwise if 2*beta*R+beta²*R²<epsilon, certify with v=ones and q=1−epsilon+2*beta*R+beta²*R².
- Otherwise, only if the exact C is lower triangular, rho(C)=d. Choose q halfway between rho(M2) and 1 and solve (qI−M2)v=ones by exact forward substitution. Verify v>0 and M2v≤qv, and report max(v)/min(v).
- If neither decision applies, record undetermined_by_predeclared_bounds; do not run an extra eigensolver, optimize v, alter parameters or invent a pass.

Retain all twelve case records even when matrices are duplicates. Their duplicated identity is not additional independent evidence. Each completed case has a create-only record, the combined result lists all cases, and partial interval/error records remain on any process failure.

## Costs, completion and interpretation

outer.py launches exactly one process for each phase under a new attempt directory, records full child command/environment, wall including child imports, child CPU/RSS, stdout and stderr. Its outer interval is child launch through log fsync, excluding launcher setup and final outer receipt write; inner receipts expose their narrower interval too. All failures remain, including an uncertainty under its original process identity. There is no automatic rerun.

This experiment has 12 existing parent settings, 1 fixed geometry reconstruction, 0 task episodes, 0 neural forwards, 0 learned heads, 0 fits and 0 gradient computations. Rational operation/exp/Taylor/squaring counts and maximum integer size are recorded. These counts are qualification costs, not an optimizer-speed comparison.

A complete negative result is a completed qualification. There is no reward for passing, no parameter search after rejection, no claim that a weak lower bound describes actual mixing speed, and no claim that proof alone closes runtime mass/latency/fairness conditions. The original receiver holdout remains gated independently by its full fit publication.
