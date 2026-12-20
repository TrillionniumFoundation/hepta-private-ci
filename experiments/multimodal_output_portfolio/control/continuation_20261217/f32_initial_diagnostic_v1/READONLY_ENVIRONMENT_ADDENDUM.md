# F32 failure: runtime-lock and current compute-discovery addendum

This supplements the preserved failure delivery 465db2451e2f455f60977c48fb598d71380c8826. Its earlier statement that the old lock had not yet been read remains an accurate historical statement; no old artifact is overwritten. No model, initial-state diagnostic, CI or cloud allocation was executed in this investigation. The only new remote process was the documented read-only compute evaluate command.

## Original lock, now read in full

Repository TrillionniumFoundation/hepta-private-ci, fixed commit fe66932432d7967e2e50e3b19487f3f2a215a502, under experiments/multimodal_output_portfolio/control/continuation_20261217/:

- desktop_encoder_environment_restore39_missing_v3/actual/evidence/runtime_lock.json
- desktop_encoder_environment_actual_20261218/v6_actual/originals/runtime_lock.json

Both yield the original 2,971 bytes: Git 2e57ba51cea8f9188b8099881d92517a9f99a4bc; SHA256 d42873ef856eb4d4d3f338895f590e834944a0db43547caa62407efc1078f623. It specifies Python 3.12.3, the venv entry, package versions including Torch 2.14.1+cpu, and Transformers source identities, with model_imports=false. It does not contain a CPU model, loaded BLAS implementation, effective FP32 precision flags or historical dispatch observations.

The original environment receipt 4ae898899957351b8d1c5a7c6bc6327284893d27 records the 8,014,048-byte Python executable / SHA256 665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a. A new normal desktop file_info independently returned those same bytes for /home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python, version 2050:58069679:8014048:1797655880176769696:1797655880177769668. Its first read failed with SSH 255 and is preserved; only the same read was repeated. Current torch/version.py also reports 2.14.1+cpu and Torch Git 5c4886908584029761b579af026dcfb627c84070; no import was used to obtain this.

The current desktop hardware snapshot reports Intel Xeon E5-2673 v3 @ 2.40 GHz. This is a current observation, not proof of the CPU used by the old successful run. The failed GHA receipt separately observed Xeon Platinum 8573C / AVX512 and a different resolved Python binary/build. These differences provide hypotheses, not an established cause. The earliest saved differing quantity remains the initial fused state; old affine/pre-tanh words were not saved.

## Current normal read-only resource discovery

The current parser and evaluate/probe bodies were read before invoking the normal CLI on configured host rog:

`/home/qian-qi/.local/bin/hepta-compute evaluate --accelerator cpu --timeout 60 --json`

Normal process job 1a2914423c7-774e-a9d4, request digest 8a8047a027fb916919b3796bf30574709f21aee97bfbf4a0b9a72fc54026f509, completed exit 0 with complete durable output, 2,374 stdout bytes and empty stderr. One status read failed with SSH 255; the same job was re-observed, not restarted. The source shows evaluate calls only provider inventory/readiness/quota probes. No plan, provision, allocate or execute task path was called. The native observation timestamps are preserved verbatim in the original stdout; they are not silently substituted for the client's date context.

| Provider/account | Current observation | Scope |
|---|---|---|
| Colab sunfo | authenticated, eligible, ready; active runtime count 0; no blockers | Can be considered for a future normal CPU allocation; no allocation guarantee |
| Colab tomas | authenticated, eligible, ready; active runtime count 0; no blockers | Same |
| Colab qiqian | authenticated and eligible; active runtime count 1; EXISTING_RUNTIME_REQUIRES_EXPLICIT_BINDING | No attempt to bind or reuse that runtime |
| Kaggle qiqian/sunfo/tomas | authenticated=false, ready=false, HTTP_ERROR | Exact returned blocker; no invented HTTP status or authentication cause |

Fresh accounts with zero active runtimes have no observed current remote Python/Torch/memory/CPU profile. The historical Colab environment record 1847bf32ecd10bb0fe54c712f1e9d09a18abdf23 reported Python 3.13.18 / Torch 2.14.1+cu130 metadata and unlimited memory.max/cpu.max. It is not a measurement of these new ready accounts.

