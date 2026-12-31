# Uniform bounds independent synthetic qualification V1

This run qualifies the exact bytes of uniform_bounds.py whose SHA256 is
9bcc4428b6159c719c839bbdaabd5bf8d284f434f2fee6149aba0c92e34694dd.
The corresponding mathematical statement is THEORY_ZH.md with SHA256
82235778c709f75b8c4032b838340bc32d3cdbd1d9a419ac22ed29ad5097c406.

Freeze all source and protocol bytes before one child invocation. No actual
NPZ, candidate, stored-gap witness, model, or optimizer is read or executed.
Do not rerun the child if it fails; preserve partial records and review first.

The seven sections are: exact constants and an independent integer-bisection
sqrt oracle; two hand-checkable geometries; eight seeded small geometries
using the original separate F64/F32 pipeline; F32 and F64 half-min-subnormal
rounding and an excluded overflow point; malformed inputs and trace reuse;
cutoff, lower-direction and finite-precision gates; a valid-input late
canonical-Fraction bit-cap failure with retained partial counters.

Independent pipeline differences are computed with float.as_integer_ratio
and Fraction from original and final stored values. No author test oracle is
imported. Formula comparisons implement the independently reviewed theorem;
point samples qualify implementation and do not replace its uniform proof.
The domain consists only of finite points of the prescribed pipeline with
round-to-nearest ties-to-even and separate operations. No claim concerns all
F32 model weights. Synthetic point constructions are counted separately from
actual research candidate constructions, which remain zero.

Limits: one pinned CPU, library threads one, nice 15, 512 MiB virtual memory,
180 s child CPU and wall time, 8 MiB per output file. Operator records actual
whole-child wall time, CPU, peak RSS, exit code and every source identity both
before and after. Output files are exclusive to prevent silent resubmission.
The cap is 16384 bits per canonical Fraction; shifted temporary integers in
the sqrt routine are separately observed, not claimed to obey that cap.

Approval requires all seven sections to pass, the core bytes to remain
unchanged, and the unique bounded child to finish with exit code zero.
Real instantiation additionally requires an independently frozen adapter
binding exact F64 geometry, exact F32 parent norms, same-family ideal lower
bound L, and an admitted finite pipeline candidate's exact U and F64 u.
