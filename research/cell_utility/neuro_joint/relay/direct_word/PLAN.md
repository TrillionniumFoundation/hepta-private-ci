# Whole-word loads in a byte-identical neural update

The [v8 sparse gradient](../direct_native/README.md) reads and writes
individual bytes. Keep all four ABI buffers unchanged and compare a
v9 variant that uses checked unaligned 64-bit little-endian operations
on the coefficient, argument, result and two-byte column. Read the
column by masking the first word of the same ten-byte nonzero record.
Retain four-byte reads of row ends. Add a second v9 variant that
inlines high-word computation and replaces the low-word carry call by
an unsigned comparison and selection. No approximation or alignment
padding. Keep the [packed adapter](../direct_packed/PLAN.md) and the
same original arbitrary-precision and C baselines. Five methods in all.

Freeze exact source, assembly, Core, image and compiler identities
after rebuilding both variations twice and replaying the original
valid, malformed, fallback and interpreter tests. Add distinct tests
for zero entries, rejected zero lengths, records ending on non-word
boundaries, all four possible even alignment residues, short final
records, last valid and first invalid columns, and no writes on
rejection. Repeat the small cases using Core. Keep the old input and
ABI limits. If the installed backend rejects the new operations, report
that outcome and leave the baseline intact.

Use the same 24 training panels, cap, 8-bit proposals, root zero and
penalty as before. Require per-operation integer equality in a separate
warmup and identical model, trajectory, certificate and byte accounting
in every trial. Three cyclically ordered cold and reused pairs per
method. Include all cold setup and repeat full initialization in both
modes. Keep wall-clock stage logs, raw call times, compile and test
costs. Also measure process CPU time over complete cold and warm
solves including centralized audit to help distinguish contention.
Do not infer live network throughput or quality on new tasks. Report
wins and losses against both v8 and C, including repeat variation.
