"""Build a separate Python-only candidate. No modification of the historical archive."""
from hashlib import sha256
import importlib.util
from pathlib import Path
import shutil
import subprocess
import sys

from prefix_oracle import check, digest, extract

HERE = Path(__file__).resolve().parent


def prepare(archive, root):
    old = root/"old"
    new = root/"candidate"
    extract(archive, old)
    shutil.copytree(old, new)
    for name in ("feature_reader.patch", "hotpath.patch"):
        subprocess.run(["patch", "-s", "--batch", "--fuzz=0", "-p1", "-i", str(HERE/name)],
                       cwd=new, check=True)
    shutil.copyfile(HERE/"incremental_cost.py", new/"source"/"incremental_cost.py")
    hashes = {}
    for item in sorted(new.rglob("*.py")):
        raw = item.read_bytes()
        compile(raw, str(item.relative_to(new)), "exec")
        path = item.relative_to(new)
        if path.parts[0]=="references":
            check(raw == (old/path).read_bytes(), "oracle drift")
        hashes[path.as_posix()] = sha256(raw).hexdigest()
    return old, new, hashes


def modules(old, new):
    sys.path.insert(0, str(new/"source"))
    import reference_loader
    import runtime_measure
    import incremental_cost
    import session_runtime
    import study_driver
    import study_terminal
    check(Path(incremental_cost.__file__).resolve().parent == new/"source", "other prefix")
    refs = reference_loader.load_references(new/"references")
    spec = importlib.util.spec_from_file_location(
        "original_runtime_measure", old/"source"/"runtime_measure.py")
    original = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(original)
    return refs, incremental_cost.VerifiedCostPrefix, original, runtime_measure


if __name__ == "__main__":
    import json
    old, new, hashes = prepare(Path(sys.argv[1]),Path(sys.argv[2]).resolve())
    print(json.dumps({"python_files":hashes,"python_set_sha256":digest(hashes)},sort_keys=True,indent=2))
