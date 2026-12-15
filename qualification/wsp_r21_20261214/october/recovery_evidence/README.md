# October stage0 recovery state

This directory contains code identities, public-hour hash metadata, process receipts and transfer state. It contains no raw BI5 bytes, decoded quotes, NPZ data, checkpoint values, or stage1/stage2 results.

## Current usable data

| Location / observation | Hours | Evidence |
| --- | ---: | --- |
| Local `october_private`, individually checked against the published manifest | 13 | `cache_import_v4.json` and `partial_members_v5.json`; 05 October 05–15 and 06 October 05–06 UTC |
| Pocket4 frozen helper reports verified cached/downloaded hours | 19 | Complete v4 receipt plus v5 stdout; 05 October 05–15 and 06 October 05–12 UTC |
| Additional remote hours not yet recovered as complete local files | 6 | `v5_partial_transfer.json`; these are not local-ready |
| Still missing locally | 75 | `missing_stage0.json` |
| Still missing according to the remote helper | 69 | `missing_stage0.json` |

The v5 archive has 470,853 bytes. Five version-bound chunks, totaling 327,680 bytes, have been saved and independently checked. The complete archive SHA has **not** been checked because transfer is incomplete. Its recorded target SHA is `19a42f11fd52b59a51300b716941961a0d12fab0e4b7fb9d8bce80fcd499bae5`.

Only the thirteen local-ready hours may currently be counted as recovered for the collector. The helper's nineteen-hour observation is not a substitute for local byte verification or a complete stage0 fit.

## Complete members recovered from the partial container

The five existing chunks were rechecked before local decompression of the gzip/tar envelope. `recover_prefix.py` accepted thirteen complete regular BI5 members only after checking each exact whitelist name, declared length and full published SHA. Seven were already exact in the cache and six were newly inserted. The following member, `2026/09/06/07h_ticks.bi5`, had only 18,758 of 32,672 bytes and was discarded. No BI5 quote payload was decoded.

`partial_members_v5.json` records the chunk provenance, decompressed member offsets, member hashes and the truncation boundary. Both `whole_container_complete` and `whole_archive_sha256_verified` remain false; the gzip end marker was not observed. Individual files are accepted because their complete independently published SHA matches, not because the partial container passed a missing footer check. The complete archive still requires finishing and verifying as recorded below.

Three synthetic parser tests passed: accepting complete members while discarding a truncated member; rejecting a changed full body; and rejecting symlinks, outside-whitelist names and duplicate members. No Runtime qualification was rerun.

## Attempt history

| Attempt | Process identity | Observed outcome |
| --- | --- | --- |
| v1 | `1a2781cbe2e-10ced-1c7fb` | Authoritative exit 2; first uncached original URL returned 301, intentionally not followed by that provisional implementation. |
| v2 | `1a27821636e-10ced-1c850` | Authoritative exit 2; provisional HTTPS-only redirect rule rejected the publisher's HTTP Location. |
| v3 | `1a27829a5c4-10ced-1c8b9` | `launch_unknown`; formal `retire_unobserved` confirmed a future-launch fence. Historical execution and effects remain unknown. Never replay this identity. |
| v4 | `1a2782b0995-10ced-1c8cb` | Authoritative terminal exit 2; seven hours verified, then 05 October 12 UTC returned 503. Complete bundle transferred and verified. |
| v5 | `1a278328d4f-10ced-1c91f` | Launched after more than 379 seconds of cooldown. The previously failing hour succeeded on exactly the same HTTPS route. The helper reported nineteen verified hours, then 06 October 13 UTC returned 503. A later authoritative status finally confirmed terminal exit 2 with durable complete logs; `v5_terminal.json` preserves that result. The next binary continuation timed out without adding chunks. |

The observed original redirect is `https://www.dukascopy.com/...` to `http://datafeed.dukascopy.com/...`. The approved v3 source upgrades only the scheme of the server-provided Location to HTTPS, preserving host, path and query, and requires every body to match the prepublished hourly size and SHA. No alternate-origin fallback, query guessing, or source retry occurs within a helper run.

