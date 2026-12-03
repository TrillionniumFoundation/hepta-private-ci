# Fixed original artifact readback after executor recovery

This checkpoint preserves six original CI ZIP files, their fixed input metadata,
the exact independent reader, and its actual readback receipts. All six local
reader invocations completed with exit code 0 on 2026-12-01. No archived Python,
Rust, ELF, native qualification, model, or training process was executed.

| Artifact ID | Original source          | Original full package result     | Manifest files | Git files compared | Retained source files |
| ----------- | ------------------------ | -------------------------------- | -------------: | -----------------: | --------------------: |
| 15464863620 | Memory b962415           | 285 passed, 0 failed, 7 skipped  |             36 |       107 selected |                     9 |
| 15464884491 | Memory b962415           | 285 passed, 0 failed, 7 skipped  |             36 |       107 selected |                     9 |
| 15463189801 | Session 4300170, Windows | 372 passed, 0 failed, 23 skipped |             56 |              11271 |                    29 |
| 15465075695 | Pong 801e66c, Intel      | 503 passed, 3 failed, 3 skipped  |             33 |              11273 |                    19 |
| 15467330450 | Pong 06ea41c, Intel      | 485 passed, 21 failed, 3 skipped |             37 |              11273 |                    19 |
| 15466208866 | Skills fe0f0f5           | 175 passed, 0 failed, 0 skipped  |             41 |              11251 |                    18 |

The Memory fanout case passed in 2.657 seconds on Ubuntu and 3.588 seconds on
Intel. The Session resume case passed in 0.059 seconds. The two Pong cases passed
in 0.395 and 0.391 seconds while their complete packages retained the failures
above. Both skill-root cases passed in 0.008 seconds. These are engineering
qualification observations, with no learning, adoption, reward, or speedup claim.

## Byte custody and source comparison

ARTIFACTS.json fixes every original run, job, source commit, full tree SHA,
archive length, SHA-256, platform result, and original package denominator.
The files named metadata-\*.json.gz contain the exact normalized GitHub connector
responses supplied to the local verifier. READBACK.json.gz preserves each
actual result, all original manifest entries, the source scope, reader hashes,
and retained source comparisons.

The reader checks every manifested file and exact archive coverage. ZIP directory
entries do not participate in file manifests. It reads the fixed Git objects with
git --no-replace-objects, obtains the entire source list using git ls-tree -rz
--full-tree, requires exact equality with the original snapshot path set, and
recomputes each blob from git cat-file --batch. There is no accepted truncated
tree or partial path list. Memory uses the original producer's selected scope.

The Windows archive records 11042 files whose checkout bytes match only a strict
whole-file LF-to-CRLF conversion of the fixed Git bytes. The receipt lists those
paths separately. It does not describe them as identical raw Git bytes. The
retained Windows source files are compared to their actual checkout bytes.

Complete per-file Git comparison tables remain in the recovered workspace.
They are reproducible from the original snapshots, fixed Git commits/trees, and
this exact reader. Their SHA-256 values and counts are retained in the receipts;
this checkpoint does not claim to archive those complete generated tables.

## Reproducing only the readback

Restore the repository containing the fixed commits and decompress the relevant
metadata JSON to a new file. Run verify_local.py with --artifact-id, --archive,
--metadata, --git-repository, and a new --output directory. The source repository's
worktree and HEAD are never modified. All inputs are fixed; this command reads
Git objects and ZIP bytes and never executes their contents.

The original cancelled ARM peer jobs 142479075093 and 142494606716 retain
UNKNOWN cancellation reasons. The separate ROG read operation
native-replay-build-artifact-read-46601937482-fadf-v1 also remains UNKNOWN.
A successful readback does not reclassify either original Pong qualification.

GZIP_READBACK.json is a separate standard-library gzip.decompress check of the
fixed original Skills job-log container at audit commit 75b489f. It verifies the
142861-byte container and its complete 142828-byte original log. It is not an
additional original-ZIP validation. The original raw Git blob remains
2fe6251dc64700d2c122359990721a3bd3f0723b.

The exact reader files passed local Python AST parsing. A peer independently
read verify_local.py, readback_io.py, and ARTIFACTS.json without executing them
and found no blocking byte-custody or scope issue. Repository publication and
its original formatting gates remain the integrating owner's responsibility.

## Historical helper presentation

The unchanged repository whitespace check rejected two trailing blank lines in
`readback_io.py`. The presented helper removes only two final LF bytes and has an
identical Python AST. `PRESENTATION_CORRECTION.json` identifies both versions;
`readback_io.ORIGINAL.py.gz` retains the exact helper used by the original reader
execution, and the original publication manifest is retained in a lossless gzip
container. Original ZIPs and execution receipts are unchanged. No native tests or
artifact readers were rerun for this presentation correction.
