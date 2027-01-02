"""Exact source binding and bounded operation accounting for one rank-eight run."""
import hashlib
import json
import os
from pathlib import Path
import signal
import time

BASIS_SHA256 = "9915839bf3ce1bb8ac491863471ef4de5962fa853928d27b72334f088e941474"
INPUT_MANIFEST_SHA256 = "c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b"
RELATIVE = "research/ndu_portfolio_continuation_20261229/speech_speakerfold_rank8_20270101"
SOURCE_SCHEMA = "hepta.speech-speakerfold-rank8-source.v1"
RESULT_SCHEMA = "hepta.speech-speakerfold-rank8.v1"
ALLOWED_ENVIRONMENTS = (
    ("3.12.3", "2.9.1+cpu", "2.3.5"),
    ("3.13.18", "2.14.1+cpu", "2.4.6"),
)
CAPS = dict(
    model_batches=72, model_rows=576, model_dense_macs=415531008,
    pca_calls=5, pca_dense_macs=1003520,
    ridge_solves=849, ridge_dense_macs=39696192,
    fold_calls=17, fold_dense_macs=40108032,
    head_calls=19, head_rows=448, head_dense_macs=132349952,
    ndu_roots=15, ndu_bisections=1200, dense_macs=628688704,
    backward_calls=0)
COST_SCOPE = (
    "Declared dense products: actual model products; SVD reconstruction, "
    "P orthogonality and train projection; ridge Gram/RHS/residual products; "
    "parameter folding; both reduced and folded predictions. SVD/solve algorithms, "
    "norms, bias and other elementwise operations, serialization, I/O and host "
    "overhead are excluded from dense MAC totals. Their calls and whole-run wall "
    "time remain charged separately. No candidate-dependent fee is subtracted "
    "from the original common NDU.")
SOURCE_NAMES = {
    "rank8_math.py", "rank8_runtime.py", "run_rank8.py",
    "qualify_rank8.py", "PROTOCOL_ZH.md", "BASIS_SOURCE_FREEZE.json",
}


def canonical(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False,
                       allow_nan=False, indent=2) + "\n").encode("utf-8")


def identity(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 4*1024**2:
        raise ValueError("bounded regular artifact")
    data = path.read_bytes()
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def frozen(repo, manifest, expected):
    repo = Path(repo)
    if Path(__file__).resolve() != (repo / RELATIVE / "rank8_runtime.py").resolve():
        raise ValueError("executed runtime must be the declared frozen source")
    if len(expected) != 64 or any(c not in "0123456789abcdef" for c in expected):
        raise ValueError("external lowercase SHA256")
    if identity(manifest)["sha256"] != expected:
        raise ValueError("external source freeze identity")
    declaration = json.loads(Path(manifest).read_text())
    if (declaration.get("schema") != SOURCE_SCHEMA
            or declaration.get("basis_source_freeze_sha256") != BASIS_SHA256
            or declaration.get("input_manifest_sha256") != INPUT_MANIFEST_SHA256
            or declaration.get("automatic_scientific_retry") is not False
            or declaration.get("rank") != 8
            or declaration.get("caps") != CAPS
            or declaration.get("scientific_seconds") != 450
            or declaration.get("tree_seconds") != 540
            or declaration.get("external_seconds") != 600):
        raise ValueError("rank-eight scientific freeze contract")
    rows = declaration["files"]
    if not isinstance(rows, list) or len(rows) != 42:
        raise ValueError("36 unchanged basis files plus six new frozen files")
    seen = {}
    for row in rows:
        if set(row) != {"path", "bytes", "sha256"}:
            raise ValueError("exact source record fields")
        name = Path(row["path"])
        if (name.is_absolute() or ".." in name.parts or str(name) != row["path"]
                or row["path"] in seen):
            raise ValueError("canonical unique relative scientific path")
        actual = identity(repo / name)
        if actual != {k: row[k] for k in ("bytes", "sha256")}:
            raise ValueError("scientific source identity mismatch")
        seen[row["path"]] = actual
    if sum(row["bytes"] for row in rows) > 393216:
        raise ValueError("bounded complete source payload")
    basis_path = repo / RELATIVE / "BASIS_SOURCE_FREEZE.json"
    if identity(basis_path)["sha256"] != BASIS_SHA256:
        raise ValueError("unchanged complete original source declaration")
    basis = json.loads(basis_path.read_text())
    if (basis["schema"] != "hepta.analytic-speech-readout-source.v1"
            or len(basis["files"]) != 36):
        raise ValueError("original 36-source contract")
    original_paths = set()
    for row in basis["files"]:
        original_paths.add(row["path"])
        if seen.get(row["path"]) != {k: row[k] for k in ("bytes", "sha256")}:
            raise ValueError("original source row changed")
    expected_paths = original_paths | {RELATIVE + "/" + n for n in SOURCE_NAMES}
    if set(seen) != expected_paths:
        raise ValueError("exact source closure")
    return declaration


def arm_scientific_alarm():
    def expired(signum, frame):
        raise TimeoutError("450-second scientific alarm")
    remaining = signal.getitimer(signal.ITIMER_REAL)[0]
    signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, min(450.0, remaining) if remaining > 0 else 450.0)


