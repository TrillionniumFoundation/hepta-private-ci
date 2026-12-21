# Restore the original NDU prospective stored directory

This delivery preserves the historical verifier's physical inputs before its
original entry point is used. Compressed members are retained verification inputs,
not disposable logs. Their original stored bytes are never regenerated here.

## Exact original membership

`retained_tree.json` pins all 107 original files, totaling
5,172,338 stored bytes, to the original ancestor
`5905aa676a60713b2691713513a2bc71f75b8e9b`. Every path, mode, Git blob, length and SHA-256
is retained. No original member is excluded. This source change retires
17 currently present compressed paths into that reachable history;
all other current original files remain byte-for-byte unchanged.

This guide and its pin are supplemental delivery metadata. They are not copied
into the original restored directory. The original README, manifests, verifier,
source, observations, rejected outcomes and owner-input records are unchanged.
Do not use the partial checkout as the original verifier's input root.

## Restore before using the original entry

Choose a new private destination from the repository root:

```sh
mkdir -p /absolute/private/history-root/qualification
python3 scripts/restore_retained_tree.py \
  --pin qualification/wsp_ndu_prospective_20261204/retained_tree.json \
  --output /absolute/private/history-root/qualification/wsp_ndu_prospective_20261204
```

All input identities are checked before the destination is created. The restorer
does not decompress or execute historical payloads. Consult the unchanged README
inside the restored directory for the original entry point and prerequisites;
resolve its relative paths from that original directory.

A complete local Git repository must contain the pinned commit, tree and blobs.
A shallow checkout must explicitly provide
`--source-repository /absolute/path/to/complete/local/repository`.
A source ZIP or host without Git must explicitly provide
`--stored-root /absolute/path/to/original-repository-relative-files`;
missing members must exist there under their full original repository-relative
paths. A current source ZIP alone cannot supply retired bytes. No implicit fetch
or network download is attempted.

Existing corrupt bytes, symlinks, nonregular files and identity mismatches are
rejected. Existing bad bytes never fall back to another source. An existing
destination is never overwritten. A later output I/O error may leave the newly
created partial destination, which must not be treated as completed restoration.

## Original boundaries preserved

The original verifier resolves its root from its own file. Its 105 listed files and the two explicit post-manifest exclusions, MANIFEST.json and PUBLICATION_REVIEW.json, are all restored. Both stored KNOWN_SCHEDULE13_UNION parts are retained in their original order and identities. The original scientific FAIL, omitted checkpoint inputs, and limits on historical novelty remain unchanged; restoration is not scientific validation.

Only stored-byte restoration is established by this delivery. It does not replace
the original verifier, alter its assertions, authenticate omitted private inputs,
turn a recorded failure into a pass, or grant production authority. Historical
SOURCE_RETENTION and related composition records keep their original bytes and
describe the retained source history, not a new physical-census claim about this
partial checkout.
