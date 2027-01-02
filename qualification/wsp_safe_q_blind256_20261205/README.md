# Q79 direct editing versus fixed-budget gradients: one frozen 256-world blind batch

This experiment tests whether a real 79-word direct edit that passed every TRAIN64 linear-value state also generalizes to new public schedules. **It does not establish generalization or superiority to gradient training.** All three fixed candidates fail all-state retention on both new domains. Q79 has the largest finite IID mean, but a negative OOD mean; both gradient candidates have small positive finite OOD means. Every predeclared simultaneous population interval contains zero.

The original checkpoint, candidate words, fixed environment law, sampler, exclusions, resource caps and ten-contrast analysis were sealed before reading entropy. The batch contains 128 IID and 128 OOD schedules, sampled once without replacement. There was no new fit, candidate selection, redraw, optional sample extension or post-result change of statistical method.

## Observed results

Means below are exact-rational interval calculations, displayed rounded to nine decimals. A positive finite batch mean is not a population or market-performance certificate.

| Domain | Candidate vs original | Mean gain | Strictly negative states | Unresolved states | Positive / negative / exact-zero / unresolved roots |
|---|---|---:|---:|---:|---|
| IID | Q79 direct LP edit | +0.007876007 | 456 | 84 | 33 / 8 / 86 / 1 |
| IID | FISTA, 50,000 steps | +0.004707026 | 456 | 84 | 28 / 7 / 91 / 2 |
| IID | Adam, 50,000 steps | +0.004360857 | 547 | 97 | 25 / 14 / 86 / 3 |
| OOD | Q79 direct LP edit | −0.006006597 | 507 | 40 | 14 / 12 / 102 / 0 |
| OOD | FISTA, 50,000 steps | +0.001301833 | 526 | 18 | 14 / 10 / 104 / 0 |
| OOD | Adam, 50,000 steps | +0.001922274 | 1,023 | 26 | 21 / 12 / 95 / 0 |

The graph has 57,375 IID and 60,281 OOD states per candidate. Direct Q79 minus FISTA is +0.003168981 on IID and −0.007308429 on OOD. Direct Q79 minus Adam is +0.003515150 on IID and −0.007928870 on OOD. These comparisons use all 128 roots in each domain, including unchanged, negative and unresolved roots.

The predeclared distribution-free family consists of three candidate-versus-original contrasts and two direct-versus-gradient contrasts in each domain: ten simultaneous intervals at familywise 95%. The fixed return bounds and conservative rational logarithm/square-root bounds yield half-widths 0.800983146288 for IID and 0.980102083818 for OOD. For Q79 versus original, the intervals are approximately [−0.793107140, +0.808859153] and [−0.986108680, +0.974095487]. These wide intervals do not certify positive population gain, negative population gain, equivalence or a population ranking. No narrower bootstrap interval was substituted after observing the result.

## What was fixed

The original model is `608e4f54…dcb937`, and the independently fixed environment reference is `776d8403…dcb6b7`. Encoder, Belief, physical tables and environment law remain unchanged for all three candidates. Only the same 147 Continuation Q coordinates are permitted to change. Q79 actually changes 79 words; each gradient candidate changes 147. Full original and environment JSON bytes plus exact word patches are included.

The TRAIN64 derivation, all-state proof, gradient training and head ablations are recorded separately in [PR 8030](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8030), head `d9c1d7feb97d8581323cbbcf5bfaf8a9f3a606b9`. The LP minimizes edit L1 subject to hard safe-action inequalities and one fixed improvement target. FISTA and Adam optimize squared positive violations for a fixed 50,000 final steps; they do not read the LP solution. They therefore share constraints and parameter/information budgets, but do **not** solve identical optimization objectives. The training comparison was designed after the Q79 TRAIN result was known; this new schedule draw is the blind part.

Candidate SHA256 identities are:

| Candidate | SHA256 |
|---|---|
| Q79 | `325a1392ac45edc45319a6640c38d3257ecba695388550850fb529d6a618d747` |
| FISTA | `17a5fe8a20528fba46e78f31445f1749ca3f7813ff37c0a4a18e42172d00a3e6` |
| Adam | `78545063eb4f6da86d336ac6ece3d7b9a9b0c6ec417f4679ef0cd98dcb47f53a` |

The IID support has 36,691,771,392 schedules and OOD has 417,942,208,512 under the original marginal menus. The fixed history exclusion contains 17,140 distinct schedule hashes, including the previously exposed 64-world batch. A lost older set of 512 schedules cannot be explicitly excluded. Under the stated fixed-history assumptions, its conditional collision union bound is at most 1.942929757913e−6; this is not a claim that all historical exposure has been eliminated.

Exactly 256 entropy words were requested, each 32 bytes. The full entropy log, modulo-tail rule, mixed-radix ranks, public JSON, known exclusions and draw-to-evaluation binding are archived. No entropy word was rejected in this actual draw. Randomness is recorded and fsynced before its acceptance decision. The experiment does not authenticate the external OS entropy source beyond this execution record.

## Execution and independent checks

