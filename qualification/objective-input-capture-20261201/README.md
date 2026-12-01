# Authenticated ObjectiveStart capture: actual execution evidence

This archive retains the unsuccessful attempts and the successful original-workspace gate for PR #7731. It qualifies a bounded optional capture of actual owner-compiled ObjectiveStart input. It does not qualify a semantic encoder, complete Agent trace, model training, adoption, FinalUse or Chain rewards.

## Exact source and outcome

| Item | Identity |
| --- | --- |
| Independent base | b738c187016371a60165fdf82ca2a57112f5082a |
| Actually tested semantic source | 2abcebe4373a025b8f4c8d4cfd41fe4ad5ef9594 |
| Actual operator host job | 1a22f164379-4d5a-26c |
| Final formatter source | 703aadae56c51c943e6f411b27d7c04cb217ea7b |
| Final tree | 871f3d389ec97494999263bdfb6cfdb87c80331f |
| Selected test methods | 2 passed / 2 selected; 219 unrelated lib methods filtered |
| Test execution | 3.778 seconds |
| Build plus test | 48.4302993840538 seconds |
| Scoped fix | 395.9725301009603 seconds |
| Whole gate | 445.55580347194336 seconds |

The operator job ran on the original workspace using Rust 1.96.0 and the original lockfile. Repository scripts and compile-time docs were materialized after the retained setup failures. No dependency stub, relaxed parser, raised recursion limit or altered timeout was used.

```text
just test --locked -p codex-hepta-agentd --lib -E "test(objective_input_capture)" --retries 0
just fix -p codex-hepta-agentd --locked
just fmt --base b738c187016371a60165fdf82ca2a57112f5082a
git diff --check
```

All commands exited 0. The final eight owned files were retrieved from the real FORMAT_SOURCE directory and published verbatim. The fixer changed only the unrelated preexisting cell_split_owner_tests.rs and cognitive_context.rs files; those two changes were excluded. There was no test execution after formatting. The result applies to the tested semantic source and its documented formatting delta, not to an unexecuted later integration tree.

Successful test log: 56997 bytes, SHA256 **21c5669af1a456c956beadcfb589210164890ef7aec815ee103b1db08f3f037a**.

## What the two methods exercised

The tests use the existing real SQLite/fleet/signing fixture, an actual owner-only Unix control socket, AgentdClient, AuthBus verification and durable RunStart publication. The existing development dispatch profile isolates the capture boundary without replacing verification.

They check compiled objective input, exact signed durable replay, modified unsigned body, request generation mismatch, revoked issuer trust, wrong configured observer Agent and spawn generation, capacity saturation, byte saturation, drain plus retry, actual main-run status and DENY_ALL.

The gate found a real generation mismatch: the process spawn generation is 1 while the Running Fleet lifecycle generation is 2. The observer retains the former for owner identity and validates the journal snapshot against the actual submit call's latter value. The test explicitly checks both.

Optional capture capacity refusal is observable through a typed disposition and bounded saturating counter. It leaves an ordinary compiled run running. Inconsistent identity, record digest, publication or changed replay still fails.

## Retained failure sequence

| Directory / archive | Source / result |
| --- | --- |
| GITHUB_INITIAL_FAILURE.zip | bb13bfd78f0da39506ea5ba9862e29d1e3022154; real Actions run 46543727704 / job 142288820437; macro recursion-limit compilation failure, 0 tests |
| evidence | 6e55d53f5b231c2a3d73ba0905c735c25fd8a1f5; original scripts absent in initial sparse materialization; 0 tests |
| evidence2 | same 6e55 source; original docs/modules/MODULES.json absent; compile failed, 0 tests |
| evidence3 | f716f44f170ce35325f55fb6c4da0caced9c496a; macro split preserved original limit; actual two methods failed because fixture comparator spellings were le/ge instead of native lte/gte |
| evidence4 | 8927b8b34a01ecd132f83beac5a6eedd0b9999b7; real socket execution exposed spawn/current generation conflation |
| evidence5 | 2abcebe4373a025b8f4c8d4cfd41fe4ad5ef9594; actual 2/2 passed, then fix/fmt/check succeeded |

The original Actions ZIP is the actual downloaded artifact 15439550412: 517132 bytes, SHA256 **225c019d6de62b57c9821e197b4856aa3c36038f038d7978795bf212b09d8aa5**. A separately running older Actions revision cannot qualify the successful operator source.

Each completed evidence directory retains source manifests, full command logs, execution status, patches and copied source. Incomplete attempts remain incomplete; failed attempts are not relabeled as successful.

## Archive integrity

[CAPTURE_EVIDENCE.tar.xz](CAPTURE_EVIDENCE.tar.xz) was produced from the retained files by actual operator job 1a22f2520fc-4d5a-279.

- Bytes: **833472**
- Tar members: **706**
- SHA256: **c54a5c068a391f86eb6d882a25a91aa77f230caff9b7ae25e1e1525183ed3f2b**
- Git blob: **fa70978fae76fb3392218881e312a3f1d8d7b8f8**

The complete archive was retrieved in 19 immutable UTF-8 base64 chunks. GitHub's binary blob SHA matched the locally measured Git blob exactly. The archive includes no build target or replacement dependency workspace.

## Scope still open

The observation authenticates the objective/function bytes in an actually admitted RunStart, not the original external Agent's complete token/tool trajectory or truth of its goals. The cache and original typed observation capability remain process-local. No automatic cross-owner sharing, semantic raw-input encoder, cell-training admission or production adoption is implied.

The subsequent complete-record Memory/Replay bridge is PR #7735, with its own independent actual execution result and evidence. Its selected four-method result includes these two capture methods and must not be added to this count as four additional capture tests.
