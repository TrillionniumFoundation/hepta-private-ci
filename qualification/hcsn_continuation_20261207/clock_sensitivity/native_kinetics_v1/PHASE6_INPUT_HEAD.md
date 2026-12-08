# Frozen input and full-head consumer: source only

`FrozenTrain` reads only the exact old fixed files/50 selected NPY members and the
complete original end states pinned by the original TRAIN manifest. It preserves
the raw returned arrays before finite/hash/identity checks. Existing target bytes
and values are charged; no teacher/event regeneration is available here. Full
original state/context restoration remains in OriginalCut, with its own cumulative
load receipt. All source files and old descriptors must also be packet-pinned.

`prepare_head` uses the original 994×226 least-squares recipe. Its old cache branch
recomputes old TRAIN RMS and prediction, requires bit equality, then records a hit.
Any mismatch fails; it cannot call a replacement fit. New heads retain all returned
weights/residual/singular arrays before checking. There are at most four new old-tanh
heads and twelve sham heads. Both κ endpoints reuse their sham head/units.

Twenty-four unregularized 512×226 SVDs report all spectra/rank/thresholds, without
choosing rank or changing the head. Sixteen new lstsq calls have separate actual
timers; their internal LAPACK decomposition cost is not represented by the explicit
SVD count. The cached eight fits retain their original historical cost. Every new
fit uses 2,048 scalar equations, while there are only 256 physical rows per config,
not 512 independent samples. Repeated target access is counted explicitly.

J uses sum of four normalized output errors divided by 512, plus the original
λ||W||² and mesh penalty. It is not an all-output mean with unchanged penalties.
Four protected family/view risks use the fixed original head.output_scale; physical
risks are retained separately. Both candidate gates compare to the smaller of old
and sham J/each risk/mesh, strict J and zero positive tolerance otherwise. These
TRAIN checks provide no authority, adoption, retention or future guarantee.