The frozen batch made 128 feature-reader requests and 384 candidate-reader requests, each serving two worlds: 512 actual binary invocations. It completed in 114.107646432 seconds, with 64.108211270 seconds of parent CPU and 31.690155000 seconds of child CPU. Peak parent RSS was 96,704 KiB. These are request/CPU measurements, not claims of an equivalent number of neural-network forward passes or GPU speedups.

The real Rust reader outputs were checked against the qualified independent Fraction graph implementation during execution. The runner recorded 6,506,668 graph checks and separately checked every legal selected action, binary64 Q dot-product order, protected head, reference endpoint, complete state graph, fees and branch law. All pinned inputs, both executables, source manifests, draw result, entropy and schedules were rechecked at completion.

The separate `verify_compact.py` imports none of the runner, sampler, DP or statistical implementations. It reconstructs mixed-radix ranks from public menu choices, verifies entropy/rank/ID/exclusion consistency, checks all 512 call receipts against retained-file hashes and recomputes exact means, root classifications, all-state counts and the simultaneous Hoeffding intervals. It passed 19,629 checks with zero entropy, optimizer or model calls. This compact audit does not independently replay all raw state graphs a second time; the full graph audit is the one recorded by the original execution.

| Phase | Durable execution ID | Outcome |
|---|---|---|
| V2 prepare | `1a243cac6ab-e37d-c9c1` | Success; no entropy/model calls |
| Single draw | `1a243cbb922-e37d-c9db` | Success; 256 worlds, no model calls |
| Fixed native evaluation | `1a243cfd34e-e37d-ca35` | Success; all 512 planned requests completed |
| Compact archive | `1a243d9ec3c-e37d-cb11` | Success; zero model calls |

The native result is 4,226,103 bytes, SHA256 `c7a6685248c32abe99e8579b615b6891683de415903186170e8ce9c8d5069a8b`. The plan SHA256 is `abf503afac9b0ee4e4c6f156aea1c0828dddd2118036f35a7fb5136f610b69fe`; the draw result SHA256 is `867489f6335645f9791dfb179f5368c620db13ce2e07ddef7a1e40178c6eb49d`.

## Evidence and replay

`semantic_records/` stores the complete contents of the original 23 compact-evidence files: full native aggregate/per-world results, exact sealed sources, plan, draw, input menus/history and the 2,582-file remote manifest. Hash histories use 16 hexadecimal-prefix buckets; per-world records preserve the original domain and ordinal order in 16-world groups, alongside all 512 complete call receipts. `reconstruct_evidence.py` checks every record and reconstructs all 23 original file bytes, including the exact pre-draw plan and native result SHA256 identities. The full remote retained footprint was 411,984,347 bytes; raw request/response archives remain at the recorded ROG scope and are represented by exact compressed/raw hashes here.

To inspect locally without running any model:

```bash
python materialize.py /tmp/q79-blind256-evidence
python verify_compact.py /tmp/q79-blind256-evidence/evidence
```

The first command requires a new output directory, checks every semantic-record hash and all 23 reconstructed original file hashes, and reconstructs all three complete candidate JSON files byte-for-byte from their exact patches. It does not alter its inputs. The second audits the frozen draw and reported statistics. The sealed runner uses the exact remote source/input/executable paths in the plan; recreating native evaluation elsewhere requires qualifying those same source identities and binding new paths explicitly. Simply changing the reader admission contract is not a reproduction.

V1 preparation preceded peer review and performed no entropy or model calls. Review increased the per-request reserve from 32 to 64 MiB and added explicit end-of-run draw/entropy rechecks before the V2 draw. Both versions and receipts are retained. A version-pinned download read returned `INVALID_ARGUMENT`; the same file version was read again successfully. This was a read-only transport retry, with no new draw, fit or scientific evaluation.

## Interpretation

The direct compiler establishes a useful TRAIN64 result under a finite fixed law, but its safe-action inequalities do not automatically constrain unseen schedules. The current blind result demonstrates that boundary concretely. The NDU counterexample in the separate qualification also shows that linear-value safety does not imply safety after accumulating and clipping costs.

No model in this batch has a production, market-profit, authenticated external-law or NDU generalization certificate. The joint linear/NDU successor is being constructed from the original TRAIN64 closure; it is deliberately isolated from this batch's quality results. No live HeptaTrader checkpoint, trading service, broker state or adoption decision is changed by this evidence PR.

## Publication validation and retained failures

The first publication at `8a4aac248bd492da1275683da859c013015fc8b5` retained a 1,834,342-byte ZIP. The actual repository blob-size job rejected it under the unchanged 512,000-byte limit. This successor replaces that ZIP with complete semantic records and a byte-exact reconstruction step; it changes no scientific input, draw, result, parameter, statistic, acceptance condition, CI configuration or allowlist. The original archive identity and failure remain in `PACKAGING_HISTORY.json` and the earlier commit. All 23 original files and all three candidate JSON files were reconstructed and verified again; the independent 19,629-check audit was rerun with zero model, optimizer or entropy calls.

The first head also has nine separately observed SDK/Bazel failures: their retained logs show remote execution failed while pulling fixed OCI images from Docker Hub with HTTP 401, before those build/test commands could complete. This is a concrete infrastructure failure, not a green validation result. No credential or runner setting was changed. Other jobs, including spelling and native platform conformance jobs, passed at that head; the publication successor must still be assessed from its own CI results.
