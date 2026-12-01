# Complete original session-resume helper-preparation epoch

This directory preserves both original artifacts and complete decoded job logs
from [run 46595560834](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46595560834).
The source is `b9ea656a45a5c4b2d00d26a1a4ce3fb31575f540`, tree
`0e5fec9d3d77c15b1fd982792a243b37e07df800`.

| Original platform | Job          | Original package outcome        | Final qualification                            |
| ----------------- | ------------ | ------------------------------- | ---------------------------------------------- |
| Ubuntu 24.04      | 142463668291 | 499 passed, 1 failed, 3 skipped | Failed; fix/format not reached                 |
| Windows           | 142463668781 | 372 passed, 23 skipped          | Passed; scoped fix, final format, clean source |

The exact original `exec_server_resumes_detached_session_without_killing_processes`
case passed on both platforms: 0.107 seconds on Linux and 0.066 seconds on Windows.
The Linux failure remains
`shared::sandboxed_file_operations_cannot_read_helper_siblings`, with SIGABRT.
The complete package cannot be called successful on Linux. The original 5-second
resume deadline, protocol error `-32010`, process survival and response assertions
were retained; neither qualification used test retries.

The sole Linux failure copies the filesystem helper into an isolated directory.
The subsequent candidate `430017087f2d51e029365e38ae8c4de680f0b46b` prepares the
same-source bwrap in an owned runtime PATH and builds helpers from the workspace
directory. That is a separate source epoch. Source inspection does not establish
the complete historical SIGABRT cause, and results from the next epoch cannot
replace this original failed outcome.

## Original byte custody and independent readback

| Archive                | Provider artifact | Bytes   | SHA-256                                                            |
| ---------------------- | ----------------- | ------- | ------------------------------------------------------------------ |
| `ubuntu-ORIGINAL.zip`  | 15462146461       | 836872  | `773ce26e6defa13c22331013f367558e0508f4b9e43bbcf8c2944da134668221` |
| `windows-ORIGINAL.zip` | 15462709172       | 2006847 | `38c7abc3940ee6d2d1ec03be89ba344c675f049a1a527ab2b0ddeede96f6d000` |

The read-only root verifier checked every original manifest entry: 45 of 45 for
Linux and 53 of 53 for Windows. The only member outside each manifest is the
manifest itself. Both original ZIPs remain byte-for-byte unchanged.

Each archive fingerprints 11,271 tracked checkout paths and retains 26 selected
source files as actual bytes. All 26 retained Linux files match their canonical
Git blobs. All 26 retained Windows files match after reversing checkout CRLF line
endings; their original CRLF bytes remain in the ZIP. The Windows before-test,
after-test and after-fix/format fingerprints are equal. Both final source diffs
and status records are empty. These are fingerprints of all tracked files,
not a claim that all dependency source bytes are archived.

Runtime helper hashes and sizes are in `RUNTIME_HELPERS.json` inside the original
artifacts. Their executable bytes are not included in these ZIPs. The complete
decoded provider logs are retained as deterministic gzip files, without excerpt
substitution. The independent checks and exact case lines are recorded in
`ROOT_INDEPENDENT_READBACK.json.gz`. This is an unchanged historical source
receipt in gzip form, not a declaration that the recorded workflow exists on
the separate audit branch. The decoded receipt has SHA-256
`f42553cdd94462de35e19a05d5f52080adee8b06d6869a2e190b06bc7db7f3c2`.

No model, scientific final, training study, or reward settlement was executed by
this artifact readback. No tests followed the final fix/format phase in the
successful Windows qualification.
