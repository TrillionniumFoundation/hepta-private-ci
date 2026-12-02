# Exact native evidence for actual Agentd Cell-owner consumption

Source candidate: `976a066054d7ced46319d8a3d60373b250a46859`; frozen tested commit: `84f3e4eba54ebab638a38d994242aa46b95adbf6`.
This artifact-only stage changes no Rust code. It preserves failed and successful gates together.
The implementation/design boundary is in `DESIGN.md`; source-stage qualification is in `INDEX.md`.

## Results

| Original gate | Result |
| --- | --- |
| Focused real-run lifecycle | 1 passed; 4.598 s; no retry; command including compilation 39.973 s |
| Full default Agentd package | 280 passed; 6 existing skips; 0 flaky; nextest 89.501 s; command 92.096 s |
| Source identity | 10,884 tracked inputs individually matched Git blobs and unchanged during both gates |
| Same-source CLI and code-mode host | Explicit build succeeded; both binary SHA-256 checked before each gate |
| Bazel dependency maintenance | Original `just bazel-lock-update` passed; MODULE lock unchanged |
| Bazel unit target | Original query resolved both required binary runfile mappings; no local Bazel test run |
| Final lint/format | Scoped fix, base-scoped fmt and diff check passed; exact final diff retained; no later tests |

The default skipped cases are two qualification-only cognitive-write tests, loopback and external-provider
smokes, an explicit history/concurrent-training profile, and a subprocess entrypoint invoked by its parent.
No skip or timeout configuration was changed. Rust and Cargo were queried in `codex-rs`: both 1.96.0.

## Preserved failures and observations

Earlier official Bazel download attempts and the missing sparse patch setup are retained.
`focused-1` could not compile because committed module documentation was absent from the sparse checkout;
zero behavior tests started. The complete source scope was then materialized and checked by Git blob.
`focused-2` exposed an early closed host. Diagnostic-only `focused-3` retained the failure and recorded
`RegistryOpen("StateLocked")`: the test fixture still owned the prompt journal that real run must open.
The fix only drops the unused fixture state before run; production locks and all lifecycle assertions remain.
An uncertain remote launch was reconciled using the absent job directory, absent exclusive script marker,
and absent system/user units. Original controller responses and the single recovery request are retained.
These are actual preparation/fixture failures, not claimed preexisting production-vulnerability baselines.

## Integrity and replay

Archive bytes: 11679823; SHA-256: `cce77e04711b18b29ad681dd44aa78205a22972459af71584aa4cf829a6263bf`.
There are 24 independent valid gzip containers, each below the 500 KiB blob cap.
`PARTS.tsv` records both container and decoded-chunk sizes/hashes; decode in order before concatenation.
`MANIFEST.tsv.gz` preserves each original member's path, size/hash; inspect it with `gzip -dc MANIFEST.tsv.gz`.
The inner archive SHA above, all original members and all plain validation scripts are unchanged.
The first CI run treated two headerless stream fragments as text; its exact failed log is in `ci-followup/`.
No spelling rule, file exclusion, word list, native source or test gate was changed.

```python
import csv, gzip, hashlib, json
from pathlib import Path
root = Path(".")
chunks = []
for part in csv.DictReader((root / "PARTS.tsv").open(), delimiter="\t"):
    container = (root / part["path"]).read_bytes()
    assert len(container) == int(part["bytes"]) and hashlib.sha256(container).hexdigest() == part["sha256"]
    chunk = gzip.decompress(container)
    assert len(chunk) == int(part["inner_bytes"]) and hashlib.sha256(chunk).hexdigest() == part["inner_sha256"]
    chunks.append(chunk)
data = b"".join(chunks)
assert hashlib.sha256(data).hexdigest() == json.loads((root / "ARCHIVE.json").read_text())["archive_sha256"]
with Path("raw_evidence.tar.gz").open("xb") as output:
    output.write(data)
```
All executed native/source/diagnostic/fix scripts are also plain text, including the earlier input-scope runner.
The scripts preserve their original expected commits and fail closed on a different tree or reused output.
The original six-file formatter/Clippy diff is retained in `finish-1/source_diff.patch.gz`.
Two unrelated automatic edits were restored to exact tested bytes, with no native rerun;
`scope-restoration.json` and `scope_final_diff.patch.gz` record the final four formatting-only files.

This validates local embedded-host observation of an already admitted real owner, not a standalone CLI
loader, real trajectory/training writer, Neuron V2 bridge, distributed proof, signature, or reward grant.
The query queue bounds count only; witness duration and returned bytes have no added bound.
Readiness and witness checks are separate observation points, and the test does not launch a second generation.
