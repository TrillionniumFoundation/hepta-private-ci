# Reproduce the sealed DeepAFL study

`SEALED_DEEPAFL_STUDY.tar.gz` contains the complete, byte-preserved original directory under `deepafl-study/`. The original scripts remain inside this evidence archive. The readable README, theory, results, log, and original manifest are also exposed beside it. No sealed source, experiment record, failure, or selected checkpoint was rewritten during packaging.

Archive SHA-256:

```text
9ed5896e8a32faf1f75bf15afaf9f010e9456279f02b070f2a0313bc247e1691
```

Original `study.py` SHA-256:

```text
163cb091b9fac6ae7a121f16e941332fa1503d4a9e72a043d12f305744178cbc
```

The archive has 16 regular files and a compressed size of 651,910 bytes. Tar metadata and the gzip timestamp are normalized; the enclosed file bytes are unchanged. `MANIFEST.json` describes those original files, including Python paths available only after extraction. `PACKAGE_MANIFEST.json` describes the separate publication package and excludes itself.

## Environment

The recorded run used Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0, scikit-learn 1.8.0, and threadpoolctl 3.6.0. To create an isolated environment, run the following from the publication package directory. Dependency installation needs access to an appropriate Python package index; the numerical study itself uses sklearn's bundled digits dataset and needs no network.

```sh
PUBLISH_DIR="$PWD"
REPLAY_ROOT="$(mktemp -d /tmp/hepta-deepafl-replay.XXXXXX)"
python3.12 -m venv "$REPLAY_ROOT/venv"
"$REPLAY_ROOT/venv/bin/python" -m pip install numpy==2.3.5 scipy==1.17.0 scikit-learn==1.8.0 threadpoolctl==3.6.0
sha256sum -c SEALED_DEEPAFL_STUDY.tar.gz.sha256
tar -xzf SEALED_DEEPAFL_STUDY.tar.gz -C "$REPLAY_ROOT"
```

For an existing environment with these versions, set `REPLAY_PYTHON` to its Python executable instead of creating the virtual environment. Otherwise:

```sh
REPLAY_PYTHON="$REPLAY_ROOT/venv/bin/python"
cd "$REPLAY_ROOT/deepafl-study"
```

## Verify every enclosed original file

This reads the sealed manifest and does not modify the original extraction.

```sh
"$REPLAY_PYTHON" - <<'PY'
import hashlib
import json
from pathlib import Path

root = Path.cwd()
manifest = json.loads((root / "MANIFEST.json").read_text())
for entry in manifest["files"]:
    raw = (root / entry["path"]).read_bytes()
    assert len(raw) == entry["bytes"], entry["path"]
    assert hashlib.sha256(raw).hexdigest() == entry["sha256"], entry["path"]
print("All", len(manifest["files"]), "original file hashes match")
PY
```

## Cold-load the original models

The verifier writes a `verification.json`, so copy the results first. This leaves the extracted original history unchanged.

```sh
cp -R results "$REPLAY_ROOT/cold-verification-results"
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 "$REPLAY_PYTHON" verify_artifacts.py --output "$REPLAY_ROOT/cold-verification-results"
```

The verifier checks the source hash, linked result hashes, complete disjoint data split, selected checkpoint identities, and reconstructed scores. It verifies internal consistency of this sealed record; it is not an external timestamp service or a new held-out evaluation.

## Rerun into a new directory

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 "$REPLAY_PYTHON" study.py --output "$REPLAY_ROOT/rerun-results"
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 "$REPLAY_PYTHON" verify_artifacts.py --output "$REPLAY_ROOT/rerun-results"
```

The original test scores and all unsuccessful/capped candidates remain in the sealed archive. A rerun produces new timings, selection-record hashes, and potentially platform-dependent floating-point differences. It must not replace the original package. Different timings or archive/checkpoint container bytes are not by themselves evidence of changed model predictions; inspect the recorded predictions, numerical residuals, selected configurations, and convergence statuses.

This is one fixed digits split and two model seeds. It has no pretrained backbone, real agent trajectories, network deployment, HIA runtime, or Chain acceptance. It does not establish equivalent-quality acceleration or universal BP replacement.
