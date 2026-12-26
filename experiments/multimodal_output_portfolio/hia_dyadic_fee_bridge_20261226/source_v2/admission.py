"""Identity-only admission. Does not grant production or shared-runtime authority."""
from hashlib import sha1, sha256
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import stat
import struct
import subprocess
import sys
from retention import raw_write, json_write
from runtime_job_identity import observe_job, require_same_job

BASE_COMMIT = "efc25976cddc127aca6ec763aea404a723adc7e1"
BASE_REPOSITORY = "TrillionniumFoundation/Hepta"

def load_source(root, expected):
    root = Path(root).resolve(strict=True)
    raw = (root / "SOURCE_MANIFEST.json").read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError("candidate source manifest differs")
    body = json.loads(raw)
    files = body["files"]
    for name, row in files.items():
        path = root / name
        if (path.is_symlink() or not path.resolve().is_relative_to(root) or not path.is_file()
                or ".." in Path(name).parts or Path(name).is_absolute()):
            raise ValueError("unsafe source member")
        data = path.read_bytes()
        if len(data) != row["bytes"] or sha256(data).hexdigest() != row["sha256"]:
            raise ValueError("candidate member differs: " + name)
    return body

def plain_executable(path, expected):
    path = Path(path).resolve(strict=True)
    if not stat.S_ISREG(path.stat().st_mode) or sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError("executable bytes differ")
    return str(path)

def runtime_identity(lock_path, expected, source_manifest, expected_job=None):
    before = observe_job(os.environ)
    if expected_job is not None:
        require_same_job(expected_job, before)
    raw = Path(lock_path).read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError("environment lock SHA differs")
    lock = json.loads(raw)
    if (lock["schema"] != "hia.isolated-shr.environment.v2"
            or lock["source_manifest_sha256"] != source_manifest
            or lock["base_commit"] != BASE_COMMIT):
        raise ValueError("environment lock scope differs")
    captured = lock["capture_runtime_job"]
    if type(captured) is not dict or set(captured) != {"before", "after"}:
        raise ValueError("environment capture job scope differs")
    require_same_job(captured["before"], captured["after"])
    # Capture and qualification are different authorized jobs; never equate their IDs.
    current = {"implementation": platform.python_implementation(),
               "version": platform.python_version(),
               "executable": str(Path(sys.executable).resolve()),
               "executable_sha256": sha256(Path(sys.executable).resolve().read_bytes()).hexdigest()}
    if current != lock["python"] or current["implementation"] != "CPython":
        raise ValueError("actual exact Python identity differs")
    if platform.system() != "Linux" or platform.machine() not in ("x86_64", "amd64") or struct.calcsize("P") != 8:
        raise ValueError("Linux x86-64 LP64 is required")
    if importlib.metadata.version("z3-solver") != "4.15.4.0":
        raise ValueError("pinned Z3 distribution unavailable")
    import z3
    library_function = z3.z3core.Z3_get_version.__defaults__[0].f
    libs = [x for x in library_function._objects.values() if hasattr(x, "_name")]
    if len(libs) != 1 or z3.get_version_string() != "4.15.4":
        raise ValueError("ambiguous or different loaded Z3")
    binding = sha256()
    for path in sorted(Path(z3.__file__).parent.glob("*.py")):
        binding.update(path.name.encode() + b"\0" + path.read_bytes() + b"\0")
    solver = {"name": "Z3", "version": z3.get_version_string(),
              "binding_sha256": binding.hexdigest(),
              "library_sha256": sha256(Path(libs[0]._name).resolve(strict=True).read_bytes()).hexdigest()}
    if solver != lock["z3"]:
        raise ValueError("loaded solver identity differs")
    for key in ("git", "linker"):
        plain_executable(lock[key]["path"], lock[key]["sha256"])
    require_same_job(before, observe_job(os.environ))
    return lock

def git_call(git, base, argv, retain):
    result = subprocess.run([git, "-C", str(base), *argv], capture_output=True, timeout=15, check=False)
    raw_write(retain.with_suffix(".stdout.bin"), result.stdout)
    raw_write(retain.with_suffix(".stderr.bin"), result.stderr)
    json_write(retain.with_suffix(".json"), {"argv": argv, "returncode": result.returncode})
    if result.returncode:
        raise ValueError("base checkout identity command failed")
    return result.stdout

def materialize(base, destination, source_root, source_manifest, lock, evidence):
    base = Path(base).resolve(strict=True)
    destination = Path(destination)
    evidence = Path(evidence)
    evidence.mkdir()
    head = git_call(lock["git"]["path"], base, ["rev-parse", "--verify", "HEAD"], evidence / "head")
    if head != (BASE_COMMIT + "\n").encode():
        raise ValueError("immutable upstream checkout commit differs")
    inventory = git_call(lock["git"]["path"], base, ["ls-tree", "-rz", BASE_COMMIT], evidence / "inventory")
    admitted = []
    total = 0
    for record in inventory.split(b"\0"):
        if not record:
            continue
        metadata, name_bytes = record.split(b"\t", 1)
        mode, kind, expected_blob = metadata.decode("ascii").split()
        name = name_bytes.decode("utf-8", "strict")
        relative = Path(name)
        path = base / relative
        if (mode not in ("100644", "100755") or kind != "blob"
                or relative.is_absolute() or ".." in relative.parts or ".git" in relative.parts
                or path.is_symlink() or not path.resolve().is_relative_to(base) or not path.is_file()):
            raise ValueError("unsupported base tree member")
        data = path.read_bytes()
        if len(data) > 64 << 20:
            raise ValueError("base member exceeds materialization limit")
        actual = sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        if actual != expected_blob:
            raise ValueError("base tracked bytes differ: " + name)
        total += len(data)
        if total > 512 << 20:
            raise ValueError("base source closure exceeds fixed budget")
        admitted.append((name, mode, data, expected_blob))
    if not admitted:
        raise ValueError("empty base source closure")
    pin = b'"""Build-derived native default pin; None is the portable source profile."""\n\nRELEASE_PIN = None\n'
    if dict((name, data) for name, _, data, _ in admitted).get("hepta/hia_default_native_pin.py") != pin:
        raise ValueError("base is not its checked-in portable source profile")
    if any(name.startswith("hepta/_data/native/") for name, _, _, _ in admitted):
        raise ValueError("packaged native owner is outside the isolated source plan")
    destination.mkdir(exist_ok=False)
    rows = {}
    overlay = {"hepta/hia_safe_core.py", "hepta/hia_safe_core_x64.py"}
    for name, mode, data, blob in admitted:
        final = (Path(source_root) / "overlay" / name).read_bytes() if name in overlay else data
        identity = raw_write(destination / name, final)
        if mode == "100755":
            (destination / name).chmod(0o700)
        rows[name] = {**identity, "original_git_blob": blob, "overlay": name in overlay}
    if not overlay <= rows.keys():
        raise ValueError("required overlay targets missing")
    result = {"schema": "hia.isolated-shr.materialization.v1", "base_commit": BASE_COMMIT,
              "source_manifest_sha256": source_manifest, "files": rows,
              "ordinary_reference_producer": True, "production_runtime_modified": False}
    json_write(evidence / "MATERIALIZATION.json", result)
    return result

def recheck_materialization(root, record):
    root = Path(root)
    actual = {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}
    if actual != set(record["files"]):
        raise ValueError("isolated source closure inventory changed")
    for name, row in record["files"].items():
        path = root / name
        data = path.read_bytes()
        if path.is_symlink() or len(data) != row["bytes"] or sha256(data).hexdigest() != row["sha256"]:
            raise ValueError("materialized dependency changed")
