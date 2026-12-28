# Native actual-feedback gain extractor V1

The derivation is prospective and source-bound. This package will derive every
comparison entry from the actual decoded HMCELL3 tensors and the exact local
coefficient words, with the state-dependent routing terms retained.

Native weight word Q represents physical weight 1 in the max norm. A physical
state discrepancy is not divided by Q a second time when using unit weights.
State words and gain words separately normalize by their declared Q24 units.

The proposed 4090 -> 4093 -> 4096 fixture must freeze its complete tensors before
any finite control or model invocation. The note's drift arithmetic is not a
claim that unspecified artifact endpoints pass T/J guards. The following
implementation/control stages remain distinct from the twelve earlier native
matrix-check controls and from the original live feedback trajectories.

The current implementation scope excludes owner adoption, source grants,
training utility, new predictions, and unbounded Cell growth. A successful
native extraction qualifies only this registered operator profile and the
actual immutable artifact/coefficients/anchor binding.
