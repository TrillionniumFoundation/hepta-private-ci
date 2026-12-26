# Send the high three residual bits before paying for the low five

Keep the frozen [signed enclosure and four-byte first projection](../gradient_bounds/PLAN.md),
input assignments, models, eligibility rule, source order with nine-bit
permutation, real and stress panels, and fixed 32, 35 and 40 bytes per
row in batches of at most 512. No refitting, new labels or gate tuning.
Reopening these public rows after the known 35-byte coverage failure is
a cost and reliability study. Lock code before scoring.

## Refinement

Use exactly the previous eight-bit rank per coordinate. First send the
three most significant bits as a zero-padded two-byte packet per
remote, for 14 bytes per selected row. Propagate the corresponding
larger interval. If needed and affordable send the remaining five bits
in four bytes per remote, for 28 bytes per selected row. Reconstruct the
original rank exactly and apply the original full-precision fallback.
Verify box containment against the uncapped reference, rank identity,
packet sizes, endpoint and tie conventions and malformed packets.
Account for both requests even when every bit is zero.

## Scheduling

Keep the initial 28n data, first seven bitmaps and two-bit final status.
For one or two waves of high bits use one two-byte count per endpoint
per wave and a final zero count. For m high-bit rows transmit a low-bit
request bitmap and an exact request bitmap, each scoped to these m
rows and separately padded at all seven endpoints. A full reply may
skip the low bits. When no wave is affordable send an empty selection
in the first bitmap and stop. Remaining unresolved rows must abstain.

Let B be mandatory bytes. For w positive waves, m high-bit replies, l
low-bit replies and k full replies the batch costs

    C(w,m,l,k) = B + 14(w+1) + 14m + 14 ceil(m/8) + 28l + 280k.

Reserve q equal to the largest affordable number up to the count of
uncertain rows satisfying C(1,q,0,q) <= Q, or zero. Each high-bit wave
uses the largest prefix allowed with enough reserved for q minus all
already resolved uncertain rows, assuming additional replies resolve
none. Allow the longest affordable low-bit prefix of remaining positions
under the same protection. Resolve as many pending rows exactly as the
balance permits, in the same order. Prove q is satisfied for successfully
delivered packets and report floor, requests, coverage by class, total
and peak cost, status and decision errors, latency stages and failure
cases. No valid action after missing required data.

Compare to the prior signed eight-bit protocol at each limit. Require
at least 99% real coverage in every model at 35 bytes, fewer abstentions
than the prior signed protocol at this cap in every model, zero interval
misses and disagreements on all panels, no floor failures or overspend,
and identical reconstructed full ranks. Retain any negative results.
This is a logical protocol study. Transport time is a separate question.
