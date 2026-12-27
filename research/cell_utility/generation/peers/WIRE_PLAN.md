# Exact transfer of reusable public generation tables

The [routing study](README.md) budgets a naive per-symbol probability
request. Keep the same frozen opening routes, profiles, count keys,
interpolation weights, two preferred cells, labels and public data.
This experiment only permits tables trained on that public simulation
archive. The encoding recovers literal suffixes. It is not suitable for
transmitting private trajectories or personal training updates.

Design a local binary format with a fixed generation, cell number, size,
count and target mass. Use unsigned canonical variable-length integers
for differences of ordered transition IDs and for counts. Compare with
fixed 64+32 bit pairs, and with the same byte stream compressed using a
standard library lossless codec. Check bounds before decoding, reject
bad lengths, counts, invalid targets, out-of-range IDs, unexpected cell
or generation, nonminimal encodings, nonmonotone IDs and corrupt frames.
Bind to a separately retained digest of the expected public table. Do
not implement network authentication or transfer any untrusted object
serialization.

Transfer a full bank within the local machine over actual interprocess
pipes with explicit byte lengths. Count application request, response
and framing bytes and compare to estimated per-symbol requests. Rebuild
the global model from the transferred public tables. Require exact
equality of all sparse indices and integer counts for all eight cells
and G. Verify both exposed panels against the original posterior results,
using frozen untransmitted centroids as a shared prerequisite. Decode
and score, not just encode. Report wall and CPU where measurable.

Given the observed sequence of ordered route pairs in file order,
analyze a second deployment where G is already local. Replay cold
least-recently-used caches with capacities 2, 4, 8, fetching the nearest
pair at each dialogue. Protect both required entries during eviction.
Count misses, payload bytes and the minimum number of misses when future
pairs are known (small finite-state DP or proven exchange argument).
These miss costs are modeled. The comparison must include an empty cache
and distinguish whole-panel amortization from one dialogue. No duplicate
use credit, privacy claims, WAN timing or deployment. Tests must include
drop, stale frame and byte corruption, and a small exhaustive caching
oracle. No conditional weights, rows or per-dialogue records in Git.
