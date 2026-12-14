# Seven-cell finite research replication — actual Kaggle CPU result

## Outcome and claim boundary

The frozen public research code completed on a real Kaggle CPU runtime. This replication confirms a bounded training/control implementation and its retained evidence. It does **not** demonstrate superiority over ordinary model selection, a learned seven-cell population, HIA-native training, generic RSI or a positive total hardware/energy return. The source decision remains **HOLD / NoUpdate**, with no production adoption.

This was new-seed replication: every seed in the original finite improvement plan was shifted by +1000 before execution; all other plan settings remained unchanged. It is one predeclared finite run, not a seed search. The original code was not modified to obtain a favorable result.

## Immutable execution and source identities

- Public source commit: `962e8614fc5e94861a31db8925b08f995adb5cf6`, 47 `scripts/hepta_cells/*.py` modules.
- Finite plan SHA-256: `4307887d75f8be97eeae241626f65583d81372c5add84fba45667bc066671a42`.
- Exact numerical wrapper SHA-256: `7bb0344753300ca5eb29f505663bb58a0c96225f3f54d2abfc235f241594f8bb`, 200,843 bytes.
- Kaggle transport wrapper SHA-256: `a6635d201f62517581cf9847db2645066f24222d8854c9eaf05d34eb053c12d2`, 202,894 bytes; only temporary-directory execution and artifact publication were added.
- Request ID: `cell-rsi-audit-new-seeds-20261213-v1`.
- Notebook: `alexqipku/hepta-cell-rsi-audit-new-df1a87597ec8cdb783b3f7f7`; numeric ID **151978331**, immutable recorded version **1**.
- Submitted on 2026-12-13 at 20:56:07 America/New_York (2026-12-14 01:56:07 UTC). Final official observation: **COMPLETE**, identity verified, same version; status observation 2026-12-14 02:07:26 UTC.
- Private CPU script, 900-second maximum. No accelerator was requested. Internet permitted isolated installation of pinned NumPy 2.3.5; no private user data or credential files were uploaded.
- Observed environment: Python 3.13.18, NumPy 2.3.5, x86_64, 4 reported CPUs; BLAS/OMP/MKL/NUMEXPR thread limits all 1.
- Actual inner elapsed time: **116.451886 seconds**; finite improvement study **105.638902 seconds**. These times exclude provider queue/setup and are not a hardware speedup comparison.

## Differentiation reference

Three seeds, two known synthetic task IDs, four numeric features, 24 training rows and 16 evaluation rows per task. The trainable shared-bank and routed-head arms have the same hypotheses, initialization, data exposure and task labels. Their parameters and predictions were exactly equal for every seed; matching this control is useful validation, not evidence that physical splitting improves quality.

| Seed | Frozen final mean MSE | Shared-bank MSE | Routed-head MSE | Fits, trainable arms combined | Optimizer steps |
|---:|---:|---:|---:|---:|---:|
| 1017 | 6.90662320771 | 0.0129100931142 | 0.0129100931142 | 4 | 96 |
| 1029 | 1.29842640021 | 0.00223939179132 | 0.00223939179132 | 4 | 96 |
| 1043 | 1.6324461095 | 0.00227311586546 | 0.00227311586546 | 4 | 96 |

Total: **12 actual gradient-descent fits / 288 optimizer steps**. All source runs report old-task predictions retained and receipt replay without model execution. The study has zero independent real tasks and tests neither learned routing nor negative transfer; total physical compute matching is false. Its result is `REFERENCE_EQUIVALENT`, `scientific_acceptance=HOLD`, `decision=NoUpdate`.

## Finite improvement study

The source executes two finite mutation rounds, independent reexecution of the same candidate set as ordinary model search, separate meta-validation, and then 24 confirmation cases (8 seed groups × 3 input distributions) with four frozen arms: parent, generation 1, generation 2 and ordinary search. The result includes 96 confirmation models. Every confirmation case has exactly zero parent-to-promoted MSE difference and an identical selected model digest. Ordinary search selects the same final program and has the same proposal costs/losses.

| Stage | Program evaluations | Adaptation fit calls | Internal numerical fits | Adaptation dense MAC | Outer evaluation dense MAC |
|---|---:|---:|---:|---:|---:|
| Evolution search | 12 | 192 | 296 | 4,733,040 | 31,166,720 |
| Ordinary search | 12 | 192 | 296 | 4,733,040 | 31,166,720 |
| Evolution validation | 3 | 48 | 78 | 1,337,216 | 7,787,520 |
| Ordinary validation | 3 | 48 | 78 | 1,337,216 | 7,787,520 |
| Confirmation | 4 | 96 | 153 | 2,411,448 | 15,575,040 |

**576 adaptation fit calls** contain **901 internal numerical fits**; these are two different counting levels. Initial systems were physically fitted once for each of 56 distinct cases, adding 112 old-task least-squares solves and 65,010,176 initialization dense MAC shared by the controls. All 96 confirmation models passed actual fresh-process checkpoint reload prediction equality and receipt replay equality. The cold process scope is the experimental Python CellOwner, not a native daemon adoption or foundation-model reload.

The promoted finite program is `shared_rows=16, private_rows=16, development_rows=32, residual_threshold=0.2, private_scale=1.0`. It reduces checking work while selecting the same final models on this frozen synthetic corpus. The fixed mutation/search generator itself was not shown to improve.

