# Exact Chain candidate: original CI failures retained

Candidate: `1380c06d25f35f1fe6e6d7ceda4b13ecfe378cfd`; tree: `ee246e35de896f8388b55ed13d26228fdbab5430`. The source/host before-and-after records remain part of the original artifacts. This is a read-only evidence package. It does not change, rerun or qualify the candidate.

## Original executions

| Execution | Actual outcome | Original artifact |
| --- | --- | --- |
| Required baseline quality, job 141455275456 | Main and fuzz dependency graphs each have one error: `RUSTSEC-2026-0620` for `curve25519-dalek 5.0.0`. Cargo fetch and advisory database fetch completed. No policy ignore was added. | [15324744137](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46297687552/artifacts/15324744137), 672,988 bytes; SHA256 `fa2a0ab7b76bf726effd90db257b78b1b56d01eba55c9998b1c83280d889e528` |
| Prospective quality, job 141455275511 | Job log independently records the same dependency-policy refusal. Its complete log is retained; this package does not claim to have downloaded the prospective quality artifact. | Full log under `job-logs/` inside this archive |
| ARM64 cost, job 141455275484 | Original release build and format check succeed; five exact named native tests execute and return zero. The separate business validator still rejects `CONFIRMATION_TARGET`. | [15325346603](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46297687552/artifacts/15325346603), 10,029,901 bytes; SHA256 `933c88a50ac46c337ff8312b5395b11d1d43fb7018f44d6d3554ae8f4f603361` |
| x64 W1 head service, job 141455276115 | Original case returns zero but fails `CONFIRMATION_TARGET`; fresh-challenge case returns 101 and fails `FRESH_NATIVE_TEST_FAILED`. Host-controller exit is 1 with no host-qualification errors. | [15324917399](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46297687551/artifacts/15324917399), 6,602,866 bytes; SHA256 `6f1dce3666a4a9a63d0dbe414161cd8f3d93c3a825ff6a962ae9138c0fc0ffeb` |

The ARM64 original four-second business offer confirms one transaction without pressure at 1.884389148s and zero with 16 pressure client threads. The original fixed parent remains 0.25 CPU, 2GiB memory, zero swap and 256 PIDs. Seven submit acknowledgments and six history responses succeed under pressure; the independent client accepts the first five pages and the sixth returns `PUBLIC_REQUEST_DEADLINE`. Acknowledgments and libtest exit codes are not business confirmation.

The original `overlap_demonstrated=false` field uses a returned confirmation interval. A separate retained observation over business start to the original window end counts 487 known overlapping caller intervals and grants no confirmation credit. These definitions are not interchangeable; neither field proves independent operators, receiver dispatch coverage or a saturated WAN.

[PAGE_COST_READBACK.json](PAGE_COST_READBACK.json) retains all thirteen page summaries from the exact raw report, with nulls preserved. The baseline second page has 37.754ms caller CPU, 31.406ms W1 CPU, 29.481ms of Host checkpoint CPU nested within W1, and 0.094ms root-commitment CPU. The corresponding pressure page has 404.065ms replay wall time. Nested CPU intervals must not be summed. These are within-run observations, not a paired before/after speed qualification.

