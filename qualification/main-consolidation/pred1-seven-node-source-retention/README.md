# PRED-1 source and historical evidence

This directory binds the seven original PRED-1 commits and every original path/blob.
The first node is already in the first-parent candidate. The remaining Python
kernels, simulator, scorer, runner, recovery source, controls and result records
are restored as source. No model, control, campaign or CI workflow was executed
or newly enabled by this review.

SOURCE_RETENTION.json gives exact commit/path/blob identities. The original
5,959,884-byte archive is retained through the genuine original parent and is
absent from HEAD. This is historical retention, not archive restoration to HEAD
or a new blob-size exception. A data-only retrieval command is:

    git show 3959aac6829a345ef674b7901cbdd62316305d89:qualification/pred1/evidence/pred1_evidence.tar.xz > /tmp/pred1-original-evidence.tar.xz

The archive SHA256 is 08322f8fe581f84e7e6ea31f705c5c8554610930a5f531e15294de14e331219e.
Its 347 regular members were parsed without executing source or loading models.
The original workflow is copied exactly with a .source suffix outside the active
workflow directory. Current checker, allowlist and dependency locks are unchanged.

The scientific result remains HOLD: mean gain 0.019131401961529782 is below the
registered 0.02 threshold. Failed attempt, exact recovery, repair costs and
format-before-retest limitations remain distinct from this source integration.
Source hashes are not external custody, effect authority or product adoption.

Later derivative/diagonal qualification callers in this repository require
different model source manifests and method contracts. Substituting this older
model does not satisfy them; no identity relaxation is made. NumPy remains
external to the current Ruff-only scripts lock.
