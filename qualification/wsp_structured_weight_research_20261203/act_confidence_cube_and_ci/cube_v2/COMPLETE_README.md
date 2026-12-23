# ACT confidence cube v2: complete private evidence

This package preserves the single reviewed v2 qualification and the complete first failed attempt.

The v2 result proves 336 positive conditional lower bounds on the original 42 fixed input rows, covering B in {1,2}, epsilon_G in {0,1}, and original/current stored-F32-matrix centers. These are conditional expression-profile certificates. They do not certify opaque BLAS/GELU conformance, the historical F64 norm filter, PRICE quality, changed pooled features/W1, or production eligibility. PR304 claims are unchanged.

The first attempt failed before numerical bounds because of an unnecessary parent/current scorer-word equality assertion. The parent and current complete artifacts and their separate tensor schemas are retained. The v2 removes only that assertion and makes the three artifact/scorer roles explicit. Failure combined CPU was 0.436296 s; the byte-only diagnostic was 0.000746731 s; successful v2 combined owner/child CPU was 3.121684 s. Both qualification attempts total 3.557980 s, excluding separately recorded preparation/hash/packaging/transport work.

FROZEN bundle contains exact source, proof, input references, raw input bytes, and all 42 full original feature files. Complete source/expected/output identities remain available in the owner/protocol/manifests. Private checkpoint and feature bytes must not be committed to public Git.

New scientific execution: 8,300,544 exact W1 input products, 10,752 reconstructed units, 64,512 independent source-group comparisons, 21,504 cube-unit bounds, 43,008 hidden-unit boxes, 336 row/center bounds, 128 RNE32 products plus 128 additions and 256 midpoint checks. No new neural graph/GELU/backbone/gradient/DP/optimizer/candidate calls.
