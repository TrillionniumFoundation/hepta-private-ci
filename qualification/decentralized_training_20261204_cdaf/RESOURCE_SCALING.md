# Cell learning state, message cost and useful parallelism

This is an algebraic resource analysis of the published bounded Cell source-set
implementation, not a new performance benchmark or a wire-format measurement.
The source is commit `8a555f83d0ce3696ffcd26f7ad24c778a7f9cb22` in
`TrillionniumFoundation/hepta-private-ci`:

- [Moment accumulation and storage](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8a555f83d0ce3696ffcd26f7ad24c778a7f9cb22/codex-rs/hepta-neuron/src/cell_head_ridge_statistics_core.rs).
- [Original row identities](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8a555f83d0ce3696ffcd26f7ad24c778a7f9cb22/codex-rs/hepta-neuron/src/cell_head_ridge_statistics.rs).
- [Source-set preservation and aggregate arrays](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8a555f83d0ce3696ffcd26f7ad24c778a7f9cb22/codex-rs/hepta-neuron/src/cell_head_action_only_source_set.rs).

## Exact logical array sizes under the current profile

Let `d` be the non-bias feature width, `p=d+1`, `a` the action width,
`n` the total number of distinct admitted rows and `r` the number of normalized
source contexts. The current profile has `d<=64`, `n<=256`, `r<=16`.

One action-only statistics value stores a full `p*p` Gram matrix and an `a*p`
RHS, both in signed 128-bit integers. Their logical array contents use

`G(d,a) = 16 * (p*p + a*p)` bytes.

The source set deliberately retains all `r` original contributions and a
separate aggregate. Its moment arrays therefore contain `(r+1)*G(d,a)` bytes.
Each row identity contains three 32-byte digests. Normalized source rows and
aggregate rows together contain `192*n` bytes of these digest fields. Thus

`B(d,a,n,r) = (r+1)*G(d,a) + 192*n`

is a **lower bound on retained logical contents**, not an exact heap or RSS
measurement. It excludes cloned parent heads, scopes, recipe declarations,
vector headers, allocation capacity, solver copies, merge temporaries and
allocator overhead. It also excludes the encoder model itself.

For `a=10`, `n=256`, `r=16`:

| Non-bias width | One Gram + RHS | All source-set moment arrays | Moments + duplicated row identities | Original feature arrays only |
| ---: | ---: | ---: | ---: | ---: |
| 8 | 2,736 B | 46,512 B | 95,664 B | 16,384 B |
| 16 | 7,344 B | 124,848 B | 174,000 B | 32,768 B |
| 32 | 22,704 B | 385,968 B | 435,120 B | 65,536 B |
| 48 | 46,256 B | 786,352 B | 835,504 B | 98,304 B |
| 64 | 78,000 B | 1,326,000 B | 1,375,152 B | 131,072 B |

The last column is `8*n*d`; it deliberately excludes labels, identifiers,
consent and all other row metadata. It is a size reference, not a substitute
dataset or a claim that the representations carry equivalent authority.
The machine-readable calculations are in `RESOURCE_SCALING.json`.

This explains why sufficient statistics are not automatically a compression
scheme. A single aggregate can reduce repeated training work after many rows;
retaining a dense matrix for every small source group can use more memory than
the feature arrays. The published implementation makes that bounded tradeoff
to preserve original source contexts and exact subtraction/merge semantics.
It currently provides no network statistics codec, so none of these numbers
is a measured network payload.

The calculation suggests concrete scaling choices: keep small active feature
spaces, share immutable encoder results, store each authorized source
contribution once under its owner, and reference versions from circuits rather
than cloning the full training state into every consumer. Triangular storage,
low-rank contributions or a different numerical profile need their own exact
identity and qualification; they cannot silently replace the current full Q48
profile. Distribution of exact moments must also address the privacy issue
described in the main audit.

## Solver savings do not remove feature or verification work

For dense fixed features, constructing the Gram matrix scales as `O(n*p^2)`;
ordinary dense factorization scales as `O(p^3)`, with `O(a*p^2)` triangular
solves for the output channels. These are algorithmic orders, not measured
operation counts for the Rust implementation. Its fit receipt starts after
statistics construction; it therefore cannot represent total learning cost.

The value of removing repeated head BP depends on where the real time goes.
If a fraction `f` of the original end-to-end time is the portion eliminated,
even a zero-time replacement has ideal speedup at most `1/(1-f)` with all
other work fixed. For example, eliminating a component that occupied 10% of
the total can improve total time by at most about 1.111 times. This example
assumes that fraction; it does not assert a measured Hepta fraction.

Increasing a fixed readout's width from 64 to a transformer-scale width would
also square moment storage and cube a dense factorization. Current 64-feature
bounds must not be advertised as qualification of that larger setting.

## Put frequent feedback close to the data

For a causal path of dependent remote calls, completion time cannot be smaller
than the sum of the required communication delays and non-overlappable compute
on that path. Parallel independent branches can reduce elapsed time relative
to serial execution of those branches; they do not remove a dependency's
round trip. A feedback circuit that must await every remote response will
inherit that latency on every iteration.

Consequently, the proposed hierarchy puts frequent neural state updates and
shared tensor batches within a process, host or tightly coupled group. WAN
links exchange less frequent, bounded task summaries, expert artifacts and
validated updates. This is an architectural recommendation, not proof that
the current implementation has achieved that topology or a WAN speedup.

An append owner also has a finite critical path. If a signature commits to a
particular ledger predecessor, concurrent prepares at that same predecessor
cannot all be committed unchanged. A process adapter may serialize its
prepare/sign/commit interval under one owner, or a separately specified
protocol may reserve nonconflicting operations. The first option preserves
the existing signatures but makes observer latency part of that owner's
throughput bound. Per-user/per-owner sharding is a separate composition
problem; a single semaphore is not a global scalability proof.

More concurrent Cells can therefore provide useful parallelism only with
enough distinct useful work, bounded per-Cell state, controlled contention,
compatible feature semantics and independent evidence of additional utility.
Counting users, worker processes or allocated training hours establishes none
of those properties on its own.
