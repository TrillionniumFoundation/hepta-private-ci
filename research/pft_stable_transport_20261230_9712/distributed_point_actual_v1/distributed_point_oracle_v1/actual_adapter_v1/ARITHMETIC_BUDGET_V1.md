# Point-query arithmetic budget V1

This is a source-derived upper bound, not a timing or communication measurement. It is bound to point_oracle.py SHA256 628d80375cd7e9c25de9efd1cf1642cca9a76faefe43654dabc4490025592b9e.

The sealed full envelope has 764 columns and 1619 retained segments (the successful prior central-all batch and central_vs_forward_visible comparison). Adding the core's one energy line per column gives 2383 scanned affine lines per query. The implicit zero is an initialized maximum and incurs no line-evaluation arithmetic.

The core counts explicit Fraction add/subtract/multiply/divide/ceil calls; it does not call these counts machine instructions. Parsing, gcd, comparisons, checks and memory/serialization are additional work, separately bounded/measured by the implementation and operator.

- Preparation: 23 operations for the seven principal minors; 7 per column for the two energy-line coefficients and w²; 1 addition per column for c. Total at most 23+8×764 = 6135.
- Interior query: 11 operations per worker for q/d/aq; 2 per scanned affine line; 24 per column for energy and both derivatives; 25 for head and the four-worker reduction. Total at most 11×4+2×2383+24×764+25 = 23171.
- The initial u=1 query omits 3 right-derivative operations per column and 5 right-reduction operations. Total at most 20874.
- Full-domain cutoff plus initial support/gap check: at most 19.
- Each of at most 96 midpoint rounds adds at most 2 midpoint operations, 11 support operations and 1 gap comparison subtraction, in addition to the query. Exact subgradient termination only reduces this work.
- Final gap and squared-distance enclosure add 2.

Thus the explicit Fraction-arithmetic upper bound for this fixed input and maximum round budget is

    6135 + 20874 + 19 + 96 × (23171 + 14) + 2 = 2252790,

strictly below the unchanged 5,000,000 core cap. There are at most 97 logical point queries and 388 worker responses. A 32768-byte response cap is a bound, not its actual size.

The adapter separately validates the sealed segments. Four endpoint-evaluation operations per segment plus two per adjacent join give 4×1619+2×(1619−764)=8186 envelope-validation operations, below its separate 200,000 cap. No Gram is recomputed. The only parameter-array member decoded is w once.

Fraction bit limits, runtime, memory and serialization can still reject. The fixed 120 CPU-second / 180 wall-second budget does not assert this job will finish or meet target_gap. Unknown termination or an unmet target must remain explicit in the actual receipt. Initial-distribution and physical-network costs remain unmeasured.

