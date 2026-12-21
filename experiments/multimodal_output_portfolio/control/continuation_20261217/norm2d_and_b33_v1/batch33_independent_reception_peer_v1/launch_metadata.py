"""ROOT-only local B33 metadata carrier; audited project sources remain data."""
import hashlib
import os
from pathlib import Path
import resource
import stat
import sys

ROOT = Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/batch33_independent_reception_peer_v1")
PYTHON = "/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3"
SOURCE = ROOT / "receive_metadata.py"
INPUT = ROOT / "INPUT.json"
PINS = (
    (SOURCE, 35223, "a77923b007d8f4817e51fdb20ebc31bfe1cc5af92af55362447b3716b97f1db1",
     "9ed28d7274195143e1bde1e956ca84568cde5d80"),
    (INPUT, 5641, "b25dbf7471cef86754153097c8bea40afd448d6d4ecab2e4ebe733d96b4bc69c",
     "a98e6032c700e6a9539aab79387127d4f8298c74"),
)


def require(ok, label):
    if not ok:
        raise ValueError(label)


def main():
    require(Path(sys.executable).resolve() == Path(PYTHON).resolve(), "exact observed metadata Python")
    require(sys.version_info[:3] == (3, 12, 16), "observed metadata Python version")
    require(ROOT.is_dir() and ROOT.resolve() == ROOT, "existing exact peer root")
    require(not (ROOT / "actual_one").exists(), "new receiver output must be absent")
    for path, size, expected_sha, expected_git in PINS:
        require(path.resolve() == path, "fixed regular input location")
        with path.open("rb") as stream:
            before = os.fstat(stream.fileno())
            require(stat.S_ISREG(before.st_mode) and before.st_size == size, "exact regular input size")
            raw = stream.read(size + 1)
            after = os.fstat(stream.fileno())
        stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        require(stamp(before) == stamp(after) == stamp(path.stat()), "stable source or INPUT")
        require(len(raw) == size and hashlib.sha256(raw).hexdigest() == expected_sha, "complete SHA256")
        require(hashlib.sha1(b"blob " + str(size).encode() + b"\0" + raw).hexdigest() == expected_git,
                "complete immutable Git identity")
    inherited_soft, inherited_hard = resource.getrlimit(resource.RLIMIT_CPU)
    require(inherited_hard == resource.RLIM_INFINITY or inherited_hard >= 16,
            "carrier cannot increase an inherited CPU hard limit")
    resource.setrlimit(resource.RLIMIT_CPU, (15, 16))
    require(resource.getrlimit(resource.RLIMIT_CPU) == (15, 16), "new explicit CPU carrier limit")
    os.execv(PYTHON, [PYTHON, "-I", "-B", str(SOURCE), "--input", str(INPUT),
                     "--input-sha256", PINS[1][2]])


if __name__ == "__main__":
    main()
