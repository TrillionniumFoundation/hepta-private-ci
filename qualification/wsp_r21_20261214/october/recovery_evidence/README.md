# October stage0 recovery state

This directory contains code identities, public-hour hash metadata, process receipts and transfer state. It contains no raw BI5 bytes, decoded quotes, NPZ data, checkpoint values, or stage1/stage2 results.

## Current usable data

| Location / observation | Hours | Evidence |
| --- | ---: | --- |
| Local `october_private`, individually checked against the published manifest | 21 | `post_resume_4_observation.json`; 05 October 05–15 and 06 October 05–14 UTC |
| Pocket4 frozen helper's verified hours, now fully transferred and checked locally | 19 | `v5_failure.json`, `transport_v5.json`, and `cache_import_v5.json`; 05 October 05–15 and 06 October 05–12 UTC |
| Additional remote hours not yet recovered as complete local files | 0 | All nineteen v5 members are now present and exact locally |
| Still missing locally | 67 | `missing_stage0.json` |
| Still missing according to the remote helper | 69 | `missing_stage0.json` |

The v5 archive has 470,853 bytes. All eight version-bound chunks have now been transferred and independently checked. The whole archive SHA is verified as `19a42f11fd52b59a51300b716941961a0d12fab0e4b7fb9d8bce80fcd499bae5`. Its receipt and every complete raw member match the frozen source and published hourly metadata. `post_resume_4_observation.json` repeats the complete-file and eight-chunk verification after ingestion. The archive is complete even though the helper's eighty-eight-hour collection remains incomplete.

Only the twenty-one locally checked hours may currently be counted as recovered for the collector. No complete stage0 receipt or NPZ set has been published, and no fit or later-stage selection was performed.

## Complete members recovered from the partial container

The five existing chunks were rechecked before local decompression of the gzip/tar envelope. `recover_prefix.py` accepted thirteen complete regular BI5 members only after checking each exact whitelist name, declared length and full published SHA. Seven were already exact in the cache and six were newly inserted. The following member, `2026/09/06/07h_ticks.bi5`, had only 18,758 of 32,672 bytes and was discarded. No BI5 quote payload was decoded.

`partial_members_v5.json` records the earlier chunk provenance, decompressed member offsets, member hashes and truncation boundary. Its historical `whole_container_complete` and `whole_archive_sha256_verified` fields remain false; the gzip end marker had not been observed at that time. Individual files were accepted because their complete independently published SHA matched. The later successful full transfer is recorded separately in `transport_v5.json`, `cache_import_v5.json` and `post_resume_4_observation.json`; the historical partial receipt is unchanged.

Three synthetic parser tests passed: accepting complete members while discarding a truncated member; rejecting a changed full body; and rejecting symlinks, outside-whitelist names and duplicate members. No Runtime qualification was rerun.

## Attempt history

| Attempt | Process identity | Observed outcome |
| --- | --- | --- |
| v1 | `1a2781cbe2e-10ced-1c7fb` | Authoritative exit 2; first uncached original URL returned 301, intentionally not followed by that provisional implementation. |
| v2 | `1a27821636e-10ced-1c850` | Authoritative exit 2; provisional HTTPS-only redirect rule rejected the publisher's HTTP Location. |
| v3 | `1a27829a5c4-10ced-1c8b9` | `launch_unknown`; formal `retire_unobserved` confirmed a future-launch fence. Historical execution and effects remain unknown. Never replay this identity. |
| v4 | `1a2782b0995-10ced-1c8cb` | Authoritative terminal exit 2; seven hours verified, then 05 October 12 UTC returned 503. Complete bundle transferred and verified. |
| v5 | `1a278328d4f-10ced-1c91f` | Launched after more than 379 seconds of cooldown. The previously failing hour succeeded on exactly the same HTTPS route. Nineteen hours verified, then 06 October 13 UTC returned 503. `v5_terminal.json` confirms exit 2 and durable complete logs. After recorded control-channel timeouts, one bounded continuation following a new recovery signal retrieved the remaining three chunks; the full archive and all members now pass local verification. |

The observed original redirect is `https://www.dukascopy.com/...` to `http://datafeed.dukascopy.com/...`. The approved v3 source upgrades only the scheme of the server-provided Location to HTTPS, preserving host, path and query, and requires every body to match the prepublished hourly size and SHA. No alternate-origin fallback, query guessing, or source retry occurs within a helper run.

## Primary collector retry and first-day reconstruction

After the primary collector's prior 503 cooldown, root ran the unchanged `collect.py` stage0 path again using the thirteen verified cached hours and the same public eighty-eight-hour inventory. Session 62756 exited with status 1 and fetched no additional complete hours. The collector recorded 503 from both published endpoints for 06 October 07 UTC; a WWW timeout followed by datafeed 503 for 08 UTC; then a WWW 503 for 09 UTC and stop. Its receipt states that 71 further hours were not dispatched. `primary_resume_2_failure.json` is an exact byte copy of that incomplete receipt. No stage0 NPZ publication occurred.

