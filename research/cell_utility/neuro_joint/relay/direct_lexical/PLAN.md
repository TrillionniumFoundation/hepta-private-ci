# Does a single additional lexical vector recover useful cross-owner information?

Use the same exploratory, prequential, whole-task streams as the
[history-only experiment](../direct_history/PLAN.md). The previous
results are exposed. Keep all 12 streams, the 8 owners, 4 waves and
the frozen credit schedule. No new held-out labels, users or sockets.

## Formation and timing

Choose the first 16 or 64 history bits, always with intercept, and keep
the 8-bit history center. Retain the exact historical moment frames
from the earlier test. For each owner i let Hᵢ, Xᵢ and yᵢ be its history
matrix, 256 lexical coordinates and responses on its entire current
prefix. Compute the local history ridge coefficient aᵢ with penalty 4.
Append a quantized vector Xᵢᵀ (yᵢ − Hᵢ aᵢ) to that owner's upload. This
is recomputed on the full prefix at each exchange and replaces the
previous lexical contribution. Only the new pending history moments
are added. Do not award credit again for an old row.

Use one uplink frame per remote and one center frame per remote.
Append 256 lexical coefficients to the history center before the
one-byte terminal confirmations. For lexical uplink and downlink
alike use eight 32-coordinate blocks, each with a signed 16-bit power
of two exponent and either 4- or 8-bit signed codes. Quantize all
eight lexical inputs including the root. Round the root model with
the same codec as recipients. Preserve the original per-wave
scheduler, eight schedule bytes, deferrals and final charges.
The primary format is 16 history bits and 4-bit lexical exchange.
For 4 bits also test forcing the 8-bit exchange schedule, paying
only actual bytes with a separate virtual balance. Every forecast
uses only prior installed coefficients. Compute a separate local
ridge edit around each center and keep unedited predictions.

## Controls and costs

Compare the following at identical bytes, widths and exchange times.

- Isotropic approximation, dividing the received sum by 4+n/256
  where n comes from the existing history counts. This is primary.
- Measured diagonal of the root's local lexical Gram multiplied
  by n/n₀, plus 4. No new remote statistic.
- Identical history-only path, using all-zero lexical fields.
- Identical method to the primary but permute lexical coordinates
  separately for each of the seven remote owners, leaving the root
  unchanged. Use a fixed permutation across waves and reversals.
- Identical method to the primary but randomly reassign the seven
  remote owners' labels within each owner and original new wave,
  then recompute the lexical contribution. Preserve true labels in
  the history update and local edits. Keep the root intact. Use the
  earlier fixed permutations for those labels.

For diagnosis only, compute exact binary64 lexical ridge and exact
diagonal fits on the pooled X and local history residual target.
Also solve the exact joint pooled history-plus-lexical ridge.
Check the local residuals, measured diagonal, isotropic error and
lexical coefficient and objective gaps. These central diagnostics
require extra data, and are not billed as available to the root.
Retain previous pooled, leave-owner-out, history-only, shared gradient
and local readout controls. Record all adverse comparisons, timing
including extra matrix and encoding work, and exact bytes of actual
and deferred updates. Report task-equal Brier and strict .5 hits for
all and later waves. Source lock first, then run two independent
offline replays and compare non-clock outputs. No claims of privacy
or external service consumption follow.
