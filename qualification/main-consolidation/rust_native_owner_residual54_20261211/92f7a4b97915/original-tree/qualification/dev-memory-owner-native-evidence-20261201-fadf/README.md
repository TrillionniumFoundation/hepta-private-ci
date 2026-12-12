# Dev Memory owner A: complete Agentd native evidence

Product source: `f641cc8c7e154c2298b2229da0c6a55d79d2e752`.

Qualification source: `f69cb2edb2cee6145dd4f6c99dd5ec8a4ba2d5fa`, tree `c84a19f555bb3a66704b10cd0de09ed657e629a9`.

Original run: [46657091599](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46657091599). Original Ubuntu job: `142676365396`. Original artifact: `15494426978`.

## Actual result and limits

The complete original Agentd package ran once: **277 passed, zero failed, six original ignored**. The full inventory contains 283 identities. All 277 active identities appear exactly once in the original JUnit and passed. All three new owner initialization/status CLI subprocess controls passed. The existing rollback rejection case passed in 0.285 seconds on this GNU runner. This does not erase the separately retained earlier musl failure.

The original macOS ARM job `142676364922` was cancelled with runner ID zero and no steps. Its cause remains UNKNOWN in this evidence. No ARM test or retry was performed for this source.

This stage qualifies explicit operator configuration, private initialization, status, and existing Agentd behavior. It does not run cross-UID RPC, authorize Memory writes, reconstruct a live capture from stored JSON, validate teacher correctness, train a model, adopt a candidate, or grant a reward. The original authority marker remains `DENY_ALL`.

## Independent byte readback

The exact original ZIP is 1,074,473 bytes with SHA-256 `5b8d9837bd0d26a29486fda08beaed729b043871eb1aa5fcf82c70038dce57b7` and Git blob `36d5e43a6a124302d3e1b67b1122a0abf7c72d67`. All 202 original files are retained without rewriting: 200 manifest entries, the manifest itself, and one external copy of the temporary-root controls log. That external copy exactly matches the copy inside the manifest.

The independent reader verified every manifest entry, all 155 selected raw source files against their actual Git blob identities, all 22 source pins, the full inventory and JUnit, and the original report. The source metadata comes from a complete, nontruncated tree with 12,732 entries. This is a selected source snapshot, not an archive of every repository source file. The fixed tree and selected metadata remain available for a third party to repeat the comparison.

The original eight commands completed in order: format preflight, fixture build, Cargo metadata, complete test inventory, complete Agentd tests, scoped fix, final format, and diff check. No tests ran after fix or format. Every post-tool source delta is empty.

All four production executable identities are retained before inventory preparation, at the post-inventory freeze, and after native tests, fix, and format. The three Agentd executable paths are bound to actual nextest non-test binary metadata under the actual Cargo package ID. All four identities remain identical after the freeze. The earlier preparation changes are retained. The original archive stores executable hashes, paths, and sizes; it does not store executable payload bytes.

The owned temporary root was recorded as UID 1001, mode 0700, device 66305, inode 4752968, with canonical parent `/tmp`. Original cleanup is true, root existence is false, and the cleanup error is null. The reader validates the retained identity object and cleanup records; it cannot stat a directory that the original job already removed.

## Reader history and custody

The first reader, retained as `FIRST_READER.py`, incorrectly required `TEMP_ROOT.created` to be a boolean. The original helper records a directory identity object. That reader actually failed and its original stderr is retained. The corrected `readback.py` checks the metadata object's UID, mode, device, inode, path byte length, canonical parent relationship, and the unchanged cleanup assertions. It reads the already downloaded exact ZIP. No second download, native test, model call, or archived Python execution was used to correct the reader.

The first readback process was `1a231eaf2e4-50d7-27b`. The metadata-only inspection was `1a231eb6c16-50d7-282`. The corrected readback process was `1a231ecaa76-50d7-28d`, actually succeeded with exit zero and complete durable output. Complete original process tool responses are retained privately; the public receipt omits account and remote-control paths.

The ZIP was transferred through 17 bounded reads pinned to the same file version. Each chunk SHA-256 and the full SHA-256 and Git blob identity were independently checked before Git publication.

Historical JSON and the complete original job log are stored in lossless gzip containers. `container_reader.py` actually used Python's standard gzip implementation to compress and decompress every raw input and verify exact bytes. `CONTAINER_READBACK.json` records both raw and container identities. No historical text was edited to satisfy repository spelling or formatting gates.

The plain original readback JSON has Git blob `0726d66d49bdd90efa3aaabd62404ff9dd164ba2`; source Git input is `79c95ff11e267cadb398df966b17c632ffb0d709`; original execution is `f2787e4c4dee11be84da892332422ee08d538455`. The containers preserve those exact bytes.

## Cost scope

Original complete-package command wall time was 98.975599153 seconds and waited child CPU was 158.553735 seconds. Nextest reported 95.504 seconds. Scoped fix took 229.217072997 seconds of wall time and 417.261447 seconds of waited child CPU. Final format took 0.364676529 seconds.

These command measurements exclude checkout and tool setup and do not establish total host, teacher, remote-provider, GPU, learning, or billable useful-work cost. They are engineering qualification measurements.

## Reproduction

Decompress `SOURCE_GIT_INPUT.json.gz` and `ORIGINAL_JOBS.json.gz` using a standard gzip library. Invoke `readback.py` with a JSON object on standard input containing `artifact: 15494426978`, `archive_path` pointing to the retained `ORIGINAL.zip`, the decoded `git_input`, the original jobs JSON text as `jobs_raw`, and the exact reader text as `reader_source`. It creates a fresh private output directory and rejects mismatched bytes or incomplete gates. It does not import any archived code.

Do not invoke the archived qualification runner to reproduce this readback. The evidence reader itself performs no native or model execution.
