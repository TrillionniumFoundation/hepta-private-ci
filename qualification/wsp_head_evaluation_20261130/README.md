# Original readout evaluation through fixed feature caches

This module evaluates KEEP or one complete center/three-head proposal while
calling the supplied original model forward, collect, six and rank functions.
It does not reconstruct retrieval targets, sorting, normalization or averages.

## Interface and authority

The caller supplies an already authenticated original eval-mode model,
namespace, the complete thirty-tensor word commitments, three ordered feature
caches and the matching original index sets. Each cache contains an int64
index vector (NumPy or Torch) and a contiguous float32 feature matrix with64
columns. Original index containers are passed unchanged into original collect. View
lengths need not be equal; the original paired-panel cardinalities are checked.
The caller still owns the original panel semantics and feature provenance.

A proposal is exactly13,056 little-endian float32 bytes, ordered as center,
head0, head1, head2. None selects KEEP. Nonfinite or malformed proposals fail.
Before any forward, all four target tensor shapes and raw words must exactly
match the corresponding slices of the complete proposal. The other26 tensors
must remain byte-identical throughout the evaluation.

The instance feat method temporarily serves only the matching cache slices.
Pre/post hooks check every original batch32 index sequence and count actual
completed readout calls. There is no original encoder fallback. Original six
is called directly; its original rank function is wrapped only to count six
matrix calls and then invoked unchanged. Both original function objects and
the prior instance method are restored in finally.

All30 tensor word arrays are saved and verified before the proposal, checked
after evaluation, restored in finally, and verified again. Caches are checked
before and after. A restoration error, changed protected tensor, changed cache,
index mismatch, numerical exception or budget exception produces FAILED with
its completed prefix. The helper never writes original model files.

## Cost and limitations

The work ledger distinguishes attempted and completed head calls/rows and
requested versus completed score-matrix entries. If original rank fails inside
a matrix, its partial work remains explicitly unknown; the requested full
extent is not called completed work. A budget callback runs at wrapper
boundaries, not inside the unchanged original rank implementation. The outer
owner must supply actual wall/CPU/resource enforcement.

Function-entry CPU and wall timings include validation and restoration, but
exclude imports and outer packaging. Tensor checks and copies have real costs.
A successful return does not authenticate the source, GPU, process owner,
original data, feature extraction or any production deployment.

This first review stage contains the core and contract only. The next small
stage will add manufactured integration controls using the already-public
class definition. No private original model or data is in this directory,
and no private evaluation or parameter change has been performed.
