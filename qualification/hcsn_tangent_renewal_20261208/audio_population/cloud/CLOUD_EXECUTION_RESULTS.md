# Frozen real-audio experiment: completed Colab execution

All three prescribed seeds, **271 → 577 → 911**, completed on the same official HeptaRuntime-managed Colab CPU runtime. Each scientific job dispatched exactly once, returned exit code 0, and had a stopped cloud process group in its terminal provider receipt. All three result archives were retrieved and independently checked against the provider's full SHA-256; all **35 inventory members per archive** were also checked locally. The runtime was retained for separately authorized work.

This records execution and evidence custody. The independent scientific recount and accuracy interpretation are maintained with the audio experiment results. Completion of these small jobs does not establish large-model quality, training-time superiority, or a replacement for BP.

## Frozen identity and order

The experiment and execution helpers were published before dispatch at commit `c952a8f8ffd5209977e9d4e1f6b56a1fa2ef9782`. The unchanged 617,491-byte input bundle has SHA-256 `4919cf9a4cd96fc36b5726a93cc9355bfeef7466e91a47a66d24991120bc2b60`; its scientific source manifest is `9af5544749cb224be3a00fda3bc91aae9d519eed1b4d294e7cbd7df3e1dc6953`. Each wrapper verified the same 20 source roles and the four calibration/development input identities. The bundle contains no test split.

Four official transfer jobs delivered 180,000, 180,000, 180,000, and 77,491 bytes to the fixed content-addressed input location. Each transfer returned a verified receipt and performed no fitting. The three independently wrapped scientific jobs then ran in the prescribed order. Their provider start/finish timestamps establish that scientific execution did not overlap. Each result was handed to the independent reviewer as soon as it was retrieved; earlier quality results did not determine whether later seeds ran.

The [machine-readable execution projection](CLOUD_EXECUTION_RESULTS.json) records every source, chunk, and result identity needed for this summary. It is an explicit whitelist projection of retained private operating receipts; it is not represented as the byte-identical original provider response. Account, host, kernel, session, and provisioning identities are intentionally absent from the public projection.

## Actual execution costs

Each arm had the preregistered **30 process-CPU-second admission ceiling**. Fast baselines had no update-count cap. All last admitted updates remained within the ceiling; no completed over-budget trial occurred in these runs. The unused budget is retained in the JSON rather than reported as time actually spent.

| Seed | Population updates / actual fit CPU s | Leaky updates / actual fit CPU s | LIF updates / actual fit CPU s | Transformer updates / actual fit CPU s |
|---|---:|---:|---:|---:|
| 271 | 32 / 28.524377 | 28,656 / 29.998146 | 2,486 / 29.988188 | 18,485 / 29.996801 |
| 577 | 32 / 28.621503 | 27,690 / 29.997851 | 2,568 / 29.977760 | 19,061 / 29.996686 |
| 911 | 32 / 28.688790 | 28,577 / 29.997734 | 2,551 / 29.985977 | 18,322 / 29.997588 |

The population arm used 304 parameters; leaky and LIF used 314 each; the Transformer used 274. Parameter counts are close, while state size, numerical work, and reverse-tape memory are different. The update counts expose those implementation costs; they are not substitutes for held-out quality comparisons.

| Seed | Inner full-main CPU s | Inner full-main wall s | Child CPU including interpreter startup s | Provider execution wall s |
|---|---:|---:|---:|---:|
| 271 | 152.238115 | 153.391666 | 152.348405 | 153.687556 |
| 577 | 154.541288 | 155.652305 | 154.646281 | 155.958086 |
| 911 | 152.805837 | 153.909077 | 152.930666 | 154.246840 |
| Total | **459.585240** | **462.953048** | **459.925352** | **463.892482** |

The 12 fits consumed **355.771402 process CPU seconds** in total. Full-main time additionally includes input verification/decoding, model preparation, initial numerical gates, checkpoints and seals, final scoring, final mesh checks, and result writing. Its precise original scope is retained per seed. Child CPU includes interpreter startup for the sole child launched by each wrapper. Provider wall time covers the wrapper through artifact packaging. Provisioning, submission/queueing, the four input transfers, result retrieval, and independent recount are outside those scientific fit costs and must not be silently counted as training or silently ignored in an end-to-end operational claim.

All three initial/final prescribed numerical gates completed, including the population final mesh gate. A mesh pass means the declared continuous-error tolerances passed on that fixed diagnostic panel; it does not imply uniform continuum accuracy or identical class argmax on every coarse/fine case. Detailed diagnostic discrepancies remain in the scientific results and independent recount. LIF uses the declared surrogate gradient, whose scope remains distinct from a finite-difference derivative of its hard-spike objective.

## Preserved operational failures and recovery

Seed 911's first outer submission call returned `DISPATCH_LEDGER_INVALID` with exit code 2. Read-only source inspection located this rejection in the dispatcher's ledger-routing plan, before it executed the original account launcher. The original scientific key was then inspected through the official CLI: `absence_verified=true`, `found=false`, and `ledger_present=true`. A separate query-only SQLite inspection returned valid required tables, `quick_check=ok`, zero invalid identity rows, and zero rows for that same key.

After this evidence, the exact same scientific key, frozen source, artifact name, runtime, and 600-second cap were submitted again. A new outer durable-call identifier recorded that recovery operation; it did not create a different scientific identity. The scientific record then dispatched once and succeeded. No ledger, release policy, account identity, runtime identity, or experiment source was modified. The initial unified error does **not** prove database corruption; the specific transient read/validation cause remains undetermined.

The last local retrieval of seed 911 encountered `Errno 28` after a verified 524,288-byte prefix. The original remote artifact remained available. Once local space was available, retrieval resumed at that precise offset for the remaining 17,169 bytes; the complete archive then matched the original full SHA-256 and every inventory hash. This was a result-transfer interruption, with no scientific rerun. Transient read-only control/SSH errors were reconciled by rereading their original durable operations; they did not trigger replacement jobs. Original rejected operations and diagnostics remain in the retained private operating ledger.

## Result archive identities

| Seed | Original archive bytes | Original archive SHA-256 |
|---|---:|---|
| 271 | 541,844 | `741fc7321916ab819a1aabef011687d70f1aff46b0eed2b4349aee05e1613ebb` |
| 577 | 541,605 | `4ca0c63c8d0e43d977e501b9170f9ee22f0d27b4f10b5c2a8683e94c0c329b2a` |
| 911 | 541,457 | `cfe963a9b4696484dd36ba5cbe80ee655bafaa973dcf3d21e26086a8fe62ae6e` |

These are original archive identities, not hashes of later public projections. The public repository stores appropriately sized scientific files and explicitly identified projections rather than committing the oversized mother/result archives. No fourth seed, replacement candidate, local fallback fit, or additional scientific dispatch belongs to this frozen execution.
