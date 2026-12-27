# A validated shortcut for two untouched alternatives

Use the interval comparison and slot order proved in direct_poll_native.
If c0+p0+c1+p1 vanishes, then each of those counts is zero by
nonnegativity. Validation gives s0=s1=0, so scores 0 and 1 are
respectively 72/132 and 68/132. Teacher 1 cannot win. Write d=1+c2+p2,
L=75+132s2 and U=L+132p2. After multiplying by 132d the complete rule
reduces to

* choose 2 if L>72d,
* otherwise choose 0 if U<=72d,
* otherwise query 2.

In the third case U>L, hence p2>0. Ties still favor slot 0 although
here 72d is even and neither endpoint is. Single-row inputs may emit
the result once all fields are validated. Multi-row calls still check
every row before storing any result. Their second pass uses byte sums
only after the bound of 68 on the total number of items is known.
A malformed large count cannot wrap the shortcut predicate in this
second pass. The single-row shortcut uses wider prevalidation sums,
and still requires every validity flag. Dense cases use the same
arithmetic and tie handling as the original.

The sparse domain has one triple for every nonnegative decomposition
of 68 as s+(c-s)+p+unused, so it has binomial(71,3) = 57,155 rows.
The dense test has (2+3+4)*4 = 36 possibilities per teacher and
46,656 rows. It exercises an always-false shortcut predicate and
deliberately excludes p=0 and c=0. Neither workload represents a real
distribution. The archived inputs and their original C/HIA binaries
are independently matched to their previous digests. Both new and
both old routines use the same native C loop and the same buffers.
Single calls and 4096-row calls are checked separately. The two
measurements of the same corpus alternate arm order and reverse
the corpus and build order in the second run. Raw clocks include the
entry and loop overhead. Process CPU excludes compiler subprocesses.
