"""Materialize pinned inputs from two local Git histories and replay all reference arms."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
PIN = "f61d2a5ba0aae7be88e6efdd8949d95c5470fc7aeee160122ff94620ef071cf8"


def check(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def manifest():
    p = HERE/"inputs.json"
    check(sha(p) == PIN, "pin changed")
    return json.loads(p.read_bytes())


def write(path, result):
    with path.open("x") as f:
        json.dump(result, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")


def extract(repo, commit, folder, dest, hashes):
    dest.mkdir()
    for name, digest in hashes.items():
        rel = "compact_results/test.json" if name == "test.json" else name
        raw = subprocess.check_output(["git", "-C", str(repo), "--no-replace-objects",
                                       "show", f"{commit}:{folder}/{rel}"])
        check(sha256(raw).hexdigest() == digest, name)
        (dest/name).write_bytes(raw)


def prepare(hepta, tau, root):
    spec = manifest()
    root.mkdir()
    extract(hepta, spec["peer"], spec["folder"], root/"pinned", spec["pinned"])
    cfg = json.loads((root/"pinned"/"sources.json").read_bytes())
    check({o["name"] for o in cfg["objects"]} == set(spec["taudata"]), "source coverage")
    extract(tau, cfg["revision"], cfg["folder"], root/"taudata", spec["taudata"])


def verified(root):
    spec = manifest()
    for name in ("pinned", "taudata"):
        folder = root/name
        check(not folder.is_symlink() and {f.name for f in folder.iterdir()} == set(spec[name]),
              name+" contents (run with -B)")
        for f, digest in spec[name].items():
            check(not (folder/f).is_symlink() and sha(folder/f) == digest, f)
    sys.path.insert(0, str(root/"pinned"))
    import numpy as np
    from threadpoolctl import threadpool_info
    threads = threadpool_info()
    check(threads and all(t["num_threads"] == 1 for t in threads), "use one BLAS thread")
    from evaluate_compact import locked
    return locked()


def replay(root):
    reference = verified(root)
    from evaluate_compact import tested
    from optimizers import train
    from prefix import DOMAINS
    import numpy as np
    data, weights = root/"taudata", root/"rebuilt"
    train(data, weights, root/"record.json")
    actual = json.loads((root/"record.json").read_bytes())
    check(actual == reference, "training mismatch")
    published = json.loads((root/"pinned"/"test.json").read_bytes())
    report = {"inputs": PIN, "numpy": np.__version__, "record": sha(root/"record.json"),
              "bitwise_reference_json": sha(root/"record.json") == sha(root/"pinned"/"optimizers_lock.json")}
    for dom in DOMAINS:
        row = actual[dom]
        metrics = tested(data, weights, dom, row)
        check(metrics == published[dom], dom+" reference scores")
        report[dom] = {"arrays_matched": len(row["digest"]), "prior": row["prior_rows"],
                       "training": row["total_rows"], "verified": metrics}
    write(root/"replication.json", report)


if __name__ == "__main__":
    hepta_repo, tau_repo, out = map(lambda s: Path(s).resolve(), sys.argv[1:])
    prepare(hepta_repo, tau_repo, out)
    replay(out)
