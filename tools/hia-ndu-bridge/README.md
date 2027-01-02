# HIA bridge to the original NDU algorithms

This standalone executable calls `codex_hepta_ndu::evaluate_recursive_utility`
and `codex_hepta_ndu::evaluate_candidates_with_policy` through the current
`hia-native` owner routes. Both direct owner dependencies enable that feature
unconditionally, including when the bridge is built with `--no-default-features`.
The existing NDU and type adapters call the admitted HIA kernels for recursive
utility, aggregation, candidate admission, Pareto/scalarization, preference,
fixed-point arithmetic, identities and numeric rescaling. The JSON transport,
typed validation, receipt assembly and host driver remain Rust. This is a
partial production route; `whole_ndu_owner_rewritten` is false.

Its own Cargo workspace and lock describe this executable and its dependency
closure. Its lock uses the current application lock versions and checksums, and
its resolver preserves the same local getrandom platform patch. The application
workspace and Bazel dependency graph remain separate.

## Native build inputs and identity

Build on the repository's supported Linux x86-64 GNU target with its current
`codex-rs/rust-toolchain.toml`. The dedicated workflow reads the exact compiler
revision from `hia/toolchain.json`, runs the original cold source preparation,
and invokes the complete `hia/build.py` native-selfhost route with GNU archive,
symbol naming and shared linking. This is the declared route for the locked
`libc-calloc-free-v1` allocator profile, including both Gaussian owned modules.
The source CLI's cold preparation remains separate evidence; this route does
not use that CLI to produce component objects. Its custody record uses
`codex.hia.native-selfhost-custody.v1` and explicitly records that distinction.

Set `CODEX_HIA_NATIVE_LIB_DIR` to that freshly produced native output. The
existing `codex-utils-hia-native` build script admits the current source bytes,
toolchain and compiler, the selected build route, link receipts, exact objects and
archives before staging the captured bytes for static linkage. The workflow
also re-admits and retains the complete locked module/FD inventory and all three
fixed-point compiler images, then exercises isolated damaged-artifact refusals.
Admission of the full bundle does not claim every module is used by the bridge;
its existing feature closure determines the actual linked owner routes. Missing or
stale native inputs stop compilation; there is no Rust evaluator fallback.

The four original compile-time identity variables remain required:
`HEPTA_NDU_SOURCE_COMMIT`, `HEPTA_NDU_SOURCE_DIGEST`,
`HEPTA_NDU_BRIDGE_DIGEST` and `HEPTA_NDU_RUSTC`. The workflow inventories the
current owner and bridge source, the HIA kernels and build helpers, and records
the actual native artifact inventory alongside the final binary digest. The
wire identity retains its original schema and fields and additionally records
`execution_backend: "hia-native"`, `host_transport: "rust"` and
`whole_ndu_owner_rewritten: false`.

The corresponding public Hepta transport is `hepta/hia_ndu.py`. Its recursive
build entry is `tools/build_hia_recursive_ndu_bridge.py`; the similarly named
`tools/build_hia_ndu_bridge.py` builds a different candidate-ranking adapter.
A caller using the recursive builder must supply the current native artifact
environment. Its original Rust-only inventory does not replace this workflow's
HIA source, build-route and artifact evidence. A finite profile pinned to an older
source commit and Rust version remains a distinct profile.

## Protocol

One bounded JSON request is read from stdin, one JSON response is emitted, and
the process exits. `--identity` returns the identity embedded during compilation.
The request schema is `hepta.hia.ndu.request.v1`. Unknown or repeated fields,
floating-point integers, invalid identities, over-limit inputs and missing
required fields reject. The input limit is 1 MiB, with at most 128 candidates
including a literal `abstain`. Each path contains 1 to 512 ordered events.

The complete request contains:

| Field | Meaning |
| --- | --- |
| `objective_digest` | Frozen objective, including semantic and performance contract |
| `snapshot_digest` | Exact IR, target, verifier, owner and resource state |
| `generation` | Nonzero immutable generation |
| `utility_unit` | Bounded stable identifier for the registered utility units |
| `resource_unit` | `nanoseconds`, `microseconds`, `bytes` or `modeled-work` |
| `risk_unit` | `probability` |
| `resource_budget_q32`, `risk_ceiling_q32` | Nonnegative hard ceilings |
| `candidates` | Fully disclosed paths and independent evidence identities |

