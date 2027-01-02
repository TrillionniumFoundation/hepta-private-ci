# Original B preflight failures

This evidence preserves both failed formatter epochs before the actual native
execution. None of these four jobs compiled or ran the owner package or the
explicit cross-UID parent. A successful artifact readback means the failure bytes
were verified; it does not change the original qualification result.

| Epoch | Source                                     | Original run | Ubuntu job   | Intel job    | Actual failure                               |
| ----- | ------------------------------------------ | ------------ | ------------ | ------------ | -------------------------------------------- |
| 1     | `e9beeebc6d685d8a2f5beb528886ee800d1d4631` | 46685634637  | 142778720747 | 142778720502 | DotSlash launcher absent                     |
| 2     | `e4bf91b21e212c2a5f8ac2b6ab5ec480860bb55d` | 46688687469  | 142789886419 | 142789885814 | BUILD attribute order rejected by Buildifier |

Each original ZIP has 174 members, a complete 172-file inner manifest, and
159 selected raw source files. Those source bytes were compared with the actual
nontruncated Git tree at the exact source commit. This is selected source custody,
not a complete dependency closure. The original command intent, full command
log, exception, unchanged-source evidence and successful owned temporary-root
cleanup are retained inside each ZIP.

The ARM jobs in both epochs were cancelled with no native execution. Their
cancellation causes remain unknown. No job was cancelled or retried by this
publication. The later complete native epoch is separate evidence and does not
erase these failures.

## Contents and verification

`PROVENANCE.json` binds each original archive and historical readback to its
source, run, job, byte length, SHA-256 and Git blob identity. `CONTAINERS.json`
binds eleven lossless gzip files to their original logs, Git input metadata,
readback tool responses and formatter preparation evidence. The standard Python
gzip implementation compressed and decompressed every container with byte-for-byte
equality. The four original ZIPs are unchanged.

`READ_EPOCH1.py` and `READ_EPOCH2.py` preserve the actual original download/readback
programs. They are historical source; reproducing the archive checks does not
require executing them or making another network request. Run the portable
reader against this directory instead:

```bash
python3 verify_saved.py --root qualification/dev-memory-owner-rpc-preflight-evidence-20261201-fadf --output /tmp/owner-preflight-readback.json
```

The output path must be new. The reader uses explicit checks even under Python
optimization, verifies complete manifests and all selected raw Git sources,
and does not import or execute anything from an archive.

## Changes following the failures

The second epoch installed the repository's already pinned DotSlash action.
The source correction in `334edfbecaeb394de846bf1a535a85ba4c63f0d4` only moved the
existing BUILD attribute to its canonical position. Its values and target scope
were unchanged. A standalone Buildifier download attempt timed out without
formatter output; it is retained as a failed preparation attempt. The subsequent
syntax-only comparison verified equal keyword-normalized structure and did not
claim to execute Buildifier. Actual hosted preflight results belong to the next
qualifier source `b1785f328b5a99da77b50b1e8ffd09023b7959e2`.

No training, Memory mutation, teacher evaluation, model selection or useful-work
settlement occurred in these four failed preflight jobs. Command CPU values
measure waited child processes only and are not complete host or billable cost.
