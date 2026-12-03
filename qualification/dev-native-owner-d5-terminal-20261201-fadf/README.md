# D5 owner Context-limit failure: original evidence

The fixed D5 Linux qualification failed after all seven ordinary packages passed. It ran 1,230 ordinary tests with zero failures, 18 original ignored identities, and all 34 required cases passed. Explicit parent 0 passed. Explicit parent 1 failed; the remaining two parents, `just fix`, and final `just fmt` were not reached.

Run `46761523135`, job `143051074235`, artifact `15549076138` used qualifier `6d9b4a0b8befbb2a09d0377b0fc9744534a09125` and product `74acb7ea4160a3d13d2a85880b61de6385626048`. Its job completed at `2026-12-01T22:56:24Z`. The unchanged 2,993,591-byte ZIP has SHA-256 `901e8483f54a0c5d6e0f2da5e964afc6e6e895a556c7ff0186bcbb2e203e89a4` and existing Git blob `fa16946b3bbedd9b7f777ee28a90da0cc5d76cc9`.

## Actual failure and limits

`dev_native_memory_real_owner_serializes_writes_and_revokes` reached the unchanged service refusal: `context requires a 1..2048 byte query and a 1..4 result limit`. Fixed-source review identified its exact fixture call requesting limit 8. The production Context guard was correct; the later source correction requests limit 4 and preserves the guard and assertions.

Before that refusal, the parent passed assertions for two returned records and a current owner head. The original artifact does not retain those complete returned objects, a raw signed owner reply, or full cold-database bytes from that prefix. Its later revoke/cold-memory checks and the separate wrong-cut and live-Worker parents did not complete. This remains a failed qualification and does not establish the complete Worker-to-owner-to-cold-Memory chain.

The D6 product and qualification are separate source epochs. No old native run, uncertain write, original artifact reader, or network download was repeated while preparing this evidence set.

## Complete byte readback and reader corrections

The corrected artifact-only reader actually completed with exit zero. It matched all 615 ZIP members and 612 inner manifest files, all 568 selected source files, all 91 pins, the exact active inventory/JUnit identities, every required case, and the reached command order. All 49 frozen executable identities remained unchanged after the complete ordinary suite, successful parent 0, and failed parent 1. Only the 510,480-byte issuer executable is retained as actual executable bytes; other executables retain their hashes and sizes.

The first version of that reader incorrectly compared two original report identity lists to integer counts. Its source, original failure, and precise correction are preserved. The corrected reader checks exact list lengths and identity sets; no original artifact was changed. A separate root reader independently matched the whole ZIP, all selected raw source bytes against the actual Git tree, the inventory/JUnit set, frozen identities, and the same failure. Its first version incorrectly required an active filter match for ignored cases; its original source/failure and corrected execution are also preserved. A prior small schema-inspection error is explicitly recorded in that reader's saved result rather than replaced with an invented execution record.

`verify_saved.py` is the unchanged completed portable reader. It accepts only the fixed original ZIP and decompressed source-Git input, creates its result without overwriting, and executes no archived source, native test, model or Memory write. Both saved readers keep `native_qualification_passed: false`. The root focused reader inside `READER_HISTORY.json.gz` retains its original historical local paths and is not advertised as a portable command.

The selected Git metadata is derived from the actual complete 12,777-entry, nontruncated fixed Git API tree. It is not the raw API response or a complete repository dependency closure. Its immutable tree URL, original full response identity, complete denominator, and all selected blob/size/mode rows remain in `SOURCE_GIT_INPUT.json.gz`; the full API response is not duplicated here.

## Custody and cost scope

`CONTAINERS.json` binds compressed and decoded original bytes. The full original job log, successful readback and selected Git metadata are lossless gzip files. API, network and reader-history bundles retain exact original UTF-8 files and their identities. They include actual request intents, receiver start/terminal responses, complete stdout pages, the stable-version 46-chunk whole-archive transfer receipt, original reader failures, and successful corrections. The full original ZIP carries the transferred bytes; redundant base64 transport chunks are not duplicated.

The large-file policy changes only by adding this one exact original-ZIP path and its fixed SHA comment. The existing size threshold and checker remain unchanged. Final project integration gates belong to the owning audit branch; historical raw files and readers are not reformatted or rerun.

Original wrapper wall time and waited child CPU are bounded process observations. They do not establish complete provider, remote, GPU, training, or billable useful-work cost. The records remain controlled synthetic and provisional, without Replay, training, reward, or natural-user-consent authority.
