# Existing fit53 generator-to-table consistency audit

This fixed read-only audit uses the original pinned fit53 checkpoint. It
checks whether the twelve stored transition matrices actually agree with the
three stored CTMC generators at the declared durations. It does not infer the
physical/raw-to-generator constructor or authenticate an external environment.

Before reading the actual arrays in this audit, freeze source, checkpoint and
this plan. Decode all generator/table F64 words. Use exact rational arithmetic
for generator row sums, off-diagonal signs, table row sums and differences
between a represented diagonal and minus the exact off-diagonal sum. Report
these exact residuals; do not silently repair stored arrays.

Evaluate scipy.linalg.expm(dt*G) for all twelve declared drive/duration pairs
once. A predeclared numerical consistency check requires maximum absolute
entry error <=1e-10 and maximum row-L1 difference <=1e-9. This is floating
numerical evidence, not an outward matrix-exponential certificate. Preserve
the full error arrays and every outcome, including a failed check. There is
no alternate algorithm or tolerance chosen after seeing the result.

Record sparse support by row and compare stored coordinates with the physical
boundary annotation as descriptions only. No physical reset parameter is
edited, no transition table is replaced, and no policy forward/training or
quality comparison is performed. A consistent current snapshot still needs
an explicit dependency-aware edit transaction to regenerate derived tables
when a generator or physical law is changed. Any future policy comparison
must keep the evaluation environment separate from the edited belief law.

Before actual arrays, check expm on a two-state symmetric CTMC with known
closed form, exact generator row arithmetic, and the zero-generator identity.
