# Third Pong fixture epoch: original Intel success and cancelled ARM job

Source is `7ee129083d0f776c5015329f535aee629a93ed6e`, tree
`9ac79c088e4f8c256eb0e82076a88df21b6577dd`. The original
[workflow](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46610137229)
ran Intel job `142512937528` successfully. Its ARM peer `142512936967`
was cancelled with runner ID zero and no steps. The initial readback did not yet
establish the cause. Subsequent original GitHub annotations identify failure to
acquire a hosted runner and a macOS ARM capacity constraint. The single supported
infrastructure retry also ended cancelled, without a runner or any steps. This
is not a two-platform qualification or a claim that all repository checks passed.

## Original observations

The complete original `codex-exec-server` package reported **506 passed, zero
failed, three skipped**, with zero qualification retries and two test threads.
The native tests took 71.308 seconds; the full test command including preparation
took 1236.5819591069999 seconds. Pong reported PASS in 0.492 seconds. All five
required stable-handle controls reported PASS. Their original capability-based
early returns remain in the source, so these PASS lines alone do not establish
that every conditional operating-system probe was exercised.

The original ping interval, Pong deadline and outer message deadline remain
25 ms, 100 ms and one second. Six actual Pong replies are still required by the
fixture. Production filesystem authorization was not changed. The third epoch
restored the ordinary common CI temporary environment, canonicalized only the
fixture's existing allowed roots, and added the same-target positive assertion
before the deny-glob assertion. This combination passed; the result does not
isolate the causal contribution of each fixture change or retrospectively prove
the cause of the original Pong failure.

The earlier Intel outcomes remain failures: `801e66c` reported 503/3/3 and
`06ea41c` reported 485/21/3 (passed/failed/skipped). Both earlier archives and
their cancelled ARM peers are preserved by the adjacent restored-artifact
evidence. Neither failure was replaced by this success.

## Byte and source verification

`ORIGINAL.zip` is the complete original 1,915,575-byte artifact `15470275413`:

- SHA256: `dd35f8e8557be0467f07a5f9e763f64410831c70099170fdc6629c9bbc47aca5`.
- Git blob: `822ce9ec1d8469a1346f72da41d01875feeef2e6`.
- 47 members, with all 46 payload members covered by the original manifest.
- All 11,273 tracked source files were compared against actual Git blobs at the
  fixed source commit; 20 retained source files also matched exactly.
- Before-tests, after-tests and after-fix/format source snapshots are identical.
  Final source status and diff are empty.
- The original order is tests, scoped fix, format, then read-only inspection.
  No test was rerun after the final fix/format phase.

The independent artifact reader exited zero. It performed zero native tests,
zero model executions and no execution of archived source. The full generated
per-file comparison table remains local and reproducible; `READBACK.json.gz`
retains its exact SHA256, counts, full source identity and reader identities.

The full decoded job log and original GitHub artifact/job API responses are
stored in lossless standard gzip containers. `CONTAINERS.json` binds both the
uncompressed and compressed bytes. Every container was decompressed with
Python's standard library and compared byte for byte before publication.
The original job log's UTF-8 representation is 133,790 bytes with SHA256
`b7124be735bbcc3d61bcb8454a3c77bf5b4731825bd708b0ec7a80eee41973b4`.

To reproduce only the archive readback, decompress `METADATA.json.gz` into a
new temporary file and run `verify_local.py` with artifact ID `15470275413`,
the original ZIP, that metadata file, a Git repository containing the fixed
source objects, and a new output directory outside that repository. The reader
does not run archived code. `PUBLICATION.json` identifies the original readback
set. The subsequent `SINGLE_ARM_RETRY.json` and
`SINGLE_ARM_RETRY_TERMINAL.json` bind the one infrastructure retry, its original
API responses and its terminal outcome. The original failure remains retained.

Attempt-two ARM job `142548029671` was cancelled at 10:04:11 UTC on December 1,
2026, after never acquiring a runner. The inherited Intel record
`142548032190` retains the original execution times, steps and runner identity;
it is not another execution of the 506 tests. The API changed only the observed
runner-group metadata from zero to null among those compared fields. No further
retry was requested. Original official annotations are retained in the adjacent
`mac-arm-runner-capacity-20261201` evidence directory.

The exact ZIP path is the sole new blob-size exception for this epoch. The
512000-byte policy remains unchanged. This evidence grants no learning,
deployment, reward, consumer-use or chain-work authority.

## Historical helper presentation

The unchanged repository whitespace check rejected two trailing blank lines in
`readback_io.py`. The presented helper removes only two final LF bytes and has an
identical Python AST. `PRESENTATION_CORRECTION.json` identifies both versions;
`readback_io.ORIGINAL.py.gz` retains the exact helper used by the original reader
execution, and the original publication manifest is retained in a lossless gzip
container. Original ZIPs and execution receipts are unchanged. No native tests or
artifact readers were rerun for this presentation correction.
