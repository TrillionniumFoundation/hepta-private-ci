"""Bounded create-only evidence with full-prefix inventories and failure override."""
import os
from pathlib import Path
import stat
from a16_model_types import canonical, need
from lp_sources import identity, read, relative

TOTAL = 64 * 1024**2
MAX_FILES = 512
MAX_FILE = 8 * 1024**2

class Output:
    def __init__(self, destination, forbidden_roots):
        self.root = Path(destination).absolute()
        need(self.root.resolve() == self.root and not self.root.exists(),
             "Fresh canonical output without symlink parents")
        for value in forbidden_roots:
            path = Path(value).resolve()
            need(not self.root.is_relative_to(path) and not path.is_relative_to(self.root),
                 "Output must be disjoint from every admitted source tree")
        self.root.mkdir(mode=0o700, parents=True, exist_ok=False)
        self.reserved_bytes = 0
        self.reserved_names = set()
        self.completed = {}
        self.finalizing = False

    def write(self, name, raw, cap=MAX_FILE):
        relative(name)
        need(type(raw) is bytes and type(cap) is int and len(raw) <= min(cap, MAX_FILE)
             and name not in self.reserved_names
             and len(self.reserved_names) < (MAX_FILES if self.finalizing else MAX_FILES - 16)
             and self.reserved_bytes + len(raw) <= (TOTAL if self.finalizing else TOTAL - 8 * 1024**2),
             "Bounded new evidence; failed writes remain reserved")
        self.reserved_names.add(name)
        self.reserved_bytes += len(raw)
        path = self.root / name
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        need(path.parent.resolve() == path.parent, "No evidence directory symlink")
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as stream:
            need(stream.write(raw) == len(raw), "Complete evidence write")
            stream.flush()
            os.fsync(stream.fileno())
        saved, _ = read(path, MAX_FILE)
        need(saved == raw, "Full exact evidence readback after fsync")
        self.completed[name] = identity(raw)
        return dict(name=name, **identity(raw))

    def json(self, name, value):
        return self.write(name, canonical(value))

    def inventory(self):
        found, total, directories = {}, 0, 0
        def onerror(error):
            raise error
        for parent, dirs, names in os.walk(self.root, followlinks=False, onerror=onerror):
            parent = Path(parent)
            directories += 1
            need(directories <= MAX_FILES and stat.S_ISDIR(parent.lstat().st_mode),
                 "Bounded complete directory traversal")
            for name in dirs:
                need(stat.S_ISDIR((parent / name).lstat().st_mode), "No directory link")
            for name in names:
                path = parent / name
                key = path.relative_to(self.root).as_posix()
                relative(key)
                raw, _ = read(path, MAX_FILE)
                found[key] = identity(raw)
                total += len(raw)
                need(len(found) <= MAX_FILES and total <= TOTAL, "Complete physical prefix bounds")
        return {"files": found, "bytes": total}

    def finish(self, content):
        self.finalizing = True
        need(content["passed"] is False and content["finalization_pending"] is True,
             "No premature passing terminal")
        content_id = self.json("QUALIFICATION_CONTENT.json", content)
        actual = self.inventory()
        need(set(actual["files"]).issubset(self.reserved_names), "No unreserved output file")
        need(not content["all_cases_passed"] or actual["files"] == self.completed,
             "A successful run has no partial or uncompleted evidence file")
        need(all(actual["files"].get(name) == item for name, item in self.completed.items()),
             "Completed evidence immutable; any partial raw prefix remains in full inventory")
        manifest_id = self.json("OUTPUT_MANIFEST.json", {
            "schema": "a16-constrained-LP-complete-prefix-v1", **actual})
        expected = dict(actual["files"], **{"OUTPUT_MANIFEST.json": {
            k: manifest_id[k] for k in ("bytes", "sha256")}})
        need(self.inventory()["files"] == expected, "Exact namespace after manifest publication")
        terminal = {"schema": "a16-constrained-LP-qualification-terminal-v1",
                    "passed": content["all_cases_passed"], "finalization_complete": True,
                    "source_manifest_sha256": content["source_manifest_sha256"],
                    "content": content_id, "manifest": manifest_id,
                    "failure_override_must_be_absent": "FINALIZATION_FAILURE.json",
                    "actual_native_exit0_required": True}
        terminal_id = self.json("TERMINAL.json", terminal)
        expected["TERMINAL.json"] = {k: terminal_id[k] for k in ("bytes", "sha256")}
        need(self.inventory()["files"] == expected, "Final complete namespace and all bytes")
        return terminal
