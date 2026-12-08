# Temporal fitting v2: sealed science, continuous normal-runtime execution

The source remains exactly `7a3f80f80309f01cf0475188c4c54be52034e179777f904a14a8b16c84830f9d`, protocol `e2cd992b34940585de1a57319e596e3f93d85db561bb0ff6cc14b42fa85a40bd`. No scientific population, data, seed, gradient rule, model or statistical endpoint is changed by this transport update. The first source-release README is retained byte-for-byte in `history/README_SOURCE_RELEASE_V1.md`.

## Actual status at this evidence checkpoint

The new source's first kernel qualification ran once on qiqian Colab, adapter job `e6ba56d6-6746-452b-bff1-6f43e5b5fe25`, within the explicitly owned provider request `hc-1f4e3bd74216a35ba577cf403219eed538b4634f`. Its complete 1,022,512-byte archive, 511 files and scientific result were independently read back and verified. Scientific result SHA is `9d0d6856d04423f208a8a598afc0ab49be0bf15e3bceed4b287a3fd903c1c97f`; archive SHA is `ba8a6afb53f1782347d57d8d2ec57f32ef0b59440314c11b956dfa5ba8c4b34d`.

**The remaining five qualification blocks, complete formal training and TEST are not claimed complete here.** The admitted continuation submitted step 001 once (original job `b51751a2-ee3a-483b-924f-a800db0f9291`). Its run and five-minute status observation both report `unknown` with `FileNotFoundError`, no cloud receipt and no proof that cloud execution stopped. The continuation correctly stopped at its terminal-execution gate; step 002 and later were not started. The original job is under read-only diagnosis. An unknown result is not a proven scientific failure or proof of zero execution. Subsequent success requires each complete original scientific population and archive to pass the frozen gates.

The new actual runtime has Python 3.13.18, Torch 2.14.1+cpu, NumPy 2.4.6, Pillow 13.0.0, CPU float64, AVX2, deterministic algorithms and one intra-op thread and one inter-op thread. All eighteen actual environment fields are retained in `transport/evidence/step000_actual_v1/VERIFIED.json`; later steps must match them exactly.

## Complete execution path

`transport/FROZEN_PIPELINE.json` fixes 273 tasks: six qualification blocks, qualification collection, 40 training chunks, 28-model registration, 224 TEST cohorts and the final complete collector. Formal totals remain 24 training runs / 960 updates and 53,760 actual four-modality TEST bundles. Eight actual qualification-update timings must admit a 24-update chunk before the first formal training claim.

Normal `hepta-compute` planning and execution create the initial explicitly owned runtime. Intermediate `hepta-colab-account run fetch` retrieves each original job's 32 declared artifacts plus two logs without releasing the VM. Only after all 273 tasks and their complete bytes are verified does the driver request normal final collect/release. Unknown science is never re-executed; only bounded reads of the same status or file may retry.

The original executable driver SHA is `83548cf833e47bcd45023f6769e1398994c777427ada8179d2a9853a3e35bde7`, cloud transport SHA `34db241823bad42dce08e68d33a88d61a8ed9952beeae52126771c29a8e70455`, and frozen pipeline SHA `8848c245c73360c1ad6ebe5a3389e5d137ab91dc98de5979a48f41fb7132d1aa`. Superseded 47-step drafts are historical files and were not executed.

## Original failures, bounded recoveries and the remaining unknown job

The first normal cold plan returned NO_READY_ACCOUNT / BOOTSTRAP_OPERATION_FAILED before any allocation, execution or registered provider request. Original owner, intent, refusal and normal REQUEST_NOT_FOUND evidence are retained. A later normal readiness observation found the same account ready with zero active runtime. One explicitly reviewed preallocation recovery kept the same logical request, science and plan; it did not resubmit a scientific task.

The first cloud task then executed successfully, but the outer driver assumed a `code_sha256` field inside the cloud receipt. The actual schema binds `code_sha256` at job level and `payload_sha256` inside the cloud receipt. The resulting KeyError happened before file fetch and before step 001. That failure is retained; zero verified tasks did not mean zero executed tasks.

`recover_original_step000_v1.py` (SHA `fc0f32581ab75109cc4da91f1466ee260e51bb2630a518b544344fdbc2282687`) pins the original driver, status, execute, plan, failure and owned identity. It keeps the top-level code binding and checks cloud/job payload identity and the same endpoint/kernel/session. It can only inspect and fetch the original completed job; it cannot execute, submit, allocate or release. Its actual complete recovery receipt is `9ffd1b33bf0acd66706254fee463fffcce90015942d069bdefbb7b8fff0ec918`.

`continue_original_pipeline_v1.py` (SHA `b0ca6e349fcd6a031ad6bb94f0fe4e94b6c47b40a56066d3ca390be6ef2eeb8d`) requires that exact complete reconciliation and the absence of every later step. It continues only 001 through 272. An independent AST comparison verified that the unstarted-step loop retains the original capacity, dependencies, scientific order, fixed keys and one submit/run per task. Original driver and failure files are not overwritten.

## Review and scope

`transport/reviews/` contains the original pipeline, zero-allocation recovery, original-job readback and continuation root reviews. Full raw science is retained at the original owned runtime/ROG paths bound by the receipts; this Git update is an evidence and code checkpoint, not a substitute for raw files. It includes no authentication credentials or model packets.

This remains a research branch. It studies synthetic conditional-distribution fitting and multi-step Hepta credit assignment; it does not establish natural semantic multimodal foundation capability, a general continuous-time theorem, global nonconvex training optimality, or improved deployed NDU. No main merge is performed.