Root separately applied the original decoder to the eleven complete hours of **05 October only**. All five clocks matched the published input and payment hashes, and the reconstructed in-memory NPZ had the exact published SHA `a5dd136d6089a41a917ca1e5ee6d90668ced35685ccb8451e313ebcb1e57cb22`. The recorded runtime was 0.494317 seconds with NumPy 2.3.5. `first_fit_day_reconstruction.json` retains this evidence. It establishes compatibility for this real fit day; it does not establish completion of the eight-day stage0, perform fitting or selection, publish its NPZ into the gated dataset, or read later stages.

### Primary continuation 3: storage failure preserved

The next unchanged primary collector began with thirteen exact cached hours and recovered 06 October 07–09 UTC. The shared workspace then returned `OSError: [Errno 28] No space left on device` while publishing another hour. The collector could not save its own failure receipt, and the outer wrapper could not publish its result. The wrapper's observed exit code was 1; the subprocess exit code was not captured in a valid published result. `primary_resume_3_observed_storage_failure.json` preserves the full stderr, the sixteen reverified cached paths, and that distinction. The failed zero-byte `primary_resume_3_result.json` remains untouched locally and is not represented as valid JSON evidence.

After disk availability recovered, the complete v5 archive was ingested with the executed byte-only script preserved at `../recovery_payloads/ingest_bundle_executed.py`. It was run with `python -I -B`, with assertions enabled. This historical script uses assertions and must not be replayed under `-O`. Sixteen identical cached members were retained and 06 October 10–12 UTC were inserted, bringing the verified local cache to nineteen. No quote decoding occurred in the ingestion.

### Primary continuation 4: two more hours, then source failure

The fourth primary continuation checked the same collector, gate and manifest hashes, passed the original cooldown gate, and started from nineteen verified cached hours. It exited 1 after 129.267 seconds. 06 October 13–14 UTC were recovered from the original WWW route and matched their published hashes, bringing the local cache to twenty-one hours. The subsequent incomplete receipt records a WWW timeout for 06 October 15 UTC, both-endpoint timeouts for 07 October 05 UTC, both-endpoint 503 responses for 07 October 06 UTC, and 63 further hours not dispatched after the existing stop rule. `primary_resume_4_result.json` and the exact copied `primary_resume_4_stage0.incomplete.1797316412837471617.json` retain the outcome.

The collector is now terminal and its cache-writer ownership is released. No v6 helper has been started, no live model was changed, and no stage1/stage2 data was accessed.

## Exact continuation

`resume_state.json` and `frozen_launch_template.json` retain the continuation contract. The source SHA is `18d0bf5e84716aa80e08a5deae24d468411b6eafc6d9afb7eefb60d778fb84bb`; the unchanged published manifest SHA is `1c7a226f9767255bb128ebae5b8cb0faef2866eec4bd2b1b08abd116f32bc1ae`.

1. The original v5 job is authoritatively terminal: see `v5_terminal.json`. Its full durable exit record is distinct from the helper stdout result.
2. V5 transfer and ingestion are complete. The original fixed remote version, eight chunk hashes, whole archive SHA, receipt SHA, whitelist-member checks and nineteen-hour cache import are recorded separately. Do not repeat a completed transfer or overwrite the old partial receipt.
3. The current local inventory is twenty-one verified hours with sixty-seven missing. Check the published SHA before using any cached file. Existing local files must match exactly and must not be overwritten on disagreement. Serialize any subsequent helper ingestion with the original collector; never run parallel cache writers.
4. After ingestion and terminal confirmation, the authorized continuation permits at most eight additional bounded helper identities. Start only when a 503 has cooled for at least 120 seconds; stop if the same hour yields 503 in three consecutive attempts. A 401, 403 or 429 stops the recovery path without changing origin. Any other source failure requires review. Each helper uses the same frozen command, source, official route, manifest and cache.
5. The next stable key is `wsp-r21-stage0-recover-ef7f2d66edc9-v6-after-v5-503-cooldown`. Pass only `host`, `command`, `timeout_seconds` and `idempotency_key` from the template to `h_shell_start`; its other fields are verification metadata. Verify the returned request digest against the recorded digest.
6. For the primary path, retain the original frozen collector and all its refusal, backoff, stop and identity rules. Its fourth continuation is terminal; the current source failures are timeouts and 503 responses. For the remote path, the bounded helper contract above remains separate and no v6 request has been made. Once 88/88 local hours are verified, hand the bytes to the unchanged collector and gates. Recovery helpers must not decode quotes or open selection/final data.

The earlier control-channel outage is recorded separately from source errors and from the shared-disk ENOSPC event. A later successful fixed-version binary continuation closed the outstanding v5 transport. The latest collector outcome is a market-source timeout/503 failure; it is not a remaining archive-transport failure. No v6 source request has been made.

## Encoded source backups

`../recovery_payloads/v1.json`, `v2.json` and `v3.json` preserve the original zlib/base64 upload payloads without reconstruction. Both source and manifest decode to their recorded SHA-256; this was rechecked before saving. They contain code and public hourly hash metadata only. The v1/v2 versions retain their historical restrictive redirect rules; v3 is the approved frozen continuation source. Do not silently replace a recorded historical payload with a newer implementation.

The original `v5_partial_transfer.json` remains immutable because its exact SHA is cited by `partial_members_v5.json`. Later process status is stored separately in `v5_terminal.json`; it does not retroactively change the earlier transfer observation.
