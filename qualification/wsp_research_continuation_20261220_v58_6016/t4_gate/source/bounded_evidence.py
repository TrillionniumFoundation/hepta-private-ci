"""Bounded evidence sink for the fixed gate problem; source only until admitted."""
import hashlib
import json
import os
import re
import stat

TOTAL_CAP = 16 * 1024 * 1024
FILE_CAP = 4 * 1024 * 1024
ROW_CAP = 12 * 1024
PER_PAGE = 32
STREAMS = {"primal_raw": (597, "PRIMAL_RAW"),
           "primal_normalized": (597, "PRIMAL_NORMALIZED"),
           "dual_weight": (597, "DUAL_WEIGHT"),
           "dual_adjoint": (86, "DUAL_ADJOINT")}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def json_bytes(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")


class EvidenceStore:
    def __init__(self, root, key, protocol_sha256):
        info = os.lstat(root)
        need(os.path.isabs(root) and os.path.realpath(root) == root and
             stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and
             stat.S_IMODE(info.st_mode) == 0o700, "private canonical output directory")
        need(type(key) is str and 0 < len(key) <= 160 and
             re.fullmatch("[0-9a-f]{64}", protocol_sha256) is not None, "fixed identity")
        self.root, self.key, self.protocol_sha256 = root, key, protocol_sha256
        self.records, self.opened, self.streams = {}, {}, {}
        self.total_written = self.events = 0
        self.poisoned = self.solver_saved = self.progress_saved = False

    def _new(self, name):
        need(not self.poisoned and name not in self.records, "new unpoisoned artifact")
        need(re.fullmatch("[A-Za-z0-9_.-]{1,96}", name) is not None and ".." not in name,
             "simple artifact name")
        try:
            fd = os.open(os.path.join(self.root, name),
                         os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        except BaseException:
            self.poisoned = True
            raise
        st = os.fstat(fd)
        if not (stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and
                st.st_uid == os.getuid() and stat.S_IMODE(st.st_mode) == 0o600):
            os.close(fd)
            self.poisoned = True
            raise ValueError("owned single-link regular output")
        self.records[name] = {"name": name, "bytes": 0, "sha256": None,
                              "closed": False, "fsync_completed": False}
        self.opened[name] = (fd, hashlib.sha256())
        return name

    def _write(self, name, raw):
        need(not self.poisoned and type(raw) is bytes and name in self.opened, "byte writer")
        rec, (fd, digest) = self.records[name], self.opened[name]
        if not (rec["bytes"] + len(raw) <= FILE_CAP and
                self.total_written + len(raw) <= TOTAL_CAP):
            self.poisoned = True
            raise ValueError("actual file and total byte caps")
        rec["fsync_completed"] = False
        used = 0
        try:
            while used < len(raw):
                n = os.write(fd, raw[used:])
                need(n > 0, "positive write progress")
                digest.update(raw[used:used+n])
                used += n
                rec["bytes"] += n
                self.total_written += n
        except BaseException:
            self.poisoned = True
            raise

    def _sync(self, name):
        try:
            os.fsync(self.opened[name][0])
        except BaseException:
            self.poisoned = True
            raise
        self.records[name]["fsync_completed"] = True

    def _close(self, name):
        fd, digest = self.opened[name]
        try:
            self._sync(name)
        finally:
            try:
                os.close(fd)
                self.records[name]["closed"] = True
            except BaseException:
                self.poisoned = True
                raise
            finally:
                self.records[name]["sha256"] = digest.hexdigest()
                del self.opened[name]

    def bytes_once(self, name, raw):
        need(type(raw) is bytes and len(raw) <= FILE_CAP, "bounded complete byte object")
        self._new(name)
        self._write(name, raw)
        self._close(name)

    def json_once(self, name, obj):
        self.bytes_once(name, json_bytes(obj))

    def event(self, kind, payload):
        need(self.events < 128 and re.fullmatch("[A-Z0-9_]{1,64}", kind) is not None,
             "bounded literal event")
        raw = json_bytes({"sequence": self.events, "type": kind, "payload": payload})
        need(len(raw) <= 16384, "complete event cap")
        if "EVENTS.jsonl" not in self.records:
            self._new("EVENTS.jsonl")
        self._write("EVENTS.jsonl", raw)
        self.events += 1
        self._sync("EVENTS.jsonl")

    def row(self, kind, index, value):
        need(kind in STREAMS, "fixed exact row stream")
        count, prefix = STREAMS[kind]
        s = self.streams.setdefault(kind, {"next": 0, "page": None, "page_rows": 0})
        need(type(index) is int and index == s["next"] and index < count, "contiguous row")
        need(type(value) is str and len(value) <= 5000 and
             re.fullmatch("-?(?:0|[1-9][0-9]*)/[1-9][0-9]*", value) is not None,
             "bounded rational string")
        raw = json_bytes({"row": index, "value": value})
        need(len(raw) <= ROW_CAP, "row cap includes JSON quotes and newline")
        if s["page"] is None:
            s["page"] = self._new(prefix + "_%02d.jsonl" % (index // PER_PAGE))
            s["page_rows"] = 0
        self._write(s["page"], raw)
        s["next"] += 1
        s["page_rows"] += 1
        if s["page_rows"] == PER_PAGE or s["next"] == count:
            self._close(s["page"])
            s["page"], s["page_rows"] = None, 0

    def primal_row(self, kind, index, value):
        need(kind in ("raw", "normalized"), "primal row kind")
        self.row("primal_" + kind, index, value)

    def dual_row(self, kind, index, value):
        need(kind in ("weight", "adjoint"), "dual row kind")
        self.row("dual_" + kind, index, value)

    def rref_pivot(self, record):
        self.event("RREF_PIVOT_COMPLETED", record)

    def save_binding(self, record):
        self.json_once("INPUT_BINDING.json", record)

    def save_solver_return(self, summary, arrays):
        need(not self.solver_saved, "one solver return only")
        specs = {"x87": ("LP_X87.f64le", 696),
                 "inequality_slack597": ("LP_SLACK597.f64le", 4776),
                 "marginals597": ("LP_MARGINALS597.f64le", 4776)}
        need(set(arrays).issubset(specs), "declared solver vectors")
        self.json_once("LP_RETURN_METADATA.json", summary)
        index = {}
        for role, (name, size) in specs.items():
            raw = arrays.get(role)
            if raw is None:
                index[role] = {"available": False}
            else:
                need(type(raw) is bytes and len(raw) == size, "whole solver vector")
                self.bytes_once(name, raw)
                index[role] = {"available": True, "name": name, "bytes": size,
                               "sha256": hashlib.sha256(raw).hexdigest()}
        self.json_once("LP_RETURN_VECTOR_INDEX.json", index)
        self.solver_saved = True

    def save_primal_pages(self, report):
        need(self.streams.get("primal_raw", {}).get("next", 0) == 597, "full primal prefix")
        if report["proved"]:
            need(self.streams.get("primal_normalized", {}).get("next", 0) == 597,
                 "full normalized primal prefix")
        omit = {"all597_signed_margins", "normalized597_margins"}
        self.json_once("PRIMAL_POSTERIOR.json", {k: v for k, v in report.items() if k not in omit})

    def save_overlap_pages(self, report):
        if "all597_weights" in report:
            need(self.streams.get("dual_weight", {}).get("next", 0) == 597 and
                 self.streams.get("dual_adjoint", {}).get("next", 0) == 86, "full dual prefix")
        omit = {"all597_weights", "all86_original_adjoint_residuals"}
        self.json_once("OVERLAP_POSTERIOR.json", {k: v for k, v in report.items() if k not in omit})

    def save_final_progress(self, progress):
        need(not self.progress_saved, "one final progress snapshot")
        for s in self.streams.values():
            if s["page"] is not None:
                self._close(s["page"])
                s["page"], s["page_rows"] = None, 0
        obj = dict(progress)
        obj["retained_exact_row_prefixes"] = {k: v["next"] for k, v in self.streams.items()}
        obj["fsync_scope"] = "completed pages and events; not per-row power-loss durability"
        obj["hard_kill_can_leave_unclosed_or_partial_page"] = True
        self.json_once("FINAL_PROGRESS.json", obj)
        self.progress_saved = True

    def finish(self, result, outcome):
        need(self.progress_saved and not self.poisoned, "unpoisoned terminal closeout")
        self.event("WORKER_TERMINAL", {"outcome": outcome})
        self._close("EVENTS.jsonl")
        self.json_once("RESULT.json", result)
        manifest = {"schema": "hepta.gate4.evidence.v1", "key": self.key,
                    "protocol_sha256": self.protocol_sha256, "outcome": outcome,
                    "files": [self.records[k] for k in sorted(self.records)],
                    "bytes_before_manifest": self.total_written,
                    "total_cap_including_manifest": TOTAL_CAP, "single_file_cap": FILE_CAP}
        self.json_once("OUTPUT_MANIFEST.json", manifest)
        return {"files": len(self.records), "bytes": self.total_written,
                "manifest": dict(self.records["OUTPUT_MANIFEST.json"])}

    def abort_close(self):
        errors = []
        for name in tuple(self.opened):
            try:
                self._close(name)
            except BaseException as exc:
                errors.append({"name": name, "type": type(exc).__name__, "message": str(exc)[:1000]})
        return {"poisoned": self.poisoned, "close_errors": errors,
                "actual_bytes_written": self.total_written,
                "files": [self.records[k] for k in sorted(self.records)]}

