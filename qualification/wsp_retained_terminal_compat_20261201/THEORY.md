# Retained32 qualification with an explicit legacy terminal implementation

Status: DRAFT, no new numerical execution. The prior numeric235 qualification
remains FAILED. This document specifies a different implementation contract; it
does not reinterpret the previous backend's result.

## What is changed

The existing NumPy semantic, hidden, and four-row head expressions remain the
source arithmetic for this qualification. The new `raw_head49` is exactly the
prefix of the pinned `value_graph.strict_scores` through `logits`: separate
products in C float64 `(n, 4, 49)` arrays followed by `.sum(-1)`, in the original
256-row chunks. `ProductLayout` observes the actual reduction wrapper and rejects
a different shape, stride, dtype, axis, `where`, `initial`, or output argument.

The four resulting raw binary64 words are sent to the already built standalone
Rust trace19 executable. Its original source is Runtime commit
`8c76354a7be541eec4064703595a5b684dc56c59`; its ELF is 405,104 bytes with SHA256
`572c85acdbb99b0f2242f7db47cd36066b531aafa7a5478e815d90084a82c21c`.
The old terminal library is 5,496 bytes / `40f4828e...`; the later 5,712-byte
library in Runtime `72782bc...` adds an admission wrapper and comments. The old
CLI and trace implementation, rather than the later file identity, bind this ELF.

The terminal computes the original clipped-B, negation, exp, addition,
reciprocal, two separately specified products, and CALL/PUT subtraction order.
The exp core represents the bounded SVML lane algorithm using a fixed table,
integer range reduction, nine source `mul_add` operations, and the remaining
specified scalar operations. It does not call host exp or select a NumPy exp
dispatch. It is not a theorem of correctly rounded mathematical exponential.

The existing ELF contains compiler-builtins FMA fallback/FMA/FMA4 alternatives
and automatic initialization. Consequently, this study does not claim the
entire ELF is free of CPU dispatch or that a metadata feature flag identifies
the executed FMA path. The public phase records the selected CPU's Linux flags
and NumPy's FMA3/FMA4 feature observations, changes none of them, and requires
GLIBC at least 2.34. Every native response must report RN, gradual underflow,
DAZ/FTZ disabled, and masked floating exceptions. New-host word gates remain
mandatory despite all earlier component qualifications.

## Exact scope of the cache

The original closed failed prefix authenticates one returned 306-row X, H, and
KEEP raw4 for retained world 48. The old scientific result, original source
bundle, old protocol, original whole inputs, full five-head words, state order,
H slice, outer wait4, and whole-group cleanup all remain pinned. The cached H is
again compared byte for byte with the old reference H slice.

Only these three arrays are decoded from the failed prefix. Its scores and
belief are not accepted as a passed barrier or used to manufacture a reference.
The newly computed Rust terminal result for that cached raw4 must still match
the independently retained old KEEP frame. Missing worlds or failed word gates
never imply cached success.

The new public NumPy profile must match the cached run's frozen Python/ELF,
NumPy extension, mapped wheel binaries, dispatch, numerical mode, and reader
fields before any private array decode. Relocated wheel paths, the selected
single CPU ordinal, and accrued MXCSR status flags are explicitly excluded;
numerical binaries and dispatch fields are not excluded. A mismatch stops this
identity. It neither recomputes the cached model path nor selects another host
profile to obtain a match.

## All original numerical gates remain

1. Authenticate the same six complete original input files and the original
   reference containers before numerical use. Authenticate the four closed
   cache files and whole ELF. All actual paths are still unset in this DRAFT.
2. Install the pinned public wheel offline, record and fsync the public profile,
   apply the predefined platform/mode rules, record native metadata, and apply
   the cache-profile equality gate. The public setup retains the 15 CPU / 20
   wall subbudget inside the original body budget.
3. Decode the fixed five heads and all original graph/state/H/reference frames.
   Require the original nonhead and B49 protection and the original R0/B0 scope.
4. In the original 32-world order, reuse only the first-world cache and compute
   the other 31 semantic/H calls. All 32 complete H word comparisons must pass.
   Compute the KEEP and FIXED48 terminal frames and compare every raw4, belief,
   and six-score word with the two saved references. This gives 64 complete
   frame gates; no weaker tolerance or action-only comparison substitutes.
5. Only after every preceding gate passes, compute the other three fixed heads
   in all 32 worlds. The immutable B raw word, belief, and terminal score words
   must equal KEEP. Each of their three mutable rows is checked against the
   unchanged integer RN49 oracle, including all 49 multiplications and the
   specified 49 additions. Returned words are durable every at most 32 rows.

All comparisons distinguish signed zero at the word gates. There is no new
reference head, graph construction, DP, optimizer, entropy, or candidate choice.
Passing the retained32 qualification would establish this composed retained
input result under the admitted capsule. It would not prove equality on every
future state, task quality, or production adoption.

## Work and cost accounting

| Work | New work | Authenticated reused work |
| --- | ---: | ---: |
| Semantic and hidden calls | 31 each / 14,107 rows each | 1 each / 306 rows each |
| Four-row NumPy head calls | 159 / 71,759 rows | 1 KEEP call / 306 rows |
| Rust terminal leaf calls | 160 / 72,065 rows | 0 |
| Source exp `mul_add` calls | 648,585 | 0 |
| Source remainder-square products | 72,065 | 0 |
| Source downstream RN operations | 432,390 | 0 |
| Returned trace words | 1,369,235 | 0 |
| RN49 oracle dots | 129,717 | 0 |
| RN49 integer multiplication / addition simulations | 6,356,133 each | 0 |

Source operation counts are not machine instruction counts. The bridge keeps
attempted calls, returned process records, complete binary frame observations,
checked rows, and source-derived successful work as distinct fields. A complete
response that fails a word or numerical-mode gate remains saved; operation
counts for an unauthenticated or incomplete response remain UNKNOWN, not zero.

The body budget is 300 inclusive CPU seconds and 360 wall seconds. Inclusive
body CPU is the science process's `RUSAGE_SELF + RUSAGE_CHILDREN`; loop self CPU
alone is not the total. Each unchanged leaf helper has its original 2/3 CPU,
128 MiB AS, 1 MiB FSIZE, at most 5 wall, and 5 cleanup limits. The outer P_ALL
owner remains 370 child wall / 5 cleanup, with 320 CPU / 390 wall acceptance;
the external wait4 includes owner and its waited descendants. Nested leaf
receipts are diagnostic breakdowns and are not added to that total again.

## Failure preservation and retention

Each new NumPy raw4 is fsynced before shape/layout/word comparisons. The original
native request, claim, stdout binary, stderr, and process receipt remain under
a unique increasing leaf directory. There is no second attempt at a failed or
unknown leaf. An unknown child receipt forbids stream traversal by the bridge.

Only after the whole writer group has been reaped does the owner pack the
bounded native prefix into `science/NATIVE_LEAF_RESULTS.zip`. That pack is
bound by OWNER_FINAL and the outer member manifest; it is not falsely inserted
into the science RESULT written before owner collection. The native prefix has
a 20 MiB cap and at most 800 original leaf files. The original 64 MiB complete
archive and 545 outer-member caps are unchanged. The inherited external
observer may hash its own stdout/stderr snapshot on UNKNOWN; such a snapshot
does not authorize scientific/native traversal or completed publication.

The original failed qualification, unknown unrelated cloud requests, prior
costs, and original Fresh5 study state are unchanged. New Fresh5 execution must
explicitly use the same terminal route; attaching a qualification receipt to a
runner that still calls `np.exp` would not satisfy this contract.
