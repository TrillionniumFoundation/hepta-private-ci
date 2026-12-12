# Dev Memory owner RPC: original lock qualification evidence

The original dependency preparation succeeded. All seven original commands
completed with exit 0, including `just bazel-lock-update`,
`just bazel-lock-check`, and the actual new binary query.

The generated MODULE lock is byte-identical to the original Git blob
`14aa1e84d3f064cbfbec69b528b725740fe21b8c`. No replacement lock or
hand-edited dependency resolution is introduced by this evidence stage.

## Exact historical execution

- Qualification commit: `d7d93a4ea8d5cb405f215856e139cf11f1d1483e`.
- Product: `9e0ccd802e425e369934ac583b84117850eb8002`.
- Tree: `6deb4ba7a5f0326f93de221c52fb9a5135ca2224`.
- Original run: [46677692318](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46677692318).
- Original job: `142750022470`; artifact: `15505085622`.
- Original ZIP: 802,837 bytes, SHA256
  `c2a8deff446d5a8d96c624bd92c0d8a80c67e5423a9c7f2e45b92819cd4be4ef`.

`ORIGINAL.zip` preserves the complete original artifact without repacking.
Its one exact path is the only new blob-size exception.

## Actual independent readback

The pure reader completed as Mac job `1a232382a37-50d7-369`, exit 0.
It checked all 274 unique archive members, all 273 manifest entries, and
247 selected original source files against the actual fixed Git tree.
It also checked the exact seven command intents, completed results, original
logs, unchanged lock, empty source diff, and empty final source status.

The selected Git metadata came from the complete 12,729-entry tree response
with `truncated=false`. The complete selected metadata and 247-row comparison
table are preserved in lossless containers. The full repository tree itself
is reproducible from its fixed tree SHA; this directory does not claim to
store another complete 12,729-row response.

The exact original reader is `read_original.py`, Git blob
`22d0188bb8be808e802cfa1577141eced0d3196a`. It verifies the fixed original
ZIP before inspecting anything inside. Archived code is data and is never
imported or executed. No native test, model, or dependency generator was
rerun during readback.

## Historical containers

`CONTAINERS.json` binds each gzip container to both its compressed identity
and the complete original length, SHA256, and Git blob. Standard-library
`gzip.compress` with zero mtime and `gzip.decompress` completed an exact
round trip for all six inputs as job `1a23255c464-50d7-3d3`, exit 0.
Whole compressed bytes were then independently transferred and hashed.

The original full job log, original jobs response, execution record, source
metadata, complete readback, and sanitized receiver receipt remain unchanged
inside those containers. Ephemeral signed download URLs and private host
control metadata are excluded from the public receiver receipt.

To check the lossless container and ZIP identities without executing archive
contents, run `python3 verify_containers.py .` from this directory.
That utility checks container identities only; the archived original
`READBACK.json.gz` carries the complete historical source/manifest result.

## Limits

This is dependency preparation, not native qualification of the service.
The later B physical fixture and its cross-UID parent were not in this
historical product and were not executed here. Ordinary Agentd gained no
Memory capability in this run, and no real user capture, training, teacher
correctness, or reward result follows from it.

Timing is original wrapper wall and waited-child CPU per command. Bazel
server work is not fully included, and these numbers are not total training
or proof-of-useful-work cost. Project formatting has not been claimed during
this evidence-only packaging; the original source-format command passed in
the archived job.
