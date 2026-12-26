# Single-lstat retained-output candidate

This is an unexecuted research candidate. It retains full-tree enumeration and changes no runtime-owner, clock, memory, output, phase, scientific or selection contract. There is no cross-phase cache.

## Minimal production delta

`candidate.patch` applies to `source/runtime_measure.py` in an assembled V4/S1 execution source tree. It adds the standard-library `stat` import and changes only this per-file clause:

```python
info = path.lstat()
require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
        "independent retained regular files")
total += info.st_size
```

The original V4 file is Git blob `ed66f2a2242faed40f5c450960020b088904e01b`, SHA256 `f00e473e5e0a7d3d536f8dc6171e94a3acd571370365753c5e3225e92d1cb399`, referenced by the source manifest at research commit `7f306261003a8daa5fb63c5041c59c1d090b150f` of `TrillionniumFoundation/hepta-private-ci`. The candidate file SHA256 is `4b9262e64b01c081725d85807a4cd0a53ea015bbe7762a398a539fa925e84424`.

The patch is +4/-3 lines. A static AST comparison confirms that everything outside `retained()` and the new `stat` import is unchanged. Both versions retain `checked_path(root)`, `os.walk(root, followlinks=False)`, the same per-directory symlink check, the same regular-file refusal text, and the original logical size sum. The 512-MiB output constant, 2-GiB memory constant, actual cgroup/clock observations and unknown physical-write accounting remain untouched.

The patch is a new source revision. Do not change any earlier retained source-manifest claim or label the modified bytes as the old original. Root must bind the new sources in the qualification/execution manifest before a run.

## Stable-tree equivalence

Assume a fixed directory tree with stable file types, names, links and sizes during the compared observations, and consistent successful metadata reads under the same credentials. Let the first `lstat` of a visited file produce mode M, link count L and size Z.

The original predicate is:

`path.is_file() and not path.is_symlink() and L == 1`.

The candidate predicate is:

`stat.S_ISREG(M) and L == 1`.

| Stable entry type | Original behavior | Candidate behavior |
|---|---|---|
| Regular file, L = 1 | Accept; add Z | Accept; add the same Z |
| Regular file, L greater than 1 | Reject | Reject |
| Symlink to a regular file | Following check may see a file, but the symlink check rejects | `S_ISREG` of lstat mode is false; reject |
| Dangling symlink | Reject | Reject |
| FIFO, socket, device or another nonregular file type | `is_file()` is false; reject | `S_ISREG` is false; reject |
| Symlink classified as a directory by the walk | Existing directory-alias check rejects | The same unchanged check rejects |

No extra byte read is needed to establish these type predicates. Empty, sparse and partially written regular files contribute their actual logical `st_size`, not a planned size, physical allocation or assumed zero.

The root/ancestor path checks and directory loop are identical. For every visited stable entry, accepted/rejected classification and its contribution to the sum are identical. Consequently, when enumeration succeeds over the same stable tree, the two implementations have the same acceptance result and exact logical-byte sum. The same first-lstat failures still propagate.

This proof does not claim equivalence for every possible transient I/O-failure trace. Removing redundant queries necessarily removes opportunities for a second or third query alone to fail. It also does not claim identical observations under concurrent mutation. The old implementation could mix an earlier `lstat` size/link count with later type observations; the candidate uses one metadata observation for those fields. Neither implementation provides an atomic snapshot of the whole tree, and neither excludes external mutation by itself.

`os.walk`'s original default error handling remains unchanged. In particular, a missing or non-directory root can yield zero visited files, and an enumeration failure can be ignored by the original walk. This patch does not strengthen root admission or establish that every possible tree is completely enumerable. Production callers' existing root/owner constraints remain necessary. Two fixture cases record the original missing-root and regular-root behavior explicitly so the optimization does not silently alter it.

## Bounded differential fixture

The entry is `qualification/retained_stat_fixture.py`. Its exact five-source closure is pinned in `SOURCE_MANIFEST.json`:

- `original/runtime_measure.py`
- `candidate/runtime_measure.py`
- `reference/bindings.py`
- `reference/runtime_owner.py`
- `qualification/retained_stat_fixture.py`

The fixture compiles only these already pinned bytes into fresh module names and writes no source pycache. It requires a fresh Linux interpreter and does not replace preloaded `bindings` or `runtime_owner` modules. It calls only the original and candidate `retained()` functions: there is no `runtime_owner.configure()`, `snapshot()`, Reader, native kernel, model or formal payload access.

The fixed roster has sixteen cases:

