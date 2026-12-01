# Metadata preflight for the blocked comparison protocol

The adjacent PROTOCOL.json remains the immutable #7822 registration draft.
This entry point reads that metadata file only. It never downloads a dataset,
fits a model, invokes a scientific wrapper or consumes a final panel.

Run `node preflight.cjs` to inspect the current missing prerequisites.
Exit 2 means invalid metadata, exit 3 means missing registration bindings,
and exit 4 means that field presence still requires native owner admission.
**Every result denies scientific execution. There is no success/authorization
exit code.** Merely filling objects or supplying a digest cannot establish
dataset permission, semantic features, labels, evaluator validity or ownership.

The current actual CLI result is exit 3, blocked_pre_registration, 20 missing
bindings, zero invalid fields, zero training and zero final reads. The new
feature-matched native controls in #7830 remain narrowly scoped authored
numerical evidence; they do not silently fill the protocol's scientific
bindings or authorize the dataset cohort.

## Rejected earlier source identities and metadata types

The reader excludes the previously recorded 1797 source, processed 3823 pool
and consumed final archive. It also explicitly excludes the original 3823
input file: 563639 bytes, SHA-256
`e1b683cc211604fe8fd8c4417e6a69f31380e0c61d4af22e93cc21e9257ffedd`.
That raw identity was checked in the existing retention run_ci.py source;
no old data bytes, labels, predictions or final errors were read.

Dataset source digests must be a nonempty array of 64-character lowercase
hexadecimal strings. A string is not iterated as a digest collection.
Comparison arms must be an array of named objects in the original declared
order. A null protocol returns structured invalid metadata. The immutable
PROTOCOL.json is unchanged; the whole earlier digits cohort remains excluded.

Ten in-memory controls include the actual current metadata, all four earlier
source identities, the reviewed malformed-type regressions and superficially
populated unknown bindings. The original draft produced five passes and five
failures, including two TypeErrors; the corrected source produced ten passes.
The original draft and complete actual before/after outputs are retained.
These are metadata controls, with no dataset, model or final execution.

## Scientific decisions still missing

The protocol keeps all grouping, row allocation, target units, lambda schedule,
edge price, duplicate weighting, fair ensemble and evaluator fields unbound.
Its total distinct training-row cap across stages remains 256.

For any future comparison across N, the existing sum objective has average-loss
regularization lambda_N/N. Holding that regularization fixed requires a
predeclared lambda_N=N\*alpha rule, compatible with the original exact Q24
coefficient limits. N here is N_r: the actual included rows delivered to this
fit after the preregistered inclusion/deduplication rule. It is not a user,
Cell, independent-cluster or effective-sample count. If the coefficient is not
exactly representable or exceeds the original limit, that setting must refuse;
rounding or saturation is not an equivalent schedule. The original fitter and
edge-work proxy use an equal-weight row sum. Training cluster weights require
a separately implemented and qualified transformation; evaluation weights do
not change the original fitter. No such numerical schedule is selected here.
Exact input
clusters, session/template/source groups, declared versus authenticated users,
registered versus actually trained/routed/adopted Cells and distinct union
samples must be counted separately. Duplicated observations are not independent
training information, and selected is not adopted.

Feature-matched controls must retain actual input and feature-column order,
the same original fitter/rounding/refusal semantics and each owner's true
artifact identity. Full campaign cost includes failed and unselected fits,
upstream training and acquisition, all physical shared work and evaluation.
Unknown cost is not zero, and nested elapsed intervals are not additive.
No metadata-only check establishes those measurements or replaces the native
owner, consent or final-use boundary.
