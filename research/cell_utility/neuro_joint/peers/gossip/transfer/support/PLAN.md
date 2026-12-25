# When is it safe to transmit only sixteen of thirty-two prior slots?

Retrospective follow-up to the [overlap trial](../overlap/README.md)
using the same pinned public all92 panel. The observed unrounded plain
six-bit membership diagnostic motivated this question. Keep the fitted
models, all 32 visible prior coordinates as projection inputs, the same
nonnegative solver and the same test splits. Never choose members or
parameters by inspecting scoring rows. Freeze all readouts before scoring.

## Conditional code, not a change in allowed inputs

Let S contain slots whose immediately preceding role is a tool exactly
when the last assistant action was a tool call. Among the 32 structurally
possible slots, 16 satisfy this relation. A sender may omit the remaining
slots only when it has a local fit-support witness disjoint from them AND
all their native priors equal 32768/65535. Prove this constant from the
hierarchical fit. Check both predicates. Malformed inputs fail closed,
missing witnesses and any local disagreement force a full-width message.
Do not assume validation or future actions satisfy the relation.

One upward pass carries six-bit membership histograms and sums of priors
rounded to eight bits. Each subtree with any mismatch uses 32 coordinates.
A full-width flag propagates monotonically even if deviations cancel.
One downward pass sends group means at nine bits, full width on a global
mismatch. The flag fits in the 19-byte header. Reconstruct every omitted
integer exactly from the histogram, including both rounding stages.
Compare with all 32 coordinates at the same precision on every draw.
Any extra fallback traffic counts against the 14,850-byte target.
Show actual leaf and all-wide fault cases, an inconsistent prior versus
support flag, and future inputs outside S. Explicitly assume honest local
code. Never claim a verifier can infer honesty from a shortened message.

## Fixed comparisons

The primary rule is ordinary six-plane overlap with eight-bit up and
nine-bit down. Also report folded planes and independent uniform random
patterns. Each uses both the previous 32 seeds (2412290 through 2412321)
and 32 prespecified fresh seeds (2412322 through 2412353) on the same
already exposed tasks. Average metrics within task across all seeds in a
block. No ensembling or seed selection. Use the previous full-width
four-bit exchange and unpaid unrounded moments as precision controls,
plus direct full, local and compact central references. Count raw and
actual wire bytes, support coverage by stage and solver/reconstruction
errors. Verify live 48-process POSIX tree delivery for at least the
primary rule and fallback, keeping fixture bytes separate.

Primary descriptive pass requires, on the fresh seed block, a Brier
increase no larger than 0.001 and hit loss no larger than 0.005 against
direct full for each domain plus at most 14,850 peer bytes per primary
draw. Report whether this also holds for the previous seeds. Include
paired task intervals with 4,000 draws, seed 2412267, seed dispersion,
all failures and the information exposure. Fresh projections are not
fresh tasks. No anonymity, privacy, online learning or user claims.
