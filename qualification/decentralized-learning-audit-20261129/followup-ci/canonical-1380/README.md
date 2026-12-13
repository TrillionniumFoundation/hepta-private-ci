# Chain #1037 original canonical gate: exact sparse source evidence

Head: `1380c06d25f35f1fe6e6d7ceda4b13ecfe378cfd`; tree: `ee246e35de896f8388b55ed13d26228fdbab5430`.

The original `bash scripts/ci/check_canonical_development_plan.sh` completed with exit 0 at 2026-11-29 19:21:21 UTC. The repository check passed; the original repository and reference suites passed 58 and 29 tests, respectively, with no skips. [FINAL_RECEIPT.json](FINAL_RECEIPT.json) records all six actual attempts, including five missing-input refusals. The original prepublication refusal and all restoration receipts are also retained in the archive.

The verified checkout contains 6,142 physical files out of 42,217 indexed files. The unmodified repository checker scans physical inputs. This is an exact committed-clean sparse projection, not a full-repository scan or a native/pressure qualification. Runtime implementation and activation remain false. All 40 published changed leaves matched the approved payload; every other restored input matched the original parent. No original checker, assertion, expected value or remote ref changed.

## Archive and independent verification

- Reassembled archive: `chain1037-canonical-followup-20261129.tar.gz`, 3,376,480 bytes.
- SHA256: `3a60973ac6714abcffe2066bbc59b4f17431ea57b113187da06f1a246ca4e077`.
- 123 file members, 19,209,314 uncompressed bytes; already Git-addressed source files are not duplicated.
- [ARCHIVE_MANIFEST.json](ARCHIVE_MANIFEST.json) identifies every member except itself by size and SHA256. Its SHA256 is `f15d6fa3f4e90deaab0dbb813b40b60a719bf0d2702a20a0e6bdf7b3e28a8041`.
- [ARCHIVE_RECEIPT.json](ARCHIVE_RECEIPT.json) records all eight part identities and the creator's verification.
- [ROOT_VERIFICATION.json](ROOT_VERIFICATION.json) records the separate verification of every member, every part, the reassembled archive, and 87 distinct original test success lines.

From this directory, reassemble and inspect the archive with:

```python
from pathlib import Path
import hashlib
import json
import tarfile

root = Path('.')
receipt = json.loads((root / 'ARCHIVE_RECEIPT.json').read_text())
chunks = []
for part in receipt['parts']:
    data = (root / part['name']).read_bytes()
    assert len(data) == part['bytes']
    assert hashlib.sha256(data).hexdigest() == part['sha256']
    chunks.append(data)
archive = b''.join(chunks)
assert len(archive) == receipt['archive_bytes']
assert hashlib.sha256(archive).hexdigest() == receipt['archive_sha256']
path = root / 'chain1037-canonical-followup-20261129.tar.gz'
path.write_bytes(archive)
with tarfile.open(path, 'r:gz') as bundle:
    manifest = json.loads(bundle.extractfile('MANIFEST.json').read())
    for item in manifest['members_excluding_this_manifest']:
        data = bundle.extractfile(item['path']).read()
        assert len(data) == item['bytes']
        assert hashlib.sha256(data).hexdigest() == item['sha256']
```

Read `records/SCOPE_AND_RESULT.md` and `records/FINAL_RECEIPT.json` inside the verified archive for the complete result and limits. The original successful log is `records/canonical-exact1380-attempt6.log`, SHA256 `69a75de49693da2898452695951e1dfec33630d967bb8785b0df75ca63be3179`.
