# Independent original hidden-set evaluation

This is the evaluator for thirty candidates already sealed by a separate study:
five original WEBench `compress-hidden-law-l4` cases and six fixed arms. The
primary method remains `A05_FULL_STORED_MOMENTS`; no hidden feedback selects or
changes a candidate. It is a mathematical method reproduction, not a fresh blind
agent benchmark.

The immutable official source is StanfordBioinformatics/WEBench at
`b753af585dfaf00d6aa08fa4ab4a51df8cd43734`. The original `family.py` is retained
locally without modification. It supplies the full-shape hidden forward, source
and candidate output calculations, and empirical relative squared error.
The official `task.py`, `grade.py`, and `adapters.py` were read to verify the
schema and gate. Their source is not republished here.

The official Task constructor automatically reads a reference answer. This
evaluation therefore does not instantiate it. Only `X.npy` and `gate.npy` are
opened from the whole authenticated original containers. The `mu`, `Sigma`,
`U`, `V`, and `b` members remain uninterpreted. The original error, error/gate,
rank, sample-count and boolean pass checks are computed; reference-normalized
score is null. Full output shapes are preserved as 4096 rows by 96 outputs.

The source authorizes five shared hidden/source calculations and thirty candidate
output calculations. There is no candidate construction, optimizer, gradient,
new sample generation, network request, or child process in the science body.
The inherited qualified single-child owner records waited CPU, exit, cleanup,
complete output inventory and archive. Failure prefixes are retained and never
automatically retried. All costs are distinct from the earlier candidate-construction
study and from the transfer of original evaluator containers.

One preparation assertion assumed the constructor's abbreviated five-member
description was the complete NPZ catalog. The actual central directory has seven
members, additionally `mu.npy` and `Sigma.npy`. This was corrected before any
member decoding or forward call; the original preparation failure and source
are retained. The access allowlist remains exactly `X.npy` and `gate.npy`.
