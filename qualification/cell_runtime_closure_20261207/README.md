# Native runtime cell learning closure: controlled local evidence

This directory records an executed, bounded functional experiment. It is not a claim of independent population improvement, seven semantic cell backends, production deployment, or recursive self-improvement.

## Exact source and command

The baseline is `d15fcc8df8e74ce363ef34378a3eef0b84d0b3c5`. The isolated desktop build used its exact `codex-rs` tree: 10,415 Git blobs and file modes were checked against the baseline tree. Its source-manifest SHA256 is `01b0b6c722122d18ead3529c888d6bcdbe3e00801493bc8e2bb0735e54341941`. Required root scripts, `justfile`, and `docs/modules/MODULES.json` were fetched from the same commit and checked separately. The isolated directory's local Git snapshot is not represented as the upstream commit.

`source.patch` contains the exact source delta exercised by the retained run, before subsequent mechanical module splitting, formatting, or lint fixes. SHA256: `145941a0f3d6e9cfa9dcbdf4cd01bb94eb53f10287aefedfa8ddf2816ac1cf78`.

```sh
HEPTA_CELL_LEARNING_KEEP_ARTIFACTS=1 just test -p codex-hepta-agentd --lib \
  -E 'test(cell_learning_observation)' --success-output immediate
```

HeptaRuntime job `1a2506aa69c-e37d-17ea0`, nextest run `fc4067fe-c9c9-41da-b6e7-52a2a186233d`: one test passed in 12.881 seconds; 285 library tests were filtered out. This result is the focused integration test, not the full crate gate.

The later full crate gate exercised the mechanical cold-scoring module split with source patch SHA256 `af50e5e738aa6f6cc51e6008011ac3ef7224044e16ca06bd9b74a5d78bbab65f`: 365 of 368 tests passed, with six configured skips. Three existing native driver tests failed because the new isolated directory lacked the required `codex` executable. After building the real `codex-cli` binary from the same source, all three passed without source or test changes. Thus 368 distinct tests passed across the full run and its targeted dependency retry; this was not one uninterrupted green full run. Exact jobs, commands, counts, and timing are in `crate-gate.json`.

## What was actually executed

1. Real signed AuthBus ingress created two canonical task identities. Training versus retention was fixed before the observations.
2. A local deterministic teacher executed the existing calibrated decision program. Its finite qualification probe was separate and frozen. Distinct local Generator, Evaluator, and Observer role components held newly generated private keys, with actual enrollment and signatures verified by the existing product policy host. Their acknowledgements were durably captured; no handcrafted policy receipt supplied labels.
3. The original captured requests and authenticated policy acknowledgements supplied 14-dimensional meta-policy features and one-hot action-imitation targets. The strict source owner stored the complete source association in CurrentCut Memory. Actual grants, preview, ModelUpdate lease, original witnessed training journal, and the existing numerical ridge learner produced a changed candidate.
4. The test closed and reopened the original Memory and journal, recovered the original fit acknowledgement, and did not refit. A separate third task measured finite candidate calibration and an out-of-range probe.
5. An actual local publisher and separately keyed selector published and selected exact candidate bytes. A separate host activation lease admitted numerical use. The Artifact owner was closed and reopened; its original publication request and acknowledgement were recovered. The loaded model produced complete immutable policy pins for a new product policy host.
6. A new fourth task was created after fit and adoption. Parent and candidate numerical forwards used the same original input: the parent selected `action.wait`, while the candidate selected `action.read`. The activated candidate generated actual utility scores. Normal three-role signatures, policy preparation, and durable policy commit followed. The final ledger was closed and reopened with its original acknowledgement, yielding exactly one matching record.
7. The activation lease was revoked. A later use of the already loaded model failed before the numerical admission callback. The original Memory result and postchecks were retained.

The test calls real AuthBus ingress and the canonical intuition product host, with the observation producer connected to `start_canonical_intelligence` in the library. It does not execute a fully configured restarted Agentd binary across every canonical owner stage and AppServer task. New production installations must compose the explicit cold policy host and invocation provider with their actual owners.

## Numerical change and actual cost

| Measurement | Observed value |
|---|---:|
| Training / retention examples | 1 / 1 |
| Parent Q24 action logits | `[4194304, 12582912]` |
| Candidate Q24 action logits | `[16882744, -105528]` |
| Dataset preprocessing | 8.847 ms |
| Training boundary | 1.889 s |
| Cold preparation, calibration, publication, selection and load | 3.978 s |
| Parent numerical execution | 0.301 ms |
| Candidate numerical execution | 0.227 ms |
| Activated numerical execution | 0.473 ms |
| Full activated use, including owner guards and I/O | 1.223 s |
| New policy commit | 0.200 s |
| Recorded pipeline, excluding initial source teacher tasks | 11.429 s |

Each numerical execution reports one encoder-owner attempt and one head attempt. Numerical-only time must not be presented as full task cost. This single run is a provenance check and not a performance estimate or statistical benefit measurement.

Parent artifact SHA256: `90691a540692b674616ce226664ce9f2fabf21e0649e2fa82c0b9fd13e063094`.

Candidate artifact SHA256: `e83efbf931f2c1f5de7ed4e92c42348e710e6dc2bb0033209cb77d8862b567d3`.

## Retained original state

`actual-state.tar.gz` contains 78 regular files from the original AuthBus, source input/teacher, Memory, lease, training, publication, selection, activation, and final policy owners. `files.json` records each path, byte count, and SHA256. The archive is 221,033 bytes with SHA256 `a3dd5b5d4576f207808db1b32327921f807929228c8cff010f19e4c2e4718312`. After transfer, all 78 entries and the full archive hash were independently recomputed locally. The archive contains no exported signing private keys. `actual-closure-report.json` retains the numerical change, actual authenticated receipt, revocation result, and explicit scope limitations.

The local authority roles establish enforced functional role separation, not independent organizations or an independent population evaluator. The 14 input dimensions encode two candidates' legality, veto, confidence, OOD and utility, plus three risk indicators and minimum confidence. They are not raw semantic embeddings. Integration of complete actual model features, separately observed software outcomes, and their source-bound operations is a subsequent stage.