All numeric quantities use signed Q32 integers. Risk and uncertainty are in
`[0, 2^32]`. A candidate contains `id`, `verified`, `verification_digest`,
`support_digest`, `resource_cost_q32`, `risk_q32`, `uncertainty_q32`,
`terminal_q32` and `events`. Each event contains `event_digest`,
`preference_digest`, `instant_q32` and `discount_q32`.

The original recursive function computes the complete supplied continuation
backwards, with its original ties-to-even arithmetic. Actual or modeled refusal,
rollback and control costs belong in their event's net instantaneous utility;
the resource total separately constrains feasibility. Costs must not be counted
twice in the net utility. The aggregate resource field is supplied evidence, not
an instrumented measurement made by this executable. Projected/clamped utility
is rejected by this bridge profile.

The original evaluator then rejects the supplied hard violation, risk ceiling
and resource ceiling failures before Pareto comparison. Ties return the native
unresolved frontier; no candidate ID is used as a hidden tie-break. A literal
`abstain` candidate is mandatory in every request, with exactly zero utility,
risk, uncertainty and cost. A negative-value optimization can
therefore lose to stopping. Choosing an existing useful baseline is represented
by a separate `stop` candidate with its actual terminal value.

The response binds the raw request SHA256, objective, snapshot, generation,
source identity, per-path native recursive receipts and native evaluation/policy
digests. Its authority is always `DENY_ALL`, and `safety_certificate` is false.

### Bounded persistent transport

`--stream` starts one native process and emits an identity handshake. It accepts
at most 256 newline-terminated requests, each bounded to 1 MiB before parsing.
Every request still passes through the original typed decoder and original NDU
evaluation functions. It emits a numbered response with the exact request digest;
there is no evaluation-result cache. Partial frames and invalid requests terminate the process with error.
On the 256th complete request, the process emits that response and exits
immediately, without waiting for stdin EOF or another frame. Any 257th frame
is left unread and receives no response or evaluation; callers must open a
new session. This prioritizes bounded shutdown over detecting oversend in
the already exhausted session.

The companion `hepta.hia_ndu_session.NduSession` executes a sealed Linux memfd,
checks the actual process executable inode, and verifies the handshake, sequence,
source identity, objective, snapshot, generation and raw request digest. Timeouts
or protocol errors close the session; later requests need a new owned process.
This amortizes process startup only. Native compilation, startup, each decision,
all proof/build/measurement work and shutdown remain costs of the experiment.
It is still advisory and is not a safety certificate, hostile-code sandbox or
evidence of a net performance advantage over a matched control.

## Boundary and validation

`verified` and verification/support digests report upstream decisions. This
transport cannot authenticate them or prove code equivalence, memory safety,
resource lifetimes, ABI compatibility or deployment permission. The compiler
must independently verify candidates before evaluation and revalidate the chosen
code at its deployment boundary. A locally trusted identity manifest detects
build drift; it is not remote attestation against a compromised build host.

The supplied candidates are complete deterministic or pre-evaluated paths.
The bridge does not invent missing branches, identify unknown transition laws,
solve an unrestricted stochastic control problem or certify global optimality.
Its disclosed scope is `bounded-supplied-candidate-paths-only`.

Public Hepta's `tests/test_hia_ndu.py` exercises the actual executable. Set
`HEPTA_NDU_IDENTITY` to the builder's identity manifest, then run that test with
unittest discovery. Tests cover a two-step continuation with later refusal and
stopping, independent fixed-point recursion, infeasible high-utility candidates,
explicit abstention/ties, stale identities, duplicate events and malformed
protocol inputs. The small deterministic examples verify integration and do not
claim a measured performance advantage for NDU.

The executable also has a bounded Rust protocol test suite in `src/protocol_tests.rs`.
They call the original recursion and candidate evaluator through the typed
request parser, including later refusal cost, hard/resource/risk rejection,
abstention, unresolved frontiers and exact request/snapshot identity. Run them
using the repository runner:

```sh
just test --manifest-path "$PWD/tools/hia-ndu-bridge/Cargo.toml" \
  -p hepta-hia-ndu-bridge --profile default --release --locked
```

The dedicated `.github/workflows/hia-ndu-bridge.yml` job preserves the original
20-minute job budget and all ten protocol tests. It verifies the actual Cargo
native feature closure, embeds source and compiler identity, runs those tests,
builds the executable and sends a real stdin request. It retains the original
cold preparation and native artifact custody, test logs and source/binary/response
evidence. This
scoped job supplements the existing repository CI; it does not replace the
blocking workspace, Bazel, platform or dependency gates, nor treat their failures
as successful bridge qualification.
