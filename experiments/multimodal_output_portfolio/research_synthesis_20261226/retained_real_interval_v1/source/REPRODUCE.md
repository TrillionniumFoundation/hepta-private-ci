# Fixed execution interface

The source directory contains exactly the files listed by SOURCE_MANIFEST.json plus that manifest. No candidate module is imported by static preparation. A normal root-authorized run uses `/usr/bin/python3.14 -I -S -B` and the original pinned executable SHA in PROTOCOL.json. The exact Python binary is pinned; this is not a claim that every operating-system or standard-library file was prehashed.

There are two independent one-shot roles. `qualify` reads no saved RESULT. `diagnose` is blocked until its role-specific publication includes accepted actual qualification evidence with exact paths, lengths and hashes. Root must first review/publish this source and authorize qualification; no placeholder manifest, commit or actual gate is an authorization.

## Qualification CLI

    /usr/bin/python3.14 -I -S -B SOURCE/run_intervals.py --role qualify --source-manifest ACTUAL_SOURCE_MANIFEST_SHA --commit ACTUAL_SOURCE_COMMIT --publication ROOT/ROOT_QUALIFICATION_PUBLICATION.json --output ROOT/first_qualification_q1

The normal request uses host rog, cpu_quota_percent 100, memory_max_bytes 805306368, nice 15, timeout_seconds 90. CPU affinity is restricted to the first available CPU. The scientific cooperative limit is 30 seconds, RLIMIT_CPU is (30,35), RLIMIT_AS 512 MiB. Standard one-thread environment variables are all 1. No network, subprocess, model or native worker is called.

## Later diagnostic CLI

    /usr/bin/python3.14 -I -S -B SOURCE/run_intervals.py --role diagnose --source-manifest ACTUAL_SOURCE_MANIFEST_SHA --commit ACTUAL_SOURCE_COMMIT --publication ROOT/ROOT_DIAGNOSTIC_PUBLICATION.json --output ROOT/first_diagnostic_q1 --input ROOT/RESULT.original.json

This second request has normal timeout 180 seconds and cooperative/CPU limits 90/(90,95). It retains the complete 1225529-byte original RESULT. Actual qualification gate fields must include `result`, `process`, `receipt`, `manifest`, `normal_status`, `normal_logs`, each a path/bytes/sha256 pin; `normal_job_id`; `source_manifest_sha256`; and `accepted_by_root=true`. The original complete normal status and full-log responses may be raw MCP wrappers or their exact JSON bodies. The runner validates the authoritative succeeded/exit0/complete/durable/terminal-publication and stream counts, and reads all qualification archive members through CRC and complete EOF. It does not replay qualification.

Root publications use schema `ndu.saved-reference.rational-publication.v1` and contain the actual commit, source_manifest_sha256, source_full_readback_passed=true, authorize_role, and exact output path. Diagnostic publication additionally contains actual_qualification and original_reference_result_fully_verified_by_root=true. Source-only drafts set source_only=true and cannot run.

## Retention and stopping

Every logical call first appends its exact request. Every actual return is appended before its caller checks a predicate or deadline. Domain exceptions and false endpoint certificates remain in the prefix. Per append means written, not durable; phase ACK means fsync and a full readback of the written prefix. Qualification ACKs after each of18 cases; diagnosis ACKs after each complete tree. Both attempt final close once and then save source-after, PROCESS, FILE_MANIFEST, ZIP_STORED with full member SHA/CRC/EOF verification, and an external receipt. Any exception, time/work/size limit, short write or finalization failure is preserved and cannot be relabeled as a pass. An OS kill may leave a partial prefix without PROCESS/receipt; actual normal status and streams remain authoritative.

The archive cap is96 MiB, with64 MiB journal and256 KiB per record. The finite elementary-loop counter is not an estimate of all arithmetic or physical runtime. No automatic retry, wider bracket, additional term, new candidate or host substitution is allowed. A resource failure is a failure of this execution contract, not evidence against a mathematical endpoint gain.

Successful diagnosis means all fixed proof operations completed. Each gain independently reports whether its strict lower bound exceeds zero and2^-24. A complete nonpositive/inconclusive interval is retained; no owner is adopted and the original selected index is unchanged.