| Confirmation seed | Mean B MSE (parent = promoted = ordinary) | Saved MAC: correlated Gaussian | Saved MAC: Student t5 | Saved MAC: Rademacher | Mean saved MAC / case |
|---:|---:|---:|---:|---:|---:|
| 1151 | 0.0228069160093 | 41,208 | 41,208 | 41,208 | 41,208.000000 |
| 1263 | 0.0899020302486 | 41,208 | 41,208 | 41,208 | 41,208.000000 |
| 1347 | 0.510179882233 | 16,640 | 16,640 | 41,208 | 24,829.333333 |
| 1457 | 0.784993871899 | 16,640 | 16,640 | 16,640 | 16,640.000000 |
| 1569 | 0.0229321026039 | 41,208 | 41,208 | 41,208 | 41,208.000000 |
| 1673 | 0.0872623174346 | 41,208 | 41,208 | 41,208 | 41,208.000000 |
| 1787 | 0.497075139631 | 16,640 | 16,640 | 16,640 | 16,640.000000 |
| 1887 | 0.71449365661 | 16,640 | 16,640 | 16,640 | 16,640.000000 |

Each row comprises three related distribution-family cases, not three new independent seeds. All 24 MSE deltas are zero, all old functions remain preserved, and every promoted selected-model digest equals its parent selected-model digest.

### Net-cost interpretation

The 24 confirmation cases save **718,744 dense MAC** (mean 29,947.6667/case). The source-attributed evolution search and validation cost is **82,173,168 dense MAC**. Charging that cost to these 24 uses produces **−81,454,424 dense MAC net savings**. The source gives an illustrative break-even of **2,744 similar future tasks** if the observed mean saving persists. This is an arithmetic amortization estimate, not a demonstrated long-run return. It does not establish net wall-time, memory or energy benefit; dense MAC excludes scalar arithmetic and IO, and parent CPU excludes cold-child CPU. Ordinary-control compute is actually executed and is separately listed above.

## Integrity, complete raw evidence and local small files

The complete archive is **38,654,796 bytes**, SHA-256 `a5f3a0c8008a6b790b6e54656c0e5a2709b512b9a36450bf7398d4c6eb76ec9e`. It was downloaded in full to the authorized ROG host and independently reopened. All **4,659** manifest entries, totaling **59,632,173 uncompressed bytes**, match their declared byte lengths and SHA-256 hashes. Duplicate/missing/additional archive member names were rejected by the verification script. The frozen 47 source module hashes match.

Raw retained directory on ROG:

`/home/qian-qi/.local/state/hepta-kaggle-accounts/qiqian/batch/requests/cell-rsi-audit-new-seeds-20261213-v1/artifacts/v1`

The execution manifest, HTTP Content-Length and downloaded bytes/hash agree for all four published files. Kaggle provider list sizes do not agree: every file has an explicit `PROVIDER_SIZE_CONFLICT`. The adapter correctly retains this conflict and uses `manifest-and-http-v1`; the report does not claim provider size agreement.

| File | Bytes | SHA-256 |
|---|---:|---|
| artifact-manifest.json | 572 | `491beb6934e403cb152f3bd7fc3b9903d6d811b32be2733146b28281a84c02ac` |
| RUNNER_PROTOCOL.json | 567 | `e3177431d87e43dd168622dff6c96b0f036d5eefe251985c69acd890b6a496b9` |
| SUMMARY.json | 1,542 | `42a388e3438e2c335c843674e450f362e15b84cb7b2facc971eec8e004fadceb` |
| results.tar.gz | 38,654,796 | `a5f3a0c8008a6b790b6e54656c0e5a2709b512b9a36450bf7398d4c6eb76ec9e` |

Small exact files are copied into `cloud-cell-study/kaggle_verified/` and independently checked after transfer: execution manifest, SUMMARY, RUNNER_PROTOCOL, ENVIRONMENT, FINITE_PLAN and INDEPENDENT_VERIFICATION. DERIVED_ANALYSIS (SHA-256 `99871ad2f898255cf30eab8f6029132d68b4dcf924e43cfd70c08abb265cfb54`) preserves the 24 paired rows, per-seed metrics, fit-count derivation, cost scopes and input result hashes. DOWNLOAD_RECEIPT, FINAL_STATUS and LOCAL_TRANSFER_VERIFICATION retain their observation bases. The 38 MB archive remains at the original Kaggle v1/ROG location; it has **not** been copied into this Git repository or the ChatGPT workspace.

## Colab attempt and residual access blocker

Colab was tried first. The dedicated standard CPU runtime and kernel were created/bound under provisioning key `cell-rsi-audit-cpu-20261213-v1`. One queued adapter job (`6f48e473-bcff-4820-9bf1-9c7e162efbd5`) was created. The first host launch had an unknown acknowledgement; its exact original identity was fenced with retire_unobserved and historical outcome stayed unknown. Recovery used the same Colab job. Actual run then failed `AUTH_KEYRING_LOCKED / AuthRequired`.

The original local ledger established queued, submit_attempts=0 and no dispatch/cloud receipt. Its local cancellation succeeded with local_only_cancel=true. Cleanup of this newly allocated, never-dispatched runtime was attempted once through close-unstarted and was blocked by the same locked keyring. **release_confirmed=false**. It remains a concrete operations blocker: restore official OS keyring authorization, then reconcile/close only the original provisioning key. No secrets were retrieved or copied, authorization was not bypassed, and the failed cleanup was not repeatedly resubmitted.

## Scientific next step

This result supports keeping the bounded protocol and its controls. It strengthens the need for an editor × target experiment with held-out tasks, equal total budgets, frozen scoring, independent seed clusters, full retained costs and selection-adjusted uncertainty. A seven-name layout or identical finite candidate search cannot establish a recursive improvement advantage. This run is evidence for the existing mechanism and honest HOLD decision; it is not closure of the project’s full RSI/architecture blockers.
