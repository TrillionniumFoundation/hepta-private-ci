# Estimate sparse repeated categories from bounded occupancy bitmaps

Use only all 333 training accounts at 8 and 32 partitions, nested
as in direct_cancel_scale. Hold out the same tasks with no online
status purchases or key lookup. Study whether high duplication
bias in a locally deduplicated table can be reduced without
transmitting complete key lists. The computation is local and
uses only the archived public simulator. Sparse masks can reveal
membership. This is not a privacy mechanism.

For each of the nine period-category cells keep the count of
locally unique observations summed across parties. For a nonempty
cell whose partial sum is at most m, also keep an m-bit occupancy
bitmap of the public flight/date keys in that cell. Merge with
bitwise OR. Drop a bitmap if the partial count exceeds m. At the
root, when a bitmap is present, estimate distinct count by matching
the expected occupied bins, clipped between obvious lower and
upper bounds. Otherwise keep the sum. Charge all partial sketches,
headers, confirmations and final table distribution. Compare
m in 32, 128 and 512 with sixteen fixed hash maps from the
cancel-bitmap-v1/{0..15}/ prefix. Report all maps including poor
ones. No selection among map identifiers or m on held outcomes.

Compare the dense count baseline, central exact deduplication,
a raw-occupancy control treating collisions as actual duplicates,
and the identical-size negative control in which each key is
scoped to its observing Cell before hashing. Measure training count
error and the held Brier effect separately. Include each number
direction, average and worst maps, active payload bytes and fees
at 1/100000 per byte. For 8 Cells refer to prior measured exact
dedup transmission costs separately. Make no universal claim from
one archive. Freeze training and predictions before scoring.