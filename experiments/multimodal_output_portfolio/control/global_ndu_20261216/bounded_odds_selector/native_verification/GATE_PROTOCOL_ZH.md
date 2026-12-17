# Ordinary HIA bounded-odds native gate (prospective)

## Frozen scope

This single engineering gate uses Hepta `dc7c2d68440cc030426054e19665b6f20a85290a` (tree `4d61e95c141b8bfe27dc668a64954e0be8e26a41`). The source bundle contains exactly 56 unchanged upstream files, 736960 UTF-8 bytes, including the direct emitter's 36-file implementation hash closure, four ABI JSON resources, its actual default import closure and pyproject.toml. The bundle is 780259 bytes / SHA256 `a3480590f3461fda3e5aa48bf49a6026f620ce8b0a17e39b9dbbab7e350f836a`. This is a finite source snapshot, not a checkout of the full repository or evidence of a deployed runtime upgrade.

R20/R21 assembly and Core are unchanged b9afa4/e7ca73 and 2ec896/653cd7. The exact corner oracle is `3ee910a72d6622c60ef9ac1d63c7a81d22c3a7c7`; its existing 415 cases per variant and 15 host rejections are the only cohort. No quantizer, actor, random sampling, neural network, model, training, old HIA gate or other math fixture is executed.

## Real path and acceptance

For each R: invoke real `assemble_program`, verify the separately frozen Core JSON, compare canonical Core bytes, and require one function/block, 170 operations and six u64 arguments/one u64 result. Call the ordinary direct emitter and `compile_program_machine(kind="shared", linker="/usr/bin/ld", timeout_seconds=remaining, parent_death_guard=True)`. The convenience build_core path is intentionally not used because this pinned source does not forward the timeout to compile_program_machine.

Preserve actual object, canonical Core, final ELF, implementation/source hashes, linker executable hash/version, complete command logs and build receipts. The generated library is loaded only after the receipt's bytes/hash are matched. ctypes arguments and result are explicitly uint64. A successful build receipt alone means emitted, not executed.

Every one of the 830 original cases calls both native and the real VM (max_steps=172, heap=0, call_depth=1); the actual VM receipt must report 172 ticks and zero resource counters. Native and VM full words must agree and match the independent exact corner enumeration, including packed objective/probability semantics. Check 760 valid / 70 invalid-word calls, the required k=1 in all 24 nonuniform tie cases, and all 15 malformed-host rejections before any FFI cast. The opcode implementation is not reproduced as the oracle.

The ordinary Python-hosted compiler/default helpers are selected explicitly by requiring no environment key starting HEPTA_. External LD_PRELOAD/LD_LIBRARY_PATH overrides are refused. Each imported Hepta module is compiled from the same bytes just pinned; unknown Hepta imports fail. No installed image, fallback compiler, selfhost manifest, machine plan or shared worker is selected. Source inputs and extracted 56 files are hashed again after execution; actual ELF bytes are read again after calls.

## Boundaries

This gives finite source/VM/native agreement under the ordinary Linux x86-64 LP64 linker/loader/libc/hardware assumptions. It is not an all-u64 machine refinement proof. The 170-op selector is outside the separate 64-op Safe Core proof profile; that profile is not called or widened. No compiler self-hosting, floating arithmetic, multimodal model quality or global policy optimality is claimed. The exact q values, legal mask, shared scale and paid bounds producer remain caller obligations.

## One frozen resource profile

Use Ubuntu 24.04 x86-64 with CPython 3.12.16, isolated mode, optimize=0 and bytecode writes disabled. No Python package install is required. Affinity is exactly one currently allowed CPU, nice=15. Parent and child set/check AS=256 MiB, CPU soft/hard 20/21 seconds, CORE=0 and per-file FSIZE=8 MiB. These are process limits; aggregate observed parent plus reaped descendants CPU must also be <=20 seconds. AS is not mislabelled RSS, cgroup quota or a machine-wide limit.

The parent whole-phase deadline is 60 seconds from before source reads through final receipt, inventory and stdout observation. A child gets only a remaining duration and establishes its own monotonic epoch. Three seconds are reserved within the same parent window for finalization; they are not added to the budget. The fixed phase helper has one shared <=2-second failure cleanup deadline; late completion cannot pass. The verifier is one child, guarded with Linux parent-death SIGKILL before exec. Upstream native link commands use their own existing parent-death guardian/capture cleanup. A failure or missing receipt must not imply that all 830 calls ran.

Output success envelope: 8 MiB for all owned files, including snapshots, extracted upstream sources, object/ELF, all case rows and logs. Source input total <=2 MiB, each input <=2 MiB; JSONL <=2 MiB; verifier JSON <=2 MiB; each stdout/stderr <=256 KiB. Before two final metadata files, <=7.5 MiB must remain; inventory and receipt each have a 256 KiB write-time cap. This is checked successful-artifact accounting plus FSIZE, not an aggregate real-time filesystem quota. Partial files are retained on failure.

The normal outer Actions process allowance may be 90 seconds; it does not widen this 60-second gate. No retry, second case set, alternate linker or automatic budget increase is permitted. Parent must preserve the first execution identity and failed partials before any explicit repair.

## Input staging and artifacts

The bounded supervisor accepts a newly staged flat input directory with exactly its pinned logical files: upstream_bundle.json; exact_oracle.py; bounded_odds_r20.hepta/core.json; bounded_odds_r21.hepta/core.json; verify_native_selector.py; frozen_phase.py; GATE_PROTOCOL_ZH.md; CONTRACT_ZH.md. The original repository paths and complete byte identities are in the RUN manifest. The supervisor snapshots only these inputs plus its own supplied trusted SHA. Unknown sibling files are not imported.

No source in a downloaded artifact is executed. The first run uses reviewed Git source. All actual receipt/result/source files and hidden workflow must be archived even on failure. An upload/source inventory is producer evidence, not independent verification that a downloaded ZIP is complete.

Actual repository `just fmt` is a separate declared CI phase, using its own pinned tools and budget; it must not rewrite the frozen Hepta snapshot or be represented by a syntax-only check. This native gate does not claim format success before its real log is obtained. This document and all source are prospective until that one execution has a real receipt.

## Actions integration

The new trigger is only `native_verification/RUN_HIA_NATIVE_20261217.json` on the research branch. Original attempt 1 only; checkout and setup-python use the existing exact action commits. No gate is retried. The 18-file outer source closure includes the ten logical gate inputs, the bounded supervisor, CI helper, this new workflow, and the five repository format files. Source snapshots include the hidden workflow. The inner 56-file upstream extraction stays part of its own artifact budget.

Preflight's 60 seconds covers source/manifest checks, create-only staging, syntax compilation without importing those modules and publication. Format uses one shared 90-second phase for `just --version`, `just fmt --base c85957819d29c603f648b896ab8315a0bb8a03f1` and a clean Git diff check. The pinned Just version is 1.51.0. This base is the actual previously successful priority-repair source; its original job log was read. Git compare reports it is ten commits behind source cohort 8b80aea4bfc2c79f6868e8d364773aab7675ad10, within fetch-depth 128. Later added commits must preserve base reachability.

The native outer launcher has 90 seconds solely to call the one 60-second bounded supervisor and retain its result. Its process-group observation is not a substitute for the inner receipt: both outer completion and inner passed/group_absent/one-child are required. A missing inner receipt leaves cleanup unverified. The final always-run inventory is separately limited to 60 seconds and an outer 16 MiB success envelope including source staging and inner artifacts; 512 KiB is reserved for its final inventory. Artifacts upload with hidden files and overwrite disabled even on failure. No package install, network model acquisition or scientific rerun is added.

The current repository formatter does not assign experiments Python files to Ruff. A real successful `just fmt` log therefore proves its owning-root entry ran; it must not be described as Ruff formatting the new experiment files. Scientific and upstream source pins must remain unchanged through formatting.


## Bounded recovery through the original job log

Always-inventory additionally relays only these exact existing files, in this priority order: `format_receipt.json`; `run_01/runner_receipt.json`; `run_01/results/verification.json`; `run_01/child.stderr.txt`; `run_01/results/case_results.jsonl`. The combined selected raw-byte cap is 2 MiB. A file that would exceed the remaining cap is omitted whole with `omitted_combined_raw_cap`, its observed size and any known inventory identity. A missing file is explicitly `missing`; an unreadable or changed selected file is `read_failed`. There is no fabricated file, truncated-success blob, new numerical computation or alternate cohort.

When the complete file scan recorded an identity, the forwarding read must match that identity. A scan or receipt-JSON interpretation failure does not prevent bounded opaque forwarding of available original files: an eligible file without a recorded inventory identity is independently read and hashed, explicitly marked `inventory_bound=false`, and leaves `complete_inventory=false`. Receipt interpretation errors are retained separately. A disappearing previously inventoried file or failed selected read also makes the inventory incomplete. This recovery behavior does not convert a partial inventory into a complete one.

For every eligible file, stdout carries `HIA_NATIVE_EVIDENCE_BEGIN` with path, bytes/SHA256/Git-blob identity, inventory binding, base64 encoding, raw chunk size 24576 and chunk count. Consecutive `HIA_NATIVE_EVIDENCE_CHUNK` lines carry the same path, zero-based index and base64 data; `HIA_NATIVE_EVIDENCE_END` repeats the BEGIN identity/count. A zero-byte file has zero chunks and a BEGIN/END pair. A receiver must have both envelopes, every unique consecutive chunk and matching reconstructed bytes/hash before treating a file as recovered. Missing, duplicate or truncated log chunks do not prove recovery. A recovered file marked unbound still requires independent provenance checking against its original source and execution evidence.

The final SUMMARY and artifact inventory distinguish `status_sweep_complete` from `all_requested_files_forwarded`. Neither asserts that the enclosed gate passed. Only the original file contents and their original execution/receipt predicates determine that result. Missing or whole-file size omissions are explicit and may leave `all_requested_files_forwarded=false`; they do not fabricate the missing report. All original files and artifact uploads remain retained; this log route does not replace the artifact.

The original inventory 60-second deadline includes rereading, hashing, base64 conversion and every flushed stdout record. It is checked before and after each stdout line, after the final stdout, and after the final inventory write. Late or interrupted forwarding remains incomplete and exits nonzero. No native verifier, 830+830 workload, inner resource budget, workflow trigger, installation, download or retry is changed.