## Primary collector retry and first-day reconstruction

After the primary collector's prior 503 cooldown, root ran the unchanged `collect.py` stage0 path again using the thirteen verified cached hours and the same public eighty-eight-hour inventory. Session 62756 exited with status 1 and fetched no additional complete hours. The collector recorded 503 from both published endpoints for 06 October 07 UTC; a WWW timeout followed by datafeed 503 for 08 UTC; then a WWW 503 for 09 UTC and stop. Its receipt states that 71 further hours were not dispatched. `primary_resume_2_failure.json` is an exact byte copy of that incomplete receipt. No stage0 NPZ publication occurred.

Root separately applied the original decoder to the eleven complete hours of **05 October only**. All five clocks matched the published input and payment hashes, and the reconstructed in-memory NPZ had the exact published SHA `a5dd136d6089a41a917ca1e5ee6d90668ced35685ccb8451e313ebcb1e57cb22`. The recorded runtime was 0.494317 seconds with NumPy 2.3.5. `first_fit_day_reconstruction.json` retains this evidence. It establishes compatibility for this real fit day; it does not establish completion of the eight-day stage0, perform fitting or selection, publish its NPZ into the gated dataset, or read later stages.

The primary collector has exited, so its temporary cache-writer ownership is released. The remote helper may still only be continued after its original v5 identity is authoritatively reconciled and the bounded continuation conditions below hold.

## Exact continuation

`resume_state.json` and `frozen_launch_template.json` retain the continuation contract. The source SHA is `18d0bf5e84716aa80e08a5deae24d468411b6eafc6d9afb7eefb60d778fb84bb`; the unchanged published manifest SHA is `1c7a226f9767255bb128ebae5b8cb0faef2866eec4bd2b1b08abd116f32bc1ae`.

1. The original v5 job is now authoritatively terminal: see `v5_terminal.json`. Its full durable exit record is distinct from the helper stdout result. A successor still waits for the remaining transfer/identity checks below.
2. Resume `h_binary_read` of the recorded v5 archive at offset 327,680 with exactly the recorded `expected_version`. Check each returned chunk SHA before appending; retain all already verified chunks.
3. Check complete archive length/SHA and the receipt SHA. Reject unexpected archive members, symlinks, duplicate names, or any hour outside the eighty-eight-entry whitelist. Verify every raw member against the published manifest before copying. Existing local files must match exactly and must not be overwritten on disagreement.
4. After ingestion and terminal confirmation, the authorized continuation permits at most eight additional bounded helper identities. Start only when a 503 has cooled for at least 120 seconds; stop if the same hour yields 503 in three consecutive attempts. A 401, 403 or 429 stops the recovery path without changing origin. Any other source failure requires review. Each helper uses the same frozen command, source, official route, manifest and cache.
5. The next stable key is `wsp-r21-stage0-recover-ef7f2d66edc9-v6-after-v5-503-cooldown`. Pass only `host`, `command`, `timeout_seconds` and `idempotency_key` from the template to `h_shell_start`; its other fields are verification metadata. Verify the returned request digest against the recorded digest.
6. Once 88/88 local hours are verified, hand the bytes to the unchanged collector and gates. This recovery helper must not decode quotes or open selection/final data.

The current impediment is a separate control-channel outage: native binary reads and authoritative process-status queries stalled or returned SSH connection closure/MCP timeout. These failures are not evidence that the market source returned additional errors. No v6 source request has been made.

## Encoded source backups

`../recovery_payloads/v1.json`, `v2.json` and `v3.json` preserve the original zlib/base64 upload payloads without reconstruction. Both source and manifest decode to their recorded SHA-256; this was rechecked before saving. They contain code and public hourly hash metadata only. The v1/v2 versions retain their historical restrictive redirect rules; v3 is the approved frozen continuation source. Do not silently replace a recorded historical payload with a newer implementation.

The original `v5_partial_transfer.json` remains immutable because its exact SHA is cited by `partial_members_v5.json`. Later process status is stored separately in `v5_terminal.json`; it does not retroactively change the earlier transfer observation.
