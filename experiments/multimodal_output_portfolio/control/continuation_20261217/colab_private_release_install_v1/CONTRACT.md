# Immutable Colab release installation and one declared-input probe

Status: PREPARED ONLY. The sources below have not been installed or executed. No H request, cloud SDK call, authentication, allocation, dependency installation, daemon change, workflow dispatch or ref update was performed by this preparation. ROOT alone executes the reviewed normal requests. The original 74a4871feadf3584ee14bcf3b920feefa710d03b package remains byte-identical.

## 1. Exact release split

The frozen copy plan has **49 destinations**, comprising **46 immutable release files plus three live switch destinations**. The installer creates the 46 files in four previously absent release roots, with one subordinate `trusted` directory. It stages the three switch postimages under its own task directory. It never writes the three live destinations.

| New release root below `/home/qian-qi` | Files |
|---|---:|
| `.hepta-colab-releases/private-inputs-process-v1` | 15 |
| `.hepta-colab-releases/private-inputs-process-control-v1` | 12 |
| `.hepta-kaggle-adoption-releases/v14-colab-private-inputs-process-v1` | 18 |
| `.hepta-colab-releases/private-inputs-process-dispatch-v1` | 1 |

Of the 49 rows, 31 source paths are reused deployed files and 18 rows use 12 distinct frozen postimages. Every distinct reused path is read completely and checked against its frozen SHA before creating a release root. All reused paths and the four original entry/manifest preimages are rechecked, including stable file metadata, after publication. No borrowed source is imported or executed. `INSTALL_INPUT.json` contains the exact new bytes; its source paths for prepared postimages are provenance labels, never remote read targets.

All four release roots and the installer task directory must initially be absent. Their parents must already exist. Existing files, symlinks, changed preimages, unsafe ownership/modes or any size mismatch cause failure. No release is overwritten, resumed, deleted or silently reused. Failure can leave a create-only prefix; a missing final receipt, timeout or partial inventory is not success and does not permit activation. The script checks regular single-link files, owner/mode, parent directories and readback bytes using no-follow descriptors. It does not claim immunity to a malicious concurrent same-UID or root process.

## 2. Installer identity and bounded execution

Host is the configured **rog** account, whose effective home must be `/home/qian-qi`. The installer uses existing `/usr/bin/python3.14`, SHA `52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41`, and explicit `-I -S -B -u`. The normal CREATE is absent-only. PROCESS passes exact SOURCE and stdin SHA values, with the full canonical stdin under 1 MiB. The source also verifies its fixed remote path and interpreter bytes.

The normal H request asks for 60 seconds, MemoryMax 256 MiB, CPUQuota 100% and nice 15. The source applies AS 256 MiB, CPU 40/41 seconds, FSIZE 4 MiB per file, NOFILE 64 and CORE zero, and an absolute 50-second self alarm. It starts no subprocess. These self limits are distinct from the requested H limits; actual H/cgroup enforcement must be observed, not inferred from this prepared request. Alarm or hard CPU termination may prevent final receipt publication.

The destination-source-byte sum is limited to 16 MiB, including the three staged switch bodies. Each file is at most 4 MiB. The copied canonical input is at most 1 MiB; manifest and receipt are each at most 256 KiB. Thus the success artifact envelope, excluding the separately staged installer source itself, is at most 18,350,080 bytes. This is a counted output boundary, not a filesystem quota. The unchanged remote files' actual lengths are not yet observed by this package; they remain bounded and hash-pinned admission inputs.

The installer writes `INSTALL_INPUT.original.json`, `INSTALL_MANIFEST.json`, `INSTALL_RECEIPT.json` and three activation candidate files in its task directory. Only a normal successful terminal plus a complete 46-file namespace, three matching staged postimages, full readback identities and unchanged original/reused sources permits the next phase.

## 3. Three separate normal activation operations

The live paths and full old byte identities are fixed in `ACTIVATION_BINDING.json`. No account credentials, journals, existing task records or historical release entries are changed. The new release map retains every old job release verbatim; old job lookup remains tied to the original runner hash. Both existing SDK installations and the legacy `diagnose-inputs` entry remain unchanged.

The proposed order is:

1. `/home/qian-qi/.local/bin/hepta-colab-account`: switch to the new dispatcher, while the old map remains valid. `_release_map` and `_routing_map` are byte-identical between the frozen dispatchers; this is a static compatibility fact, not a new live observation.
2. `/home/qian-qi/.config/hepta-colab/release-map.json`: select the new job/control closures, preserving every historical job mapping.
3. `/home/qian-qi/.local/bin/hepta-compute`: select v14 so the explicit new private-input option is available through the normal router.

These are three individual atomic file publications, **not** a multi-file transaction. ROOT stops after any failed or unknown write, retains its original operation identity, and observes the actual state before deciding a reviewed next step. There is no automatic rollback, retry, account rotation or alternative route.

