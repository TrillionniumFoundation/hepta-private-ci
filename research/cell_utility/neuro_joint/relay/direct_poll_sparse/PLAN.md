# Symmetric sparse fast path for the native dispatch decision

The previous prefix workload seldom exercised the first teacher and
never exercised the second. Add the same exact short circuit to HIA
v8 and C. If observed and eligible counts for teachers 0 and 1 all
vanish, their scores are their priors, and the only needed comparison
is the interval for teacher 2 against teacher 0. Handle a single row
using this shortcut as soon as validation allows. Preserve normal
whole-batch validation and use a per-row shortcut in the subsequent
pass. Never bypass the invalid-count checks. Preserve the full general
case and the original C and HIA as matched controls.

Replay all archived prefixes from direct_poll_native and also measure
the exhaustive sparse domain c2+p2<=68, 0<=s2<=c2. For a dense
comparison, use the full triple product of 36 per-teacher triples
with c from 1 to 3, 0<=s<=c and p from 1 to 4. Repeat both synthetic
tests in lexicographic and deterministically reordered rows, reporting
each separately. Check output digests, retained activation counts,
malformed shapes, extremal values and late errors. Use the same
foreign ABI and native driver for both versions. Give build clocks
and gross single-row and batch timing, including empty calls, before
and after the change, seven alternating trials and a second run in
reverse order. Use a common native loop to compare the arithmetic and
wrappers, excluding Python per-row dispatch already measured by the
original study. Time corpus and argument preparation separately.

A sparse speedup could have a dense penalty. Test the two directly
and keep the full archived workload, without selecting the favorable
rows after timing. These replays and synthetic states offer no evidence
of a general purpose model training speedup.
