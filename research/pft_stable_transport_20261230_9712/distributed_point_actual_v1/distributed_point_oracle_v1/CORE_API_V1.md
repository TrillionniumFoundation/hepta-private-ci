# Point-oracle core V1

The pure-standard-library interface is:

    solve(G, columns, ownership, context, *,
          target_gap=Fraction(1, 2**100), max_rounds=96,
          limits=None, trace=None)

G is a symmetric 3×3 matrix of exact Fraction/integer values. Seven nonempty principal minors are checked; gvv and sum(w²) must be positive. Columns are an ordered tuple of (consecutive_index, w, affine_lines), with each line (alpha,beta); implicit zero and the exact energy line are included internally. Ownership maps distinct bounded worker strings to nonempty, disjoint index tuples whose union is all columns. Context is exactly 64 lowercase hexadecimal characters, supplied by an outer source-binding protocol; it is not an authorization or honesty proof.

PointOracle exposes encode_query, decode_query, worker_reply, decode_reply, aggregate and query for independent logical transport checks. Messages are canonical compact ASCII JSON. Fractions are reduced canonical hexadecimal numerator/denominator records. Context, exact u and round are checked on every response. At u=1 right is null. Internal responses require both exact one-sided derivatives. Aggregation rejects a missing, duplicate, unknown, or extra worker before reducing the complete set in sorted worker order.

Limits may only decrease the fixed caps: 768 columns, 8 workers, 8192 input affine lines (before implicit zero/energy lines), 8192 reduced-fraction bits, 5,000,000 explicit Fraction arithmetic attempts, 128 midpoint rounds and 32768 bytes per canonical query/response. Explicit arithmetic includes add/subtract/multiply/divide/ceil. Parsing, gcd reduction, comparisons and type/identity checks are not represented as machine-instruction counts; their bounded logical checks and fraction checks are separately recorded. Byte ceilings and time/memory limits belong to the caller's operator as well.

Trace must be an empty ordinary dict. It receives preparation, arithmetic and protocol attempted/completed counters before work occurs, exact serialized message byte counts and hashes, and failure state if a budget or protocol gate rejects. Query broadcast accounting is logical payload bytes × recipients; response payload bytes are the actual canonical messages emitted. Received bytes are a separate decoding-work field and must not be added again to logical transport cost.

The solver evaluates u=1 first, checks its left derivative, otherwise derives a strict positive-domain cutoff and uses fixed-budget midpoint queries. Each support lower is evaluated on a bracket proved to retain the global minimizer. Historical supports and feasible queried energies produce exact lower/upper bounds. An exhausted round budget does not claim that target_gap was met. best_u may be an earlier point outside the final bracket, with the reported strong-convex distance enclosure still valid.

No model arrays, NPZ files, candidate construction, F32 conversion, physical network or initial-distribution cost is executed or measured by this core. Its result remains conditional on correct local worker computation and on the externally bound common geometry/envelopes.

Qualification V1 is new and synthetic. Independent vector-norm evaluation and exact one-sided quadratic interpolation check the point formulas. Two small calls to the separately frozen full-piece reference are explicitly counted; no old test suite or actual science run is repeated. The resource wrapper reuses the reviewed cleanup helper unchanged, verifies frozen qualification source identities and records complete child cost. The actual solve is reserved for root after independent source review.