`ACTIVATION_FILE_INFO_REQUESTS.json` contains the three normal read requests. Fresh normal file-info responses must match the complete old SHA, byte length and mode observed by the installer. `render_activation_requests.py` is a local data renderer, never a remote executor: given the actual complete install receipt and these observations, it copies each opaque `version` verbatim into three `h_binary_write` bodies using current `data_base64`. It will not synthesize versions or use `absent` for existing live files. Normal binary_write preserves the existing descriptor-bound mode/ownership; script executability must remain intact.

At preparation time those fresh observations and the successful install receipt do not exist. Consequently no switch request is yet dispatchable. The historical compute/map version tokens are retained as history only; no historical account-launcher version has been supplied. This is a missing current-state prerequisite, not a request for additional user authorization. ROOT must independently confirm the normal installer terminal and closure before submitting any rendered switch. The renderer intentionally does not claim it verified a normal job terminal.

## 4. One small normal private-input probe

The probe has one fixed request ID, `ndu-colab-private-roundtrip-v1`, and one fixed 4,096-byte synthetic owned fixture, declared **private** using the exact six-field existing manifest schema. The source, fixture and declaration have three separate absent-only normal CREATE requests. They are not a split private-upload transport; the normal helper must make and transfer **one complete ZIP** through its explicit authenticated private-upload API. Source/log/argv contain the fixture identity, never its payload. No input is relabeled public.

The plan request explicitly selects the user's configured `sunfo` Colab account, CPU, 60 seconds, the fixed task/source/manifest and `--colab-private-inputs-v1`. The plan must observe current authenticated readiness through the normal interface. This preparation does not assert the account is still ready or reserve/reuse a runtime. The plan, execute, inspect and collect request grammar was read from the actual frozen adoption/base parsers. No fallback account, unbound session, Kaggle route or alternate upload is prepared.

ROOT first verifies activation and the three staged probe byte identities. ROOT then performs normal plan, checks its frozen source/manifest/archive/helper/profile/account identity, and submits the **one** execute operation. Each control request has its own fixed idempotency key. A response timeout or uncertain effect is observed under the original request; it is not permission to allocate or dispatch again. The normal inspect/collect path retains its ownership and cleanup rules. No direct SDK/auth call or resource-release bypass is added.

The source only reads `payload.bin`, checks full bytes/SHA and the before-child attestation, checks the actual process resource receipt against its own PID/current limits, writes and rereads `roundtrip.bin`, and writes `PROBE.json`. It makes zero model, codec, actor, training, network or subprocess calls. The identity shared between the two receipts is checked, but the application cannot independently attest the authenticated kernel: that remains the normal provider's fixed binding and collection contract.

The source does **not** write or mutate the reserved attestations. Its in-child report requires `all_file_bytes_unchanged_after_child` still be null. Only the retained normal after-child attestation may assert that every input remains unchanged after the stopped child. Normal adapter/router collection must independently verify that attestation, the resource receipt and the original manifest. A successful in-child report by itself is insufficient.

## 5. Probe resources and acceptance

The frozen profile is `private-cpu-process-60-v1`: scientific child CPU 45/46 seconds, AS at most 1 GiB, FSIZE at most 4 MiB, NOFILE at most 64, CORE zero, affinity to one permitted CPU, nice at least 15. Stricter inherited limits are retained. Actual values are saved and compared. This profile has **no cgroup, aggregate memory/CPU or process-count guarantee**. Parent/kernel/upload/SDK phases are separate, as in 74a. The local H control request caps are separate from this remote child profile.

The prepared control timeouts are plan 180, execute 600, inspect 90 and collect 180 seconds. They are finite local observation windows, not whole-cloud-task guarantees. Collection is limited to 1 MiB. The application outputs are at most 65,536 bytes each and the fixed roundtrip is 4,096 bytes; the two reserved receipts are at most 65,536 bytes each. The profile's existing remote logging/artifact bounds remain unchanged. The source has one fixed version and no adaptive environment changes or automatic re-dispatch.

To report a successful capability probe, retain the normal terminal, unchanged request/account/kernel/session binding, complete original artifacts and full manifest checks, exact 4,096-byte roundtrip, successful probe report, both authentic reserved receipts, and the normal router's input verification and resource-release outcome. A release-pending or unknown cleanup state must remain separately visible even if bytes were collected. This does not establish a numerical training environment, Torch compatibility, a 1-GiB cgroup, privacy from the provider, or performance of any scientific model.

## 6. Validation and SDK boundary

This package performs only static AST syntax and pure data/identity/request checks during preparation; it does not import or run the installer, renderer, probe, frozen release, SDK, or cloud. Previous local mock tests are evidence for the separately published mock scope, not actual cloud transfer.

The installed SDK `ContentsClient.upload` implementation/signature has not been read from saved source. The unchanged old API call and the new whole-upload call both use `upload(str(source), remote_path)`, and that call shape passed the local mock transport. This does not establish real SDK behavior. The normal one-shot probe, after ROOT's deployment review, is the bounded observation needed to test that live route. Any SDK signature/behavior failure must be preserved rather than bypassed.
