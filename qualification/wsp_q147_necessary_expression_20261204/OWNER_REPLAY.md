# Existing-input verification and provenance

## Portable check

Run `python3 verify_bundle.py --self-test` from this qualification directory. It requires only Python 3, the two archives and the top-level manifest. It does not extract or execute archived source. The exact owner verification source is preserved byte-for-byte inside `q147_evidence.tar.gz` under `recovery/source/verify_exact.py`.

The owner-side source uses assertions and was actually executed without optimization. Do not run it with `python -O`. The portable checker uses explicit checks and rejects optimized invocation. The original frozen owner source was not edited after its protocol seal just to add that guard.

## Existing private inputs

| Purpose | Existing ROG location |
|---|---|
| Retained 64-schedule inputs and native policy responses | `/home/qian-qi/work/wsp-fit53-new-schedules-20261204-v1` |
| Original diagnostic, full hidden export, native source/build and first failed solve | `/home/qian-qi/work/wsp-fit53-q147-feasibility-20261204-v1` |
| Resource-failure supplement, sparse matrices, dual proposals and exact checks | `/home/qian-qi/work/wsp-fit53-q147-resource-recovery-20261204-v1` |
| Compact evidence package | `/home/qian-qi/work/wsp-fit53-q147-proof-package-20261204-v1` |

`OWNER_INPUT_MANIFEST.json` inside the proof archive pins the original/recovery files by absolute path, byte size and SHA-256. Full inputs stay in these private locations. The prior 64-schedule raw input boundary and manifest are recorded by pinned PR8020.

The original protocol SHA is `1b969f1c65247dc6742ca9182c71d56205809bc7997d169982233163cd5f2089`; resource-failure supplement SHA is `6c2fc58273e975b936ced2b2740e025a7180d979e0066a862856ded4d352ba0d`. The original trained-row compressed bytes remain `5e6bf98e0a1a38c22a78d290b08841312efa59c84481a6cca58e8a5ba92bd46e`. No trained primal was rerun in the supplement.

## Recheck private bytes without a model or solve

The following read-only command hashes every owner file in the archived manifest. It requires access to the ROG paths and the archive; it performs no new scientific execution.

```bash
python3 - <<'PY'
import hashlib, json, pathlib, tarfile
with tarfile.open('q147_evidence.tar.gz') as archive:
    files = json.load(archive.extractfile('OWNER_INPUT_MANIFEST.json'))['files']
for pin in files:
    raw = pathlib.Path(pin['path']).read_bytes()
    if len(raw) != pin['bytes'] or hashlib.sha256(raw).hexdigest() != pin['sha256']:
        raise SystemExit('owner input mismatch: ' + pin['path'])
print('PASS', len(files), 'owner files; no native or solver calls')
PY
```

The originally executed full private-input exact-check commands were:

```bash
python3 verify_exact.py --protocol SUPPLEMENT_PROTOCOL.json --sha256 6c2fc58273e975b936ced2b2740e025a7180d979e0066a862856ded4d352ba0d --case compiled_b
python3 verify_exact.py --protocol SUPPLEMENT_PROTOCOL.json --sha256 6c2fc58273e975b936ced2b2740e025a7180d979e0066a862856ded4d352ba0d --case trained_b
```

They read the full private hidden matrix and trained Q anchor, reconstruct all original rational rows, independently rederive the selected necessary-row semantics and save exact certificates. They use exclusive output creation and will refuse to overwrite the existing `EXACT_VERIFICATION.json` files. Use the portable checker to verify the retained certificate again; do not delete an existing result or rerun a solve merely to obtain another success receipt. Reconstructing the full native/probability graph is a distinct owner reproduction requiring the pinned private inputs and frozen source, not a claim made by portable hash verification.

## Authoritative job identities

| Operation | ROG durable job |
|---|---|
| Successful native exporter build | `1a2433b2600-e37d-bc9c` |
| Original hidden export + first trained solver failure | `1a2433c393c-e37d-bcb3` |
| Supplement reconstruction and seal | `1a24349225f-e37d-bdd2` |
| Compiled B original remaining primal/dual quota | `1a2434a1d01-e37d-bdf0` |
| Trained B authorized one-dual resource supplement | `1a2434ac309-e37d-bdff` |
| Compiled B private-input exact check | `1a2434abde8-e37d-bdfc` |
| Trained B private-input exact check | `1a2434bdc65-e37d-be1a` |
| Existing-evidence packaging, no scientific execution | `1a24354a7d9-e37d-befe` |

Primary receipts, protocol-bound commands, setup failures and native request/response hashes are preserved in the archive. The first failed scientific run remains `FAILED_OR_UNKNOWN`; later proofs are separate records and do not retroactively turn that failed run into a completed one.