class Evidence:
    def __init__(self, directory):
        self.root = Path(directory)
        self.root.mkdir(parents=True, exist_ok=False)
        (self.root / "private").mkdir(mode=0o700)
        self.start = time.monotonic()
        self.counts = {}
        for key in CAPS:
            if key == "backward_calls":
                self.counts[key] = 0
            else:
                self.counts[key+"_attempted"] = 0
                self.counts[key+"_completed"] = 0
        self.sequence = 0
        self.event_bytes = 0
        self.next_token = 0
        self.pending = {}
        self.phase = "initialized"

    def guard(self):
        if time.monotonic() - self.start > 450:
            raise TimeoutError("450-second scientific work bound")

    def _write(self, kind, detail):
        record = dict(sequence=self.sequence, kind=kind, detail=detail,
                      phase=self.phase, elapsed_seconds=time.monotonic()-self.start)
        raw = (json.dumps(record, sort_keys=True, allow_nan=False)+"\n").encode()
        if (len(raw) > 8192 or self.sequence >= 4096
                or self.event_bytes + len(raw) > 4*1024**2):
            raise ValueError("bounded complete event evidence")
        with (self.root/"EVENTS.jsonl").open("ab") as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        self.sequence += 1
        self.event_bytes += len(raw)

    def event(self, kind, detail):
        self.guard()
        self._write(kind, detail)

    def _charge(self, kind, d):
        if kind == "model":
            if (d["rows"] != 8 or d["kind"] not in ("image", "speech")
                    or d["split"] not in ("train", "validation", "test")):
                raise ValueError("fixed model batch")
            macs = d["rows"] * (312832 if d["kind"] == "image" else 925696)
            return dict(model_batches=1, model_rows=8, model_dense_macs=macs,
                        dense_macs=macs)
        if kind == "pca":
            n, d0, r = d["rows"], d["columns"], d["rank"]
            if n not in (48, 64) or (d0, r) != (64, 8):
                raise ValueError("fixed PCA shape")
            k = min(n, d0)
            macs = n*k*d0 + d0*r*r + n*d0*r
            return dict(pca_calls=1, pca_dense_macs=macs, dense_macs=macs)
        if kind == "ridge":
            n, dim, k = d["rows"], d["dimension"], d["columns"]
            if n not in (48, 64) or dim != 9 or not 1 <= k <= 4096:
                raise ValueError("fixed ridge shape")
            macs = n*dim*dim + n*dim*k + dim*dim*k
            return dict(ridge_solves=1, ridge_dense_macs=macs, dense_macs=macs)
        if kind == "fold":
            if (d["rank"], d["hidden"], d["outputs"]) != (8, 64, 4096):
                raise ValueError("fixed folded head shape")
            macs = 64*8*4096 + 64*4096
            return dict(fold_calls=1, fold_dense_macs=macs, dense_macs=macs)
        if kind == "head":
            n = d["rows"]
            if n not in (16, 64) or (d["rank"], d["hidden"], d["outputs"]) != (8, 64, 4096):
                raise ValueError("fixed paired head evaluation")
            macs = n*(64*8 + 8*4096 + 64*4096)
            return dict(head_calls=1, head_rows=n, head_dense_macs=macs, dense_macs=macs)
        if kind == "ndu":
            if d["atoms"] != 128 or d["bisections"] != 80:
                raise ValueError("original common-value profile")
            return dict(ndu_roots=1, ndu_bisections=80)
        raise ValueError("unknown accounted scientific operation")

    def begin(self, kind, detail):
        self.guard()
        if self.pending:
            raise ValueError("no nested or overlapping scientific operations")
        charge = self._charge(kind, detail)
        for key, value in charge.items():
            if type(value) is not int or value <= 0:
                raise ValueError("positive exact operation quote")
            if self.counts[key+"_attempted"] + value > CAPS[key]:
                raise RuntimeError("predeclared scientific work bound: "+key)
        token = self.next_token
        self.next_token += 1
        self.pending[token] = (kind, charge)
        for key, value in charge.items():
            self.counts[key+"_attempted"] += value
        self._write(kind+".begin", dict(operation=token, **detail))
        return token

    def end(self, token, detail):
        if type(token) is not int or token not in self.pending:
            raise ValueError("matching admitted operation required")
        kind, charge = self.pending.pop(token)
        for key, value in charge.items():
            self.counts[key+"_completed"] += value
        self._write(kind+".end", dict(operation=token, **detail))
        self.guard()

    def document(self, name, content, private=False):
        if (not name or "/" in name or "\\" in name or name in (".", "..")
                or not name.endswith(".json")):
            raise ValueError("bounded direct JSON document name")
        raw = canonical(content)
        if len(raw) > 1024**2:
            raise ValueError("bounded JSON evidence")
        parent = self.root/"private" if private else self.root
        path = parent/name
        temporary = parent/(name+".pending")
        with temporary.open("xb") as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        os.link(temporary, path)
        temporary.unlink()
        fd = os.open(parent, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        return identity(path)

    def private_identity(self, name):
        if "/" in name or "\\" in name or name in ("", ".", ".."):
            raise ValueError("direct private artifact name")
        return identity(self.root/"private"/name)

    def snapshot(self):
        return dict(
            counters=dict(self.counts), caps=dict(CAPS),
            pending_operations=[dict(operation=t, kind=k, charge=q)
                                for t, (k, q) in self.pending.items()],
            events=self.sequence, event_bytes=self.event_bytes,
            elapsed_seconds=time.monotonic()-self.start,
            dense_mac_scope=COST_SCOPE,
            failed_work_not_assumed_zero=True)

    def complete(self):
        if self.pending:
            raise ValueError("incomplete scientific operation")
        for key in CAPS:
            if key != "backward_calls" and self.counts[key+"_attempted"] != self.counts[key+"_completed"]:
                raise ValueError("attempt/completion mismatch at successful finish")
        files = [p for p in self.root.rglob("*") if p.is_file()]
        if (len(files) + 1 > 64 or any(p.is_symlink() for p in files)
                or sum(p.stat().st_size for p in files) + 1024**2 > 64*1024**2):
            raise ValueError("bounded complete scientific artifacts")
        for path in files:
            identity(path)
        return self.snapshot()