| Case | Expected original/candidate result |
|---|---|
| Empty directory | Accept, 0 bytes |
| Zero-length regular file | Accept, 0 bytes |
| Nested regular files | Accept, 4,105 bytes |
| Retained partial prefix of a declared larger fixture payload | Accept, actual 7 bytes |
| Sparse regular file | Accept, logical 65,536 bytes |
| 64 regular files | Accept, 512 bytes |
| Symlink to a regular file | Reject |
| Dangling file symlink | Reject |
| Directory symlink | Reject |
| Symlink root | Reject |
| Symlink ancestor | Reject |
| Two internal hard links | Reject |
| Hard link to an external fixture anchor | Reject |
| FIFO child | Reject without opening it |
| Missing root | Preserve original zero-visit behavior only |
| Regular-file root | Preserve original zero-visit behavior only |

The partial-prefix case is newly generated artificial metadata, not a reconstructed missing historical output. Its planned size is recorded as 16,384 bytes while its actual retained file is seven bytes. No scientific status is inferred from this file being partial.

Each original/candidate pair observes the same completed fixture tree. Order alternates across cases to avoid always giving one implementation the second position. This is a bounded correctness fixture, not a production speedup benchmark.

During every scan, `builtins.open`, `io.open` and `os.open` are temporarily replaced with a rejecting guard. An attempted payload open, including a FIFO open, becomes an unexpected qualification failure and cannot be mistaken for the expected invalid-file refusal. The original open functions are always restored before reporting errors. Directory enumeration still uses `os.walk`; metadata queries still reach the real filesystem.

The fixture counts Python `os.stat`/`os.lstat` calls while forwarding them to the real functions. For every accepted case with file entries, the candidate must make exactly one nonfollowing metadata query per file and no following query. Both versions' complete counts are retained. These are Python-call observations, not a count of all kernel metadata operations: `os.walk`/`scandir` may perform additional work.

Before and after all cases, an lstat-only inventory records every fixture node's device, inode, type/mode, link count, logical size, mtime, ctime and symlink target. These inventories must match. It neither reads a FIFO nor follows a fixture symlink. Atime is deliberately excluded because enumeration itself can update access times.

## Exact entry and output contract

After root review, use a fresh process:

```text
python3 -I -S -B /ABS/BUNDLE/qualification/retained_stat_fixture.py
  --output /ABS/NEW_OUTPUT
  --manifest-sha256 ACTUAL_SOURCE_MANIFEST_SHA256
```

The line breaks above describe one argv vector. For a portable code backend, load the qualification source as a module at its actual bundle path and call `execute('/ABS/NEW_OUTPUT', actual_manifest_sha256)` in a fresh interpreter. `SOURCE_MANIFEST.json` is read from the bundle root. No original h owner qualification is claimed by this portable execution. Root may use Colab CPU for it.

The output parent must already exist. The output directory is create-only and must not exist. The roster has 16 cases and at most 32 function invocations, with a 120-second internal limit and no automatic retry. Root should impose an independent external process timeout. Unsupported symlink, hard-link or FIFO operations are failures with retained evidence; they are not counted as skipped successes.

Keep these ordinary evidence files:

- `BEGIN.json`
- `FIXTURE_NODES_BEFORE.json`
- `FIXTURE_NODES_AFTER.json`
- `DIFFERENTIAL_CASES.json`
- `RESULT.json`, or `FAILURE.json` from the actual failed run

The original fixture nodes remain under `fixtures/`. **Artifact collection must not recursively open every node there:** that directory intentionally contains a FIFO, symlinks and hard links. Collect the named ordinary JSON evidence files, the frozen sources and their manifest. Preserve the fixture directory on its execution host. The inventories retain the special-node identities; they are not replacement runtime-owner receipts.

Every actual accepted/refused outcome and metadata-call observation is retained. Unexpected errors preserve their observations and traceback. Failure receipts include observed wall duration and controller CPU up to the failure-record write. The whole successful wall/CPU sample includes setup, both implementations, inventories, source verification and ordinary evidence retention. Process CPU is not whole-cgroup CPU. Whole-cgroup CPU, physical write bytes and RSS remain null when unavailable. Startup, final result/failure write and exit require the original external backend receipts.

## What this slice can and cannot close

After successful actual execution and evidence review, this slice can qualify stable-tree accepted/refused equivalence for the fixed adversarial roster, exact logical sizes for its valid trees, absence of payload opens during those scans, and the observed reduction in per-file metadata calls.

It does not close whole-study runtime qualification, the 1,200-second formal budget, concurrent mutation or crash semantics, complete filesystem enumeration under arbitrary I/O errors, physical-write accounting, cached retention, scientific usefulness, adoption or RSI. Repeated full-tree scans retain their original asymptotic growth; only constant per-file query work is reduced.

## Static checks already performed

Five Python sources were AST-parsed without importing project modules. The original runtime-measure digest was checked. A deep AST comparison restored the old `retained()` node and removed the new `stat` import, then confirmed the remainder was identical. The minimal patch and all source pins were generated from those actual files. `STATIC_REVIEW.json` records these checks and explicitly states that qualification has not been executed.
