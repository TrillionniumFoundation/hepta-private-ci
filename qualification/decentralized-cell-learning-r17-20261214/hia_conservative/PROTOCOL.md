# R17 conservative two-norm HIA candidate: frozen protocol

This is a SECOND, deliberately more conservative candidate. Preserve the original
exact threshold gate, its unsupported checks and every execution receipt. Do not
change runtime profiles, limits, guards, checker instructions or permissions.

Six u64 inputs encode m, h, ua_hi, ua_lo, ub_hi, ub_lo, with
Ua=2^64*ua_hi+ua_lo and Ub=2^64*ub_hi+ub_lo. The proposed predicate is precisely:

    65536 <= m <= 268435456
    1 <= h <= 128
    ua_hi == ub_hi == 0
    ua_lo <= 2147483647 and ub_lo <= 2147483647

All conjunctions must hold; all other typed inputs return false. This sufficient
predicate is not equivalent to the original exact two-norm acceptance rule.
It needs only six constants, eight comparisons and seven Boolean conjunctions:
one acyclic block, 21 operations, six u64 arguments and one bool result. No
arithmetic, memory, loop, external call or declared trap is required.

Proof obligation: accepted inputs give Ua+Ub <= 2^32-2, hence
2h(Ua+Ub) <= 2^40-512 < 2^40 <= 256m^2. The conclusion is sound acceptance for
the original strict inequality, not completeness. Norm provenance, gap sign,
snapshot alignment, first-index ties and zero-RHS handling remain caller duties.

Freeze this protocol before computing coverage. Evaluate EVERY one of the same
6656 candidate/competitor pairs across the original 256 development queries,
without refitting, filtering, replacing or selecting favorable cases. Retain
the exact input tuple and decision for each pair, all refusal reasons, and
query-level acceptance requiring all 26 pairs. Independently evaluate the
original arbitrary-precision two-norm inequality and the prior exact u64 gate;
require the conservative accepted set to be a subset of each. Report every
lost pair/query and zero or nonzero coverage honestly. This is historical
development qualification, not new model performance or held-out evidence.

Pinned handoff: 5914f4f4d11c019ca14b2c063eed4b3274371bfd0e13b57e97f346ffe9a3dbac.
Pinned prior norm results: 131ac544156fa2b639e9d4117bc3a57409617582c2e7d99af4e7b6e12c129f82.
Pinned prior exact gate.py: 97d4cb4e974b7e917d1caa22234b6dfe7ffeda905c5ebb3f8ad0e4518882d78f.

Add only small named integer boundary checks around m/h/norm limits and examples
that the exact gate accepts while this one refuses. Finite checks do not prove
all-input machine refinement. The general implication is proved algebraically;
actual candidate admission, supplied-ELF verification and native finite execution
must carry separate real receipts and retain any unsupported or unknown result.

Ownership: circuit_theory_r17 writes this protocol, Python predicate/coverage and
mathematical documentation; fast_certificate_r17 writes the separate Core builder,
Core JSON and tool/native receipts. No old frozen file is changed.
