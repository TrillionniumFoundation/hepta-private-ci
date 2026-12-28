# CJ05 Sparse split owner: V3 qualification and final source

## Outcome and fixed baseline

The V3 candidate passed 13 targeted tests and the full 386-test Neuron suite.
The two test invocations independently completed 2,062 byte-prefix/witness recovery cases each.
Each observed migration frame was 1,030 bytes. These are Rust recovery cases, not HIA calls.
The new CJ05 tests invoked no HIA dynamic library.

Published parent: 79744739890e7f8c48455d95602b6e18e09a2fe1
Published tree: ebd80d1ddd2f0b4f5bc0548101ce7910c81252bf
Tested V3 manifest: 85366449ccc375b2cea5193cfd8f2090f1181200fa2fbf246abcf68329deed8e
Final source identity manifest: 52e7a214c3be0796658abf1251349aec1ea5410bdaa1fe709ac63ddb32470975
Final delivery manifest: cd9316be0b43048c38bd14d7aff4ebb2872fd4f4ea749f1e496afe7ad412a519

The final deliverable has 19 source paths: 9 existing parent files and 10 new files.
All 11 protected inputs, including Cargo.lock and MODULE.bazel.lock, remain byte-identical.
The only temporary Nextest change was a 380-byte task-owned watchdog stanza for the
prefix test. Its original bytes were restored before scoped fix; it is not in the
candidate source deliverable.

## Actual sequence

| Stage | Durable job | Actual outcome |
| --- | --- | --- |
| V2 first targeted attempt | 1a2a40699c7-d253-14b4d | Compile exit 101; 0 tests, 0 prefix cases |
| V3 isolated checkout | 1a2a40e0d04-d253-14c1a | Exit 0; exact parent and source guards |
| V3 tool observation | 1a2a41093a6-d253-14c4e | Exit 0; extra override keys [] |
| V3 targeted | 1a2a4111124-d253-14c58 | 13/13 passed; 373 excluded by filter; 24.607 s including compilation |
| V3 full Neuron | 1a2a4124cc1-d253-14c73 | 386/386 passed; 0 skipped; 11.892 s |
| V3 scoped fix | 1a2a4139670-d253-14c84 | Exit 0; 12.587 s; no source changes |
| V3 fmt and diff check | 1a2a41551c2-d253-14c95 | Both exit 0; 15 files formatted |
| Existing final-source packaging | 1a2a41b0d59-d253-14d11 | Exit 0; artifact-only work |

The tool observation selected Rust/Cargo 1.96.0, Nextest 0.9.154 and Just 1.58.0.
Their actual executable hashes are retained in TOOL_ENVIRONMENT_OBSERVATION_V1.json.
One Cargo build job and one test thread were used; every test command had retries=0.
No tests or numerical/native experiments ran after scoped fix began.

The V2 compile had two primary E0659 classes: ambiguous assert_eq in the boundary
and recovery child modules, and ambiguous step in the parent tests module.
V3 adds exactly three explicit imports, preserving all production source,
assertions, fixtures, the 13-test roster, prefix protocol and budget.
The original stderr (123,465 bytes; SHA256
e7bf068a72155b9434dea46a270fd93f4a3e1558dbb416ebc34de91db59b7656)
and all V2 artifacts remain under retained-v2; no failed record is relabeled PASS.
Earlier source-preparation dependency failure and hydration receipts are also retained.

The source pack's first transport request returned an internal RPC error. The
same artifact-only idempotency key was reconciled; the runtime returned one newly
registered packaging job. This did not rerun Rust tests. A read-only job-inventory
wait was stopped locally; no remote process was killed.

## Functionality actually exercised

- A real CellOwnerJournalV1 takes a committed width-10 Sparse parent through one
  quiescent CJ05 install, retires that parent and seeds two width-5 children.
  Both children then perform their own ordinary prepare/infer/decide/commit first
  steps; their current exports and complete historical scan survive cold reopen.
  Inference in these tests is the explicitly literal Control port fixture.
- All five state vectors and complete seed context are checked against literal
  expected values. Complete context includes body and projection count, even
  though the older numeric checkpoint digest did not bind those two fields.
- Dormant and retired partitions reject ordinary dispatch, snapshots, borrowed
  current_parts and old same-key decision replay before accepting old receipts.
  Historical split lookup remains a historical read; it is not current child
  execution authority.
- Admission refuses parent pending/unknown work. Cold reopen preserves that
  original pending operation; the test reads the original result before splitting.
  Other partitions' pending reservations survive install, recovery and history.
- Full prepared material, parent receipt and checkpoint, original global anchor
  and independent witness are checked. Stale global head, changed witness,
  substituted receipt/context, invalid mapping, crossing inhibitory edges,
  invalid child parameters, calibration and generation/epoch overflow are refused.
- Lost witness acknowledgement leaves CommitUncertain until original recovery.
  Every cut of the actual 1,030-byte install frame is checked under both retained
  old and acknowledged witnesses, including cut zero and complete frame.

For each prefix-test invocation, 2 * (1,030 + 1) = 2,062 cases completed.
The test loop has the frozen 600-second cooperative bound, checked before each
new case and at completion. A blocking filesystem operation must still return.
The loop itself performs zero Control execute/readback calls; its setup has one
literal Control execute. Targeted and full-suite runs are separate invocations.

## Final static review

I read all 87,087 bytes of FINAL_VS_TESTED.diff. Scoped fix changed no candidate
source. The final changes are rustfmt line wrapping, trailing punctuation, split
imports and module/import ordering. The parent retirement gate, dormant lookup
gate, complete-material equality, witness checks, reservation accounting and
history query placement are unchanged. Test assertions, inputs, prefix bounds,
and failure semantics are unchanged.

Independent final static review is retained separately when available.
Formatting is not followed by a fresh test claim; final source binds to the
pre-format test results through this explicit reviewed delta.

## Scope and remaining work

This is a fixed two-child, Sparse-only owner lifecycle slice. It does not install
the destructive transition in Agentd orchestration, perform independent selection,
grant Final-use or supervisor authority, authorize a CNS route, or cut over routing.
Seeds are not decisions or adoption results. The tests do not qualify a production
model/scorer, HIA execution or arbitrary topology growth.

The existing composite implementation and its protected inputs are retained.
CJ04 remains CJ04; its mixed Sparse/MEM interface is not silently widened to CJ05.
The R1 parameter-reader candidate remains separately frozen and unexecuted pending
composition with the actual published CJ05 parent.
