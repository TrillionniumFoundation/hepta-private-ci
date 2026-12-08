# Reset proof, native parameter artifact, and exact restoration

This qualification joins the already built Rust Runtime artifact owner and
the independently qualified Rust Reset scalar checker through a bounded
Agent orchestrator. It uses a newly created, private analytic fixture and
an isolated stdio MCP process. It does not modify an existing service, a
model incumbent, deployment policy, or production parameters.

## Actual result

ROG Linux durable job `1a2405a67e4-e37d-8add` completed on December 4, 2026
with exit zero, complete durable output, and terminal publication confirmed.
The bridge took `0.9027736850548536` seconds, or `0.9652472739689983` seconds
including the enclosing Python subprocess. All three scenarios passed:

| Scenario | Native artifact and independent verdict | Restoration |
| --- | --- | --- |
| Correct certificate and parameter | Patched F32 word `0000003f` to `3767bd3f`; read back the complete published safetensors file; Rust checker verified the original exact global-gap certificate | Original 76 bytes and SHA256 recovered |
| Forged zero global gap | Published the same candidate, changed the claimed gap to zero, rebound the certificate checksum, and received `global gap upper differs from independent exact arithmetic` | Original 76 bytes and SHA256 recovered |
| Wrong actual parameter word | Published F32 word `00004040` while supplying the original certificate; the checker received the bytes actually read from the artifact and rejected `certificate parameter differs from supplied four bytes` | Original 76 bytes and SHA256 recovered |

The stdio process performed actual `initialize`, initialization notification,
`tools/list`, three `weight_artifact_patch` calls and three
`weight_artifact_restore` calls: eight request/response RPCs plus the
notification. The tool registry contained 113 entries. The second identical
candidate and restore were reused by the immutable artifact owner; that
idempotency is recorded rather than counted as a new physical edit.

The baseline and each restoration have whole-file SHA256
`19f70a6ed8602783aa620b32aa52a8b284e39cb6580d35c455869c0d9afaa74b`.
The correct candidate has whole-file SHA256
`d33ce186aef4c12147012b2c8db433b0ee178f0e434610fa571e86993b89dd95`.
The four-byte value is `12412727/8388608`, as independently established by
the checker. The owner reports three changed bytes within that four-byte
word, because one byte is unchanged; this is not a four-byte-difference claim.

## Bound implementation and evidence

| Component | Identity |
| --- | --- |
| Existing Runtime source commit | `f8fef63c51564386f16c7b07d9b0eda1829a8b04` |
| Existing full Runtime binary | SHA256 `a734f9a81bb2a3a3639f4a18b559c5231e0680423bd91dc06f72863abe8eaca8` |
| Independent Reset checker v2 binary | SHA256 `3cfd6206506252d513530f6bd6c3822b121606212682bf63379bba08687887f6` |
| Named checker implementation identity | `d6f25b3298f3871aaaa3bd2d83148d06e8a685a11f2e2ba574fda95fa9a52589` |
| Original scalar certificate | SHA256 `c1ceb52331b086d438691ebc7c02c70070424908a29819ae9b0fa5466c2b4a55` |
| Bridge result | SHA256 `49e42a04024366181c37cc7bb7fdc9f289a8a013deec09bad77421b9792f184c` |
| Actual MCP request/response transcript | SHA256 `225ba1318a077bc66fed784bbf40c125fffac08f3f96ab3ae5792f86fae5a7e3` |

`evidence/RESULT.json` includes the full native patch and restore receipts,
the exact checker preflight output, each negative verdict, actual word bytes,
source identities, resource-isolated policy and unchanged-input assertions.
`rpc-transcript.json` retains every actual RPC and response digest.
`EXECUTION_REQUEST.json` preserves the exact durable job request, including
one CPU, 1 GiB memory, low priority and a 120-second outer timeout.
`evidence/EXECUTION.json`, `JOB_TERMINAL.json` and `READBACK.json` retain the
observed execution, completion and remote file identities. All downloaded
evidence bytes and both orchestrator source files were checked against them.

The bridge's initial archive upload encountered an SSH connection closure.
A read-only follow-up confirmed the destination did not exist; the same
create-only upload was then completed. No bridge execution was retried.

## Scope and remaining integration boundary

The existing owner publishes immutable artifacts and immutable restoration
artifacts. It never replaces the source checkpoint or switches an incumbent
pointer. The Agent's verification exit path calls restoration even for the
qualified positive case, to leave no adopted candidate after qualification.
This establishes actual proof-to-parameter-byte binding and orchestrated
recovery for this declared scalar fixture.

The Reset checker is not registered as a native Runtime guard. These two
native components are joined by `native_bridge.py`, not by a newly qualified
single owner transaction. Whole-bridge process-crash recovery and atomic
certificate-gated incumbent adoption remain outside this qualification.
The policy disables all declared remote-host effects, has no weight-worker
profile, and permits only its newly created local fixture root.

The mathematical guarantee remains the fixed unitless Reset law and compact
scalar domain qualified by the separate checker. This run does not qualify
a numerical stochastic kernel, real market rewards or fees, arbitrary
neural weights, a learned state representation, or improved trading returns.
It performs no training or model forward pass. All output authority and
production-admission fields remain false.
