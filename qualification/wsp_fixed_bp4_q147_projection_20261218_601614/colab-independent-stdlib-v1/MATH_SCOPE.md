# Independent stdlib verification of the saved fixed-B witness

The sole object is the already rejected Q147 candidate whose safetensors SHA is
`a9324c360dba72b18e30fd30175176ed5b7b85b1d3937fcec6e28005b44b8e9f`.
The check must not optimize, run a network, evaluate a policy, change any weight,
or adopt the candidate. Its prior four-root regression remains decisive.

## Inputs and independence

The eight files are the original hidden49/mask NPZ, original GROUPS JSON,
complete R/BP4/candidate F32 safetensors, raw saved continuous-Q/multiplier NPZ,
published conditional certificate, and original frozen Q147 protocol. Original
bytes and their hashes are preserved. Full models are included to bind the head
rows to actual checkpoint files, rather than trusting an extracted row's label.

Only `struct`, `zipfile`, `ast.literal_eval`, JSON and `Fraction` are used to read
the data and reconstruct the equations. No NumPy/SciPy/PyTorch/JAX or original
proof module is imported. No pickle is accepted. NPY shape/dtype, model header,
contiguous tensor extents, complete payload lengths and finite words are checked.
The Q147 F32 cast is checked by exact bytes, including signed zero. Body and B49
remain bit-identical to the original checkpoint.

## Separate transcendental implementation

For each exact rational z=H dot B, require |z|<=64 and reduce
y=|z|/2^k<=1/16. At integer scale 2^192, floor/ceiling recursion encloses the
positive Taylor terms of exp(y) through degree40. The next term is bounded
upward and the omitted tail is at most term41/(1-y/42), since every later term
ratio is no greater than y/42. Outward integer squaring recovers exp(|z|).
The increasing function (e-1)/(e+1), followed by sign reversal for negative z,
gives tanh(z/2). Final floor/ceiling to 96 binary fractional bits preserves the
enclosure. This implementation uses different precision, degree and reduction
from the original 128-bit/degree32/y<=1/8 code; it imports none of that code.
This is an independent implementation check of the same positive-Taylor theory,
not a claim to use an unrelated mathematical proof method.

## Primal and dual

The 981 rows are rebuilt from the pinned H, masks and fixed safe/witness lists.
The original grouping hash, complete member partition and original active-row
ordering are checked. Trust supplies 544 fixed inequalities; the full head
radius is checked separately. Continuous primal feasibility at original SM is
required before the program uses an upper-bound label.

Using each terminal upper enclosure c_hi gives an outer relaxation of the real
original-SM problem. Nonnegative saved multipliers produce the exact lower bound
lambda*(SM-c_hi-A*R_Q) minus half the squared norm of A-transpose*lambda. Radius
omission in that relaxation preserves the lower-bound direction. The program
checks nonnegative gap and exact agreement of both Q bounds, the gap and both
complete-head bounds with the saved certificate. No multiplier optimization is
performed. It also reports F32 stored-H SM and DM separately, and counts definite
SM violations only when even the rigorous row upper bound is below SM. At least
one such definite violation is required for this already published F32-SM failure
to count as reproduced; an inconclusive lower enclosure alone cannot pass.

## Claims deliberately outside this computation

GROUPS are the inputs of the fixed mathematical problem. The verifier does not
rederive their safe-label semantics from the task, reproduce hidden features,
check hidden-platform migration, run the original Actor, evaluate a world graph,
reproduce full161/NDU quality, or create a new validation sample. It cannot turn
the rejected candidate into an accepted checkpoint.

## Execution boundary

The provider source writes the pinned witness and verifier into one exclusive
temporary directory and launches a new Python child with `-I -S`. A post-exec
bootstrap sets limits before `runpy` loads the verifier; no `preexec_fn` is used
inside the potentially multithreaded notebook kernel. Only that child
receives CPU120s, AS512MiB, a single permitted CPU and bounded output files; the
shared notebook kernel's limits are not changed. The outer180s deadline includes
preparation time and kills only the owned child process group on timeout. The
receipt checks the child's actual limits, affinity and isolation flags.

Colab resource readiness alone is not allocation. Execution must use the standard
hepta-compute plan/execute flow after review, with one fixed source digest and
one verification attempt. No credential handling, provider-limit override,
fallback numerical implementation or second optimizer is part of this package.

`WITNESS.private.zip` and `COLAB_SOURCE.private.py` contain private checkpoint
bytes and are kept in Library/provider storage, not Git. Their hashes and the
non-embedded verifier/build/supervisor code can be published separately.
