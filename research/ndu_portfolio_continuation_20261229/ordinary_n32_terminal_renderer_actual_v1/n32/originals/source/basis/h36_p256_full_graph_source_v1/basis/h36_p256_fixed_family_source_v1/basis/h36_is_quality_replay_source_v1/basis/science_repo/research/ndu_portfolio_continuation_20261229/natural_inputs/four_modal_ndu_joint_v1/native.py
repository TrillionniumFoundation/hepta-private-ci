"""One admitted call to a separately qualified, pinned Rust leaf process."""
from dataclasses import asdict, dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time

from .portfolio import MAX_PLAN_BYTES
from .qualified_tail_codec import decode, encode

OUTPUT_LIMIT = 8_388_608


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, raw):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as handle:
        handle.write(raw)


@dataclass(frozen=True)
class NativeIdentity:
    binary_sha256: str
    binary_bytes: int
    source_freeze_sha256: str
    qualification_sha256: str
    native_seal_sha256: str

    def __post_init__(self):
        for name, value in asdict(self).items():
            if name == "binary_bytes":
                if type(value) is not int or not 0 < value <= 32*1024*1024:
                    raise ValueError("bounded pinned binary size")
            elif type(value) is not str or re.fullmatch(r"[0-9a-f]{64}", value) is None:
                raise ValueError("explicit qualified-native digest required")


def verify_evidence(identity, paths):
    """The run freeze must pin these actual artifacts before deployment."""
    if set(paths) != {"source_freeze", "qualification", "native_seal"}:
        raise ValueError("three original native qualification artifacts required")
    values = {}
    for key, path in paths.items():
        p = Path(path)
        if p.is_symlink() or not p.is_file() or p.stat().st_size > 2_097_152:
            raise ValueError("bounded original native evidence file")
        raw = p.read_bytes()
        if sha(raw) != getattr(identity, key+"_sha256"):
            raise ValueError("native qualification artifact identity changed")
        values[key] = json.loads(raw)
    report, seal = values["qualification"], values["native_seal"]
    if (report.get("schema") != "hepta.progress-tail-native.qualification.v1"
            or report.get("passed") is not True
            or [report.get(k) for k in ("valid_cases", "malformed_cases", "exact_policies", "decimal_policies")]
                != [39, 24, 85, 87]
            or report.get("source_and_binary_unchanged") is not True
            or report.get("sealed_raw_unchanged") is not True
            or seal.get("binary") != {"bytes":identity.binary_bytes, "sha256":identity.binary_sha256}):
        raise ValueError("successful original fixed qualification and binary binding required")
    full = [r for r in report["records"] if r["name"] == "four_modal_full_capacity"]
    if (len(full) != 1 or full[0].get("passed") is not True or full[0].get("precision") is not True
            or full[0]["counts"]["states"] != 2478 or full[0]["counts"]["edges"] != 10259):
        raise ValueError("actual full-capacity numerical qualification required")


class NativeFailure(RuntimeError):
    def __init__(self, message, receipt):
        super().__init__(message)
        self.receipt = receipt


class NativeRunner:
    def __init__(self, executable, identity, evidence_paths):
        if type(identity) is not NativeIdentity:
            raise ValueError("typed qualified-native identity")
        self.path = Path(executable).resolve()
        self.identity, self.evidence_paths, self.calls = identity, dict(evidence_paths), 0

    def _verify(self):
        if not self.path.is_file() or self.path.stat().st_size != self.identity.binary_bytes:
            raise ValueError("pinned native executable size")
        if sha(self.path.read_bytes()) != self.identity.binary_sha256:
            raise ValueError("pinned native executable changed")
        verify_evidence(self.identity, self.evidence_paths)

    def solve(self, graph, directory):
        if self.calls:
            raise ValueError("this admitted native runner already attempted execution")
        root = Path(directory); root.mkdir(mode=0o700, exist_ok=False)
        raw = encode(graph); write(root/"input.tsv", raw)
        began, process, error, timed_out, parsed = time.perf_counter(), None, None, False, None
        with (root/"input.tsv").open("rb") as inp, (root/"stdout.tsv").open("xb") as out, (root/"stderr.log").open("xb") as err:
            try:
                self._verify()
                self.calls += 1
                # This pinned Rust probe is a leaf. Inherit the science process
                # group and cgroup so the outer whole-tree deadline also covers it.
                process = subprocess.Popen([str(self.path)], stdin=inp, stdout=out, stderr=err)
                try:
                    process.wait(timeout=45)
                except subprocess.TimeoutExpired:
                    timed_out = True
                    process.kill(); process.wait(timeout=5)
            except BaseException as exc:
                error = dict(type=type(exc).__name__, message=str(exc)[:2048])
            finally:
                if process is not None and process.poll() is None:
                    process.kill(); process.wait(timeout=5)
        code = None if process is None else process.returncode
        sizes = {name:(root/name).stat().st_size for name in ("stdout.tsv", "stderr.log")}
        if error is None:
            try:
                if timed_out or code != 0 or sizes["stdout.tsv"] > MAX_PLAN_BYTES or sizes["stderr.log"] > 1_048_576:
                    raise ValueError("native completion, size or fixed deadline gate")
                parsed = decode((root/"stdout.tsv").read_bytes(), graph, raw)
                if not parsed["precision"] or parsed["gap"] > 1e-8:
                    raise ValueError("complete native policy did not meet the fixed root gap")
                self._verify()
            except Exception as exc:
                error = dict(type=type(exc).__name__, message=str(exc)[:2048])
        receipt = dict(schema="hepta.actual-four-ndu-native-call.v1",
            identity=asdict(self.identity), launch_attempts=self.calls, process_started=process is not None,
            returncode=code, external_timeout=timed_out, external_deadline_seconds=45,
            native_process_group_inherited=True, wall_seconds=time.perf_counter()-began,
            stdin_sha256=sha(raw), stdin_bytes=len(raw), source_and_binary_rechecked=error is None,
            completed_operations=None if parsed is None else parsed["work"],
            numerical_gate_passed=False if parsed is None else parsed["precision"],
            execution_authority_from_native=False, error=error, files={})
        for name, limit in (("input.tsv", 2_097_152), ("stdout.tsv", OUTPUT_LIMIT), ("stderr.log", 1_048_576)):
            size = (root/name).stat().st_size
            receipt["files"][name] = dict(bytes=size, sha256=sha((root/name).read_bytes()) if size <= limit else None)
        write(root/"NATIVE_RECEIPT.json", (json.dumps(receipt,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
        if error is not None:
            raise NativeFailure("admitted native setup failed", receipt)
        return (root/"stdout.tsv").read_text(encoding="ascii"), parsed, receipt
