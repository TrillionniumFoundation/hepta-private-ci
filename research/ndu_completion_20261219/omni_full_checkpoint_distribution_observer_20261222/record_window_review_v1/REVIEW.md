# Independent review: official RECORD bounded-window repair

## Scope and outcome

Reviewed publication 15bf5babd950817f8f1ed50c923aa0bab1d138ea and the complete old/new official_wheels.py files. No definite defect was found in the changed window location, repeat whole-stream verification, or preservation of the existing global budget controls. This is a focused source and existing-evidence review, not a new execution of qualification tests or a claim that a complete Colab inference run passed.

The new local source is byte-identical to the published source at research/ndu_completion_20261219/omni_full_checkpoint_distribution_observer_20261222/source/official_wheels.py, Git blob 2e7a9ba1ca8b874f8560f7ecd787f89b2d5939c1.

| Source | Bytes | SHA256 |
| --- | --- | --- |
| Before repair | 15018 | 47aa662b7f18722d6561b4535d37b32583f01b86b0cf03315459510268227c84 |
| Published repair | 17433 | c38b16c2d3052a97d4a87380cf7802da875aa57904ad2efddc48678fecdfad81 |

## Window location and bounds

The central directory must still fit entirely inside the retained final 8 MiB. Its absolute local RECORD offset is checked to leave room for the 30-byte local header before the central directory. The uncompressed RECORD cap remains 4 MiB and the compressed RECORD cap remains 8 MiB.

If the local header precedes the retained tail, the requested window starts at that exact absolute local offset. Its length is min(cd_offset - local, 30 + 2 * 65535 + compressed). The two 16-bit local-header name/extra fields therefore fit within the admitted maximum. The simultaneous assignment tail, start, local = window, cd_offset - local, 0 correctly evaluates the old absolute local offset before rebasing it.

The returned window must be an immutable bytes object of the exact requested length. The local header signature, method and unencrypted flag remain checked, the local filename must equal the central-directory filename, and body + compressed must fit before both the central-directory boundary and retained-window boundary. Exact decompressed length, deflate completion and CRC checks remain in place. Source: source/after.py lines 252-305.

## Second full stream and identity

_verified_window does not accept an isolated unverified range response. It repeats the same fixed selected URL through the original _open and _body functions. The response must be a complete HTTP 200 response with unchanged URL, identity encoding, and the same complete Content-Length as the first pass and selected metadata.

It hashes every byte of the second full body while retaining only overlap with the bounded window. The complete byte count and whole-wheel SHA256 must equal the same selected wheel identity before the window is returned. This catches changes outside the retained window as well as inside it. Responses are closed through finally paths. The first pass also completes its original whole-wheel verification before extract_record is called. Source: source/after.py lines 178-225.

## Shared global budgets and publication

Both streams use the same OfficialWheels instance, absolute deadline, request ledger and cumulative wire-byte counter. There is no new client or per-window reset. Existing caps remain: wheel 1 GiB, cumulative accepted wire bytes 5 GiB, requests 256, distributions 128, and retained RECORD contents 32 MiB. The only new retained window is capped at 8 MiB + 30 + 2 * 65535 bytes. The fixed official authority check and no-redirect policy are unchanged; the pre-existing NVIDIA exception remains bound to its exact fixed wheel URL.

The cumulative wire check remains the original post-read rejection check; it is not a claim of exact network-byte pre-reservation. A second full stream legitimately consumes another complete wheel's bytes and one request, and can exhaust an existing cap. This repair does not increase those caps or guarantee that a broader observer workload fits within them.

The RECORD is subsequently tied to the owning distribution, parsed and checked for the blank self-row before the existing output and cache publication. The original final absolute-deadline check remains. Source: source/after.py lines 66-129 and 206-244.

## Existing evidence reviewed; not rerun

The original 25 offline cases all report passed=true, source unchanged, zero network requests and zero model calls. Coverage includes stored/deflated tail and early-RECORD paths; wrong window type or length; CRC, header, encryption, body extent and compression failures; duplicate RECORD and truncated EOCD; second-stream full accounting; mutation outside the retained window; changed full length; truncated/extra stream bytes; cumulative wire cap; and invalid window bounds. Original H job: 1a2a4d08b5d-d253-15fe0, actual exit 0, complete durable output, confirmed terminal publication and both streams at EOF.

The existing fixed real-pandas qualification also reports passed=true and unchanged source. For the 12,711,809-byte pandas 2.2.3 cp313 wheel, the actual local offset is 39,479 while the retained tail begins at 4,323,201. The verified window retains 195,520 bytes, so this evidence exercises the early-RECORD branch rather than merely the old tail path. The RECORD contains 146,937 bytes and 1,509 entries, with SHA256 cbfd99cdd3f0ddddcdcbf8881cedba8a6adb70d092138b787fdd063accb41e77.

Its request ledger records 113,854 metadata bytes plus two complete 12,711,809-byte wheel streams: 25,537,472 cumulative wire bytes across three requests. Both streams bind wheel SHA256 f3a255b2c19987fbbe62a9dfd6cff7ff2aa9ccab3fc75218fd4b7530f01efa24. The fixed pandas/compat/_constants.py member is also bound by its 536-byte size and digest. Original H job: 1a2a4d0fbc4-d253-15fe7, actual exit 0, complete durable output, confirmed terminal publication and both streams at EOF.

The real-pandas receipt records 22,783,679,202 ns wall and 121,075,135 ns CPU, with zero model calls and zero package installations. This is the existing qualification's cost, not this review's byte-packaging cost.

Complete reviewed qualification sources and exact published evidence JSON are included under qualification/ and evidence/. No test or model was executed and no frozen source was changed for this independent review. A whole-stack inference result remains a separate piece of evidence.
