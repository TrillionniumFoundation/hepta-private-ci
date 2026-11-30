# Published input-integrity evidence

This directory publishes the seven original lightweight files from an actual input-only run on 2026-11-30. Their bytes are unchanged. `MANIFEST.json` describes the complete original run, including public source datasets and `UCI_FINAL_ROWS.json`; those five larger files are intentionally not committed. The additional publication note is outside that original manifest.

## Observed result

Official UCI `optdigits.tes` contains 1,797 rows and equals the already used scikit-learn 1.8.0 pixels, labels and ordering exactly. The official `optdigits.tra` partition contains 3,823 rows. The frozen rules found zero pixel duplicates across the two partitions, zero internal training-partition duplicates, and zero label conflicts. Therefore all 3,823 rows form the reserved final pool, in original source order.

Class counts for labels 0 through 9 are 376, 389, 380, 389, 387, 376, 377, 387, 380 and 382. This leaves 1,921 old-class rows (0–4) and 1,902 new-class rows (5–9). No model was opened and no predictions were computed. This evidence establishes input integrity and exact image disjointness only; it reports no model accuracy, capability retention, training speed or proof-of-useful-work result.

UCI calls this file its original training partition. It is used solely as a new final evaluation pool in this experiment. UCI's source description assigns 30 writers to that partition and 13 different writers to its original test partition. Per-row writer identities are absent from these files, so this is source-provided partition metadata, not an independent identity attestation.

## Execution

The accepted process invoked `/usr/bin/python3 -B -` with a bootstrap on standard input. The bootstrap created `/tmp/digits-uci-final-d965`, wrote `freeze_inputs.py`, and executed that exact file with `runpy.run_path`. The desktop host's durable process identifier was `1a22e9aa852-4d5a-1f2`; its stable operation key was `hepta-digits-uci-input-freeze-d965-20261130-desktop-v1`. The accepted process used a 180-second timeout, 256 MiB memory limit and 50% CPU quota. The process succeeded with exit code 0, complete durable output and no stderr. The measured program wall time, including downloads, was 7.084775452967733 seconds. This is not CPU time and excludes launcher acknowledgement time.

A preceding launch request with the nonabsolute executable spelling `python3` was rejected as INVALID_ARGUMENT before accepting a job. The corrected absolute path used the same operation key. There was one accepted input-freeze job.

The source plan was written at 2026-11-30T22:37:26.145917+00:00 before downloads. Input integrity completed at 2026-11-30T22:37:33.230657+00:00. Future evaluation must select a candidate using the previously fixed development procedure before opening this pool for scoring. If no candidate passes the development gate, it must remain unscored.

## Reproduce inputs without scoring a model

Run this from the repository root with Python 3 and HTTPS access to UCI and raw.githubusercontent.com. It creates a fresh directory so the original evidence is never overwritten. Download metadata and timestamps vary across runs. The source files, exclusions and final row bytes are compared with the original manifest.

```sh
python3 - <<'PY'
from pathlib import Path
import hashlib, json, shutil, subprocess, sys, tempfile
package = Path("qualification/digits-uci-input-freeze-20261130")
output = Path(tempfile.mkdtemp(prefix="hepta-digits-uci-replay-"))
shutil.copyfile(package / "freeze_inputs.py", output / "freeze_inputs.py")
subprocess.run([sys.executable, "-B", str(output / "freeze_inputs.py")], check=True)
manifest = json.loads((package / "MANIFEST.json").read_text())["files"]
names = ["freeze_inputs.py", "optdigits.tra", "optdigits.tes",
         "optdigits.names", "digits.csv.gz", "EXCLUSIONS.json",
         "UCI_FINAL_ROWS.json"]
for name in names:
    data = (output / name).read_bytes()
    expected = manifest[name]
    if len(data) != expected["bytes"] or hashlib.sha256(data).hexdigest() != expected["sha256"]:
        raise SystemExit("Reproduction mismatch: " + name)
print("Verified original source and final-pool bytes:", output)
PY
```

## Primary sources and attribution

- [UCI dataset and license](https://archive.ics.uci.edu/dataset/80/optical+recognition+of+handwritten+digits)
- [Original UCI description and class counts](https://archive.ics.uci.edu/ml/machine-learning-databases/optdigits/optdigits.names)
- [scikit-learn 1.8 load_digits documentation](https://scikit-learn.org/1.8/modules/generated/sklearn.datasets.load_digits.html)
- [Pinned scikit-learn 1.8.0 source data](https://raw.githubusercontent.com/scikit-learn/scikit-learn/1.8.0/sklearn/datasets/data/digits.csv.gz)

Alpaydin, E. and Kaynak, C. (1998), *Optical Recognition of Handwritten Digits*, UCI Machine Learning Repository, DOI [10.24432/C50P49](https://doi.org/10.24432/C50P49). The UCI page lists CC BY 4.0.
