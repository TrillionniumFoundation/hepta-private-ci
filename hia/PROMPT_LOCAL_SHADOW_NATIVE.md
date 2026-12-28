# LocalShadow native decision slice

`calculate_local_shadow` is an existing authority-free public API. With `hia-native`,
the complete original structural validation and greedy plan execute in
`prompt_local_shadow.hepta`. The original default implementation and its full
tests remain unchanged behind their original mode. The existing Intelligence
`lane_f_shadow_vertical` test calls this API; this change does not claim a new
Agentd runtime call, durable owner, activation or whole-owner qualification.

The original bounds remain 127 factor candidates, 16 selected factors, 512 pair
interactions, 512 hard constraints and a 1,000,000 token budget. Single-factor
selection still accepts all 127 factors. Multi-factor pair completeness is
checked over the entire supplied set. Gains retain the complete i64 bit domain;
costs and limits retain full u64/64-bit-usize values. BTree peer order, intermediate
checked additions, Conflict/Requires semantics and first-error priority remain.

The three fixed buffers use 384,008 input bytes, 953,352 reply bytes and 710,920
mutable workspace bytes. Each remains below the unchanged 1 MiB safe-bridge cap.
The reply contains exact input echo, selected indices, accounting and the complete
bounded per-round candidate witnesses. Rust verifies each supplied witness and
the reported winner before binding original objects. It does not sort, construct
an alternative plan or fall back to the host algorithm. Original canonical
digest functions remain in their current owner and are unchanged by this slice.

Error replies are also admitted against the original execution order. A domain
error must satisfy every constraint before its exact supplied location. A signed
arithmetic error includes all completed selection witnesses and either the first
failing ordered pair addition or the returned pending winner whose total-gain
addition overflows. Later unexecuted rows remain zero, and no partial proposal is
published. Token-accounting failure is rejected: positive selected cost is at most
remaining, and completed cost plus remaining equals the original budget at most
1,000,000, so the original unsigned checked additions/subtractions cannot fail.

The immutable baseline is bf2a4dcaccf34248cd1da43606d7b14b2b3bf6d4, with complete
original algorithm, validation, digest, original tests, original caller tests,
four type modules and Cargo lock retained under `tests/fixtures/prompt_local_shadow`.
The raw gate executes the complete original Rust modules in checked and optimized
profiles, both actual native symbols, and the complete live typed caller in both
profiles. It compares full proposals including all four digests and exact error
objects. Non-allocatable raw count headers are explicitly separate supplements.
Malformed/short input no-write checks, complete boundary frames and concurrent
independent buffers are required. Coordinated-reply mutation tests execute the
real native entry inside the original crate's native test lane.

This document describes implementation and required gates. It does not record a
successful native build or consumer run and does not transfer historical results.
