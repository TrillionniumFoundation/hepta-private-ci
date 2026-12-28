"""Rebuild public baseline, pair reports and candidate states in a new directory."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
COMMIT = "878b8f9bbdd03b642ff9745283126232fa83210e"
BUNDLE = "3eca8a230656522c3b6509fbf736968d8ab98b3b60a6e7e140938868de428e34"
PARTS = ("evaluation_a", "evaluation_b", "consumer")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def run(root, work):
    work.mkdir(mode=0o700, parents=True, exist_ok=False)
    os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                      PYTHONDONTWRITEBYTECODE="1", GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True)
    check(revision.strip() == COMMIT, "checkout")
    check(not subprocess.check_output(["git", "status", "--porcelain"], cwd=root), "dirty checkout")
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=root, check=True)
    module = root / "formal/pon-nakamoto-v1/experiments"
    script = module / "model_loop.py"
    check(sha256(script.read_bytes()).hexdigest() == "fba34eb07aa49a89d22c7397bcf166d128b2b2f6804798a5be3b5e724b74ab2c", "model loop")
    baseline, out = work / "baseline", work / "models"
    basecmd = [sys.executable, "-B", str(script), "--source", COMMIT]
    with (work / "baseline.log").open("xb") as log:
        subprocess.run(basecmd + ["--mode", "run", "--out", baseline], check=True, cwd=module, stdout=log)
    check(read(baseline / "report.json")["evaluation_bundle"] == BUNDLE, "native bundle")
    labels = read(HERE / "labels.json")
    for part in PARTS:
        tasks = baseline / (part + ".json")
        check([row["label"] for row in read(tasks)] == labels[part], "ordered labels")
        target = work / (part + ".json")
        subprocess.run(basecmd + ["--mode", "evaluate", "--tasks", tasks, "--model", baseline / "model.json",
                       "--evaluation-bundle", baseline / "evaluation-bundle.json", "--bundle-hash", BUNDLE,
                       "--partition", part, "--calibration", baseline / "calibration.json", "--out", target,
                       "--paired-rows"], check=True, cwd=module)
        check(Path(str(target) + ".paired.json").read_bytes() == (HERE / target.name).read_bytes(), "paired data")

    program = [sys.executable, "-IB", str(HERE / "operator61.py")]
    subprocess.run(program + ["fit", root, baseline, out], cwd=work, check=True)
    pin = sha256((out / "predictions.json").read_bytes()).hexdigest()
    for action in ("replay", "score"):
        subprocess.run(program + [action, root, baseline, out, "--pin", pin], cwd=work, check=True)
    old = read(HERE / "predictions.json")
    new = read(out / "predictions.json")
    for k in ("order", "source", "primary", "training_sizes", "file_counts"):
        check(new[k] == old[k], k)
    check(set(new["curves"]) == set(old["curves"]), "arms")
    for name, rows in new["curves"].items():
        for after, before in zip(rows, old["curves"][name], strict=True):
            for key in ("generation", "n", "prediction"):
                check(after[key] == before[key], "labels")
    check(read(out / "scores.json")["paired_final"] == read(HERE / "scores.json")["paired_final"], "pairing")
    check(not subprocess.check_output(["git", "status", "--porcelain"], cwd=root), "source modified")
    print("Reproduced native paired rows and all twelve prediction lists.")
    print("Byte-identical predictions file:", pin == sha256((HERE / "predictions.json").read_bytes()).hexdigest())


if __name__ == "__main__":
    check(len(sys.argv) == 3, "python3 -IB reproduce.py CLEAN_CHECKOUT NEW_OUTPUT")
    run(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]).resolve())
