# Conditional correctness of the R1 metadata index

For one validated array with m chunks, let o_i be offsets and c_i positive scalar counts. Validation enforces o_0=0, o_(i+1)=o_i+c_i and o_(m-1)+c_(m-1)=N. Offsets are strictly increasing and chunks partition [0,N).

A valid request has integer start s and count n with 0<=s<=N and 0<=n<=N-s. If n=0, no payload chunk intersects the request. The candidate returns empty bytes and an empty selected-ID tuple while public accounting records an accepted successful request.

For n>0, s<N. Exactly one j satisfies o_j<=s<o_j+c_j. Therefore bisect_right(offsets,s)-1 returns j. The indexed loop starts there, copies intersections in ascending order and stops at the first offset at or beyond e=s+n. Every skipped prefix chunk ends at or before s; every skipped suffix chunk begins at or beyond e.

The selected chunk order therefore equals the original full scan. Assume successful construction, identical initial cache contents/LRU order/capacity and identical ordered provider return-or-exception streams. The other twelve reader methods are unchanged. Induction over the ordered selected chunks then gives equal returned bytes, selected identities, cache/counter state and first-error/verified-prefix behavior. No partial result is returned. This does not claim Python class-object identity between separately loaded source modules.

The provider-stream premise matters: a time-dependent provider can return different results when implementations call it at different times. The index proof alone does not equate those external executions.

The indexed loop examines k entries if it reaches the last chunk, or k+1 if a following nonintersecting sentinel exists. The fixed head/middle/tail/empty probes use 2,4,1,0 visits rather than claiming exactly k for every nonempty query.

Index construction traverses all chunks and retains one tuple reference per existing offset integer, plus mapping/tuple containers: O(M) additional work and reference storage. Binary search and direct indexed iteration give O(log m+k) metadata selection. This does not bound complete hashing, data copying or transport.

The proof does not equate behavior under allocation failure, corrupted private instance state, concurrent external mutation or a different provider response sequence. Index memory is additional. Full materialization is unchanged source but is not called by the new comparison.

This source-level argument is conditional on the stated invariants. The separate finite comparison has now completed: its 24 original traced entry records match the head/middle/tail/empty counts at all three fixed sizes. Internal bisect comparisons were not measured; their logarithmic bound is analytical. Independent saved-output reconciliation has also completed without importing or calling the candidate or oracle. Neither the proof nor the finite checks establish end-to-end throughput.
