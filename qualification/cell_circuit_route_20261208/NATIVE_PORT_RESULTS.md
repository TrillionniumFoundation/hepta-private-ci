# Live numerical inference port

`NativeInferencePort` bridges the semantic study to the actual native Cell and
Circuit implementation. Every semantic request starts a native prepare process,
persists the selected route in SQLite, exits, and starts a separate resume
process that reopens the original store and executes the selected native child.
The Python caller receives the actual native logits before choosing its action.
No Python-computed replacement logits are used after an execution failure.

The port pins the executable bytes and stat version, the empty-case v2 profile,
each child identity and head digest, action order, and strict unique-maximum
child action contract. Every call records its exact input profile, process
commands, exit statuses, stdout/stderr, wall and child CPU costs, original
native stores, and result. The driver reads already produced Q24 features;
fresh model encoding remains a separately measured producer operation.

Actual executable SHA-256:
`5ad21489c010418602f72e5d310eb648495e1ef641cb8675d1f0b88c22885a27`.

## Actual qualification

Five completed native calls cover selecting A, selecting B, router abstention,
child action tie with native uncertainty false, and native child uncertainty
abstention. A separate selected out-of-range child fails in the real native
implementation and returns no action; its admitted/incomplete state remains.
Duplicate request, boolean coordinate, and out-of-range semantic coordinate
are refused before dispatch. These are exposed two-dimensional mechanism
controls and contribute zero new semantic evaluation samples.

`native/NATIVE_INFERENCE_PORT_V1.tar.xz` includes 108 independently verified
files plus its manifest. SHA-256:
`7d3baece3f1e1726c0d3884af8563ec1353d47cb60b04aa1cb4a4487ed9f88f2`.

## Experiment composition

The same port now supports exact exported 3072-dimensional numerical heads.
A selected sparse router runs once at episode entry and supplies the actual
first child logits. Subsequent steps use that same expert's single-child
profile. A mean-logit arm calls both native experts and sums their integer
outputs; averaging quantized weights would not implement the same operation.
Actual episode utility is reported by the task executor, not by Circuit
completion. The development and retained task studies have separate records.

This port uses explicit local Fleet/fence qualification fixtures. It does not
grant original-owner training, publication, revocation, external-effect or
useful-work settlement authority. Those remain separate native owner paths.