## The Colab gap is implemented protocol capability, not user permission

The current ROG launcher and module manifest still bind /home/qian-qi/.hepta-kaggle-adoption-releases/v13-colab-collection-decoupled-7201/. The complete hepta_compute_base.py is Git 7b440647992d6a19747b72552a3be602a9542584, SHA256 bd9096289d9e1a8612488f96fb0c91c984e504fef07c0a77d5e7c3050c5ee5e9. Its validate_provider_intent explicitly raises COLAB_EXPLICIT_NETWORK_OR_INPUT_REFS_UNSUPPORTED when a Colab intent carries private_input_manifest_sha256, Kaggle source references, or that network flag. This is a real unsupported-interface check. It is not a statement that the user is unauthorized to use their own Colab account.

The current release-map binds research-30ec7cd-20261130 at /home/qian-qi/.hepta-colab-releases/20261130-research-resource-profiles-30ec7cd/. Relevant immutable sources are:

| File | Complete Git blob | Relevant implementation |
|---|---|---|
| hepta_colab.py | cecd2673c5976f816f334afce68f6f603a80bd19 | Profile; Ledger.submit; Engine.run; OfficialSDKProvider |
| remote_runner.py | c0f712d8144b0636fa3924c79a3f211635e5d627 | Resource validation, owned claim, child, receipt |
| resource_profiles.py | 0f1244b4ad9fc9041b976fa5c521abaad0e75494 | Only wall, per-artifact and output limits |
| account_launcher.py | 2ee8eab5e18cfafb3097326636251120ea5aee28 | Normal account/session binding |
| release_dispatcher.py | 8836bfe6a124a3457e038d09f840ad284c4e72f7 | Current release selection and normal submit interface |

Profile and Ledger.submit have no private-input inventory. The request hash binds profile, code, artifacts, wall and runner; Engine.run's payload carries the same fields. Thus deleting the router guard alone would leave the inputs untransported and unverified. OfficialSDKProvider authenticates the selected account and checks kernel/session identity. Its existing ContentsClient.upload primitive is used by write_bytes only for <=65,536-byte control messages, notably cancellation. Sending chunks through that control route would evade the current input contract, not implement it.

The current resource profile fields are max_wall_seconds, max_artifact_bytes and max_output_bytes. The remote bootstrap sets only RLIMIT_FSIZE. The runner monitors wall/output and terminates its process group, but it has no CPU RLIMIT, address-space limit, affinity, niceness or memory/cpu cgroup interface. Its wall timer excludes later publication and bounded stopping grace. These source facts establish a missing resource interface; they do not establish that the host lacks all platform limits.

## Minimal legitimate new version

Preserve all current authentication, account selection, session/kernel identity, unresolved-job/busy, request-id conflict and ownership checks. Keep existing legacy behavior and its guard. A new explicitly versioned path must bind a canonical private-input manifest, all lengths/SHA256, bounded total bytes, and a fixed resource profile into the normal request hash before any remote effect. It must stage only into that new job's owned directory through the authenticated SDK, keep partial/unknown upload state tied to the original request, and require exact complete remote input verification before the scientific child. Private payload bytes are not placed in executable source, logs, cancellation messages or a public dataset.

The remote runner then verifies its own claim plus complete input inventory and source/profile identities, admits only regular no-symlink paths, and publishes input/after-immutability evidence. A normal collection step retrieves whole original output bytes under explicit caps. A failed or unknown upload cannot be silently retried as a second allocation or adopted from an unrelated runtime.

For this small diagnostic a distinct single-process CPU/AS/FSIZE/NOFILE/CORE/affinity profile can be implemented and observed. RLIMIT_CPU limits cumulative process CPU time, affinity limits eligible CPUs, and RLIMIT_AS limits virtual address space; none is a 1-GiB aggregate cgroup or a one-core CPU quota. Torch may reserve enough virtual address space to fail an AS=1-GiB profile even with low RSS. A new resource version must state that distinction; delegated cgroup controls can be required only if actually supported and observed. No privilege escalation, unbound runtime reuse or presumed installation is included.

This addendum freezes the evidence and design boundary. The following code delta will be prepared separately against these exact sources and reviewed before ROOT chooses any deployment or allocation. Existing LP success, old failed F32 results and existing source identities remain unchanged.