The upstream [dalek issue 934](https://github.com/dalek-cryptography/curve25519-dalek/issues/934) identifies the AVX-512 arithmetic conditions and confirms release 5.1.0. The original RustSec database is retained at commit `ea5dfbd1213db9152043a034f2838f9cbf7a2585`. Its finding does not prove that the ARM64 run executed that backend or that signatures can be forged. The Hepta cargo-deny jobs have separate missing-log limitations; this Chain error is not asserted to explain those jobs.

## Complete retained data and explicit exclusions

The combined archive contains **238 logical members / 97,093,800 bytes**: every non-executable member of the three downloaded ZIPs, all four complete job logs, original artifact metadata, initial readback, the packaging program, and an explicit list of two excluded compiled executables. Reports, raw measured samples, SQLite files, diagnostics, retained advisory database, source/host records and build logs are not selectively removed.

Only these two compiled executables are excluded from this small repository archive; their full hashes, byte lengths and original ZIP identities are retained:

- ARM64 `from-zero-native/public_v3_from_zero`.
- x64 `fresh-service/public_v3_from_zero`.

This does not claim to embed the complete original ZIP bytes. The original ZIPs were downloaded and independently matched against the official upload SHA256 values before packaging. No source-only projection is substituted for the actual CI executables.

The original repository blob-size policy is unchanged. Eight ordered parts reconstruct the 3,429,484-byte `EVIDENCE.tar.xz`, SHA256 `8aa39d179d38067b5f0504e4a991df4f852c73e86d84f9bb05a4a13334a53b93`. [MANIFEST.json](MANIFEST.json) records each part and every uncompressed member by path, size, SHA256 and Git blob. Every member was read back and checked after packaging.

To reconstruct and verify without executing any experiment:

```python
import hashlib
import json
from pathlib import Path

root = Path('.')
manifest = json.loads((root / 'MANIFEST.json').read_text())
chunks = []
for part in manifest['parts']:
    data = (root / part['path']).read_bytes()
    assert len(data) == part['bytes']
    assert hashlib.sha256(data).hexdigest() == part['sha256']
    chunks.append(data)
archive = b''.join(chunks)
assert len(archive) == manifest['archive']['bytes']
assert hashlib.sha256(archive).hexdigest() == manifest['archive']['sha256']
(root / 'EVIDENCE.tar.xz').write_bytes(archive)
```

The later source fixes and any new native outcome must have their own identities and records. This archive preserves the original failures.

## Retained storage and the current reconstruction entry

The eight original parts are retained in Git commit
`910f36b4c1661f21cc1d2f0d8d4a77c921cb016f`. The original `MANIFEST.json`, all
238 member identities, the original failure observations and the two explicit
compiled-executable exclusions above remain unchanged. `retained_git.json` pins
the original manifest and each part to its exact tree path and Git blob. Moving
these generated CI evidence parts out of the current source tree does not change
their bytes or qualify the original executions.

From the repository root, reconstruct the original archive to a new file outside
the checkout:

```sh
python3 qualification/decentralized-learning-audit-20261129/followup-ci/chain1037-ci/rebuild_evidence.py \
  --output /absolute/path/outside-checkout/EVIDENCE.tar.xz
```

The entry reads any existing local part first. Only a missing part may be read
from the pinned local Git commit; an existing corrupt part, a dangling symlink or
a permission error is refused. It verifies every original part's length, SHA256
and Git blob, then checks the ordered complete archive before exclusively creating
the output. An existing output is preserved. The entry does not extract or execute
the reconstructed contents and never fetches Git objects or moves refs.

A source ZIP or shallow checkout may not contain the pinned commit. Supply a
complete local repository explicitly:

```sh
python3 qualification/decentralized-learning-audit-20261129/followup-ci/chain1037-ci/rebuild_evidence.py \
  --source-repository /absolute/path/to/complete-local-repository \
  --output /absolute/path/outside-checkout/EVIDENCE.tar.xz
```

Alternatively, provide a directory containing all eight original part files:

```sh
python3 qualification/decentralized-learning-audit-20261129/followup-ci/chain1037-ci/rebuild_evidence.py \
  --parts-dir /absolute/path/to/original-eight-parts \
  --output /absolute/path/outside-checkout/EVIDENCE.tar.xz
```

The explicit-parts route requires no Git history or retained-reader helper.
Absent or incorrect bytes remain an error. The earlier inline reconstruction is
preserved as the original procedure for a directory containing those original
parts; this entry provides the supported reconstruction path after their storage
move. No experiment, source repair or regenerated evidence replaces an original
member.
