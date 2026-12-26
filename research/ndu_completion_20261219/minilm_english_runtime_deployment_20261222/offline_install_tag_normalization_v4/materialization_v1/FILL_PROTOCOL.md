# MiniLM offline-install v4 materialization

## Purpose and fixed scope

This source-only package creates the already frozen v4 source and Root-approved install authority. Root remains the only dispatcher and normal-ref publisher.

The fixed root is /home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v2. Only source_v4, transport_v4 and MATERIALIZATION_OFFLINE_INSTALL_SOURCE_v4.json may be added. source_v4 contains exactly 20 unchanged files / 195929 bytes; transport_v4 contains only AUTH.install.json. install_v4 and venv_v1 must be absent and are never created. All old directories, failed runs, acquisition evidence, wheels and model bytes remain outside the write scope.

The exact parent is materialize_minilm_continued.py from f176d6e233469e6357855c569bd8a81b62839506: blob 3c9fa487c4b444291a71747d58c794f4044205a6, 16546 bytes, SHA256 7307f3f78cdc1aef5c9f52dd7ae1541e27bdd5dac8b8e6621a6ca553d4de09ae. Root selected its successful lineage; this package verifies the source and exact patch, without rerunning it.

## Exact inputs and Root fill slots

Source publication is fixed to 6517df39b3cd36e9633bbcb901957e8f0990d7e4. The embedded 20 rows, source freeze and original v4 AUTH template are immutable.

CONFIG.template.json deliberately remains unapproved. Its permitted fill slots are:
- materialization_approved=true after Root review;
- approval_publication, the actual normal approval commit;
- previous_install_authority.content, the original previous approved AUTH UTF-8 bytes, with its immutable 9278-byte / 9ab1f5ce3b937d1ebaeeeea0285c6df7dc2b8e79431a0b69ef9a8a0129e00f33 pin;
- authority.content and authority.pin, the exact new approved AUTH bytes and full pin.

The new AUTH is derived only from the original v4 template. Allowed changes are approved=true and the two Root_review slots under ort_acquisition and continuation_acquisition. Both must equal the previous approved AUTH. All 11 inherited context fields are compared structurally with that pinned old original. No future H success is admitted or filled.

Root has already published the actual new AUTH at 82ac2ee19f640ae3d2e111ed0ec6fe6e2fc87bcf, blob 1b22c000dfca69a1b5434fb10f3b8726f1f4455f, 14490 bytes / aa66f5613daf946ee175302ce340dd35cb08dff8e2cca41350e965431b3af195. An actual CONFIG/REQUEST may embed this unchanged approval; retaining the unapproved template does not require another authorization operation.

Serialize a completed configuration once as UTF-8, compute its bytes and SHA256, use those same bytes as request.stdin and put the exact count/hash in the last two argv entries. A request containing placeholders is not dispatchable.

## Completed request in this delivery

CONFIG.json and REQUEST.json already contain Root's two published original AUTH texts and the exact v4 source publication. No fill slots remain in these two files. The approved CONFIG is 254713 bytes / 00f7b8bf1d760b0b3ce75f7ea3c81fc61fb9931e81d0d1f2e2726c005217871e. The unapproved CONFIG.template.json is retained as a separate immutable reference for the allowed field contract; it is not the request to dispatch.

The previous AUTH was read from b900c985ea2c9eefa62d363c484fefee93be6cef, blob be602eb5487a5c6280f0761fa8eb65af42c2f9f0. Both it and the new AUTH were fully hashed, and all 11 inherited fields compared equal. Approval of the installation source remains distinct from a successful installation: this delivery has no materialization H, installer H, environment result or numerical result.

## Before the first write

The materializer validates the complete stdin pin and rejects duplicate JSON keys and nonfinite JSON constants. It requires exact configuration and row key sets, checks every source pin, the pinned freeze and exact inventory, the original AUTH template, the old approved AUTH whole pin and the new AUTH's allowed changes.

Only then it calls builtin compile once on each of the seven fixed Python sources, with mode=exec, dont_inherit=True and optimize=0. Each code object is immediately deleted. The mode selects Python's module grammar; no returned object is executed or imported. Each attempt and success is recorded. No directory or file is created until all seven return.

## Writes and final acceptance

The fixed directory chain uses O_DIRECTORY|O_NOFOLLOW. Each payload uses O_CREAT|O_EXCL|O_NOFOLLOW, mode0600, full fsync and close. New directories use mode0700. Every payload has two full readbacks with ordinary owned single-link file checks, whole SHA256 and stable descriptor/path metadata. Directory inventories must be exact. The original root's top-level names and metadata are compared twice after creation; old subdirectory contents are not traversed, and no exclusive-writer claim is made.

The first error is retained and the written prefix is never deleted, renamed, overwritten or retried. If preflight fails before a root descriptor exists, no on-disk receipt may be possible; the terminal summary retains this failure.

The unique receipt is itself create-only, fully read back and fsynced. The terminal summary is produced after the final root inventory and all close attempts. Receipt or final close errors make that summary fail even if the earlier receipt had complete=true. Acceptance therefore requires the original H exit0 with complete durable terminal status and both EOFs, a complete final summary without first/receipt/cleanup errors, and the exact receipt pin/content. The receipt must have 21 complete payload records, 21 equal final readbacks, seven attempted/completed syntax checks for the fixed source pins, and zero prohibited operations; the summary must show the final inventory and complete 22-file written prefix including the receipt. Receipt.complete alone is insufficient.

This operation authorizes no installer, subprocess, network request, candidate import/exec or numerical forward. The old install_v3 H1 and 0-command failure remain unchanged.
