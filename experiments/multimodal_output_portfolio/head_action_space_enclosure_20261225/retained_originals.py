"""Admit the complete failed archive and its nested sources/qualification by bytes."""
import io
import json
from pathlib import PurePosixPath
import zipfile
from retained_arrays import identity, npz, typed
import recovery_pins as p


class Originals:
    def __init__(self, raw, log):
        log.event("before_original_admission", archive=p.ARCHIVE)
        if identity(raw) != p.ARCHIVE:
            raise ValueError("The exact failed first archive is required")
        z = zipfile.ZipFile(io.BytesIO(raw))
        names = z.namelist()
        if len(names) != len(set(names)) or len(names) != 1457:
            raise ValueError("Original archive membership")
        for x in z.infolist():
            path = PurePosixPath(x.filename)
            if path.is_absolute() or ".." in path.parts or x.is_dir() or x.file_size > 4 << 20:
                raise ValueError("Original member path/cap")
        if sum(x.file_size for x in z.infolist()) > 96 << 20 or z.testzip() is not None:
            raise ValueError("Original expansion/CRC")
        self.raw = {name:z.read(name) for name in names};z.close()
        self.cache = {}
        outer = self.manifest("", "FILE_MANIFEST.json", p.OUTER_MANIFEST)
        if set(names) != set(outer)|{"FILE_MANIFEST.json"}:
            raise ValueError("Exact outer file set")
        self.manifest("science/", "FILE_MANIFEST.json", p.SCIENCE_MANIFEST)
        self.manifest("source/", "SOURCE_MANIFEST.json", p.SCIENCE)
        self.manifest("qualified_input/", "FILE_MANIFEST.json", p.QUALIFICATION_MANIFEST)
        self.manifest("executor/", "EXECUTOR_MANIFEST.json", p.EXECUTOR)
        self.failure = json.loads(self.raw["science/FAILURE.json"])
        self.process = json.loads(self.raw["science/PROCESS.json"])
        self.execution = json.loads(self.raw["EXECUTION.json"])
        self.qualification = json.loads(self.raw["qualified_input/data/RESULT.json"])
        if (self.failure["type"] != "TypeError" or self.failure["message"] !=
                "observation_store.Store.event() got multiple values for keyword argument 'scope'"
                or self.process["status"] != "FAILED" or self.execution["child_returncode"] != 1
                or self.execution["science_passed"] is not False):
            raise ValueError("The preserved failure must remain a failure")
        if (self.qualification["passed"] is not True or self.qualification["role"] != "qualify"
                or self.qualification["source_manifest"] != p.SCIENCE
                or self.qualification["source_commit"] != p.COMMIT):
            raise ValueError("The prior same-source qualification differs")
        journal = self.raw["science/data/journal.jsonl"]
        if identity(journal) != p.JOURNAL:
            raise ValueError("The full original journal differs")
        self.rows = [json.loads(line) for line in journal.splitlines()]
        if len(self.rows) != 1915 or any(r["sequence"] != i for i,r in enumerate(self.rows)):
            raise ValueError("Complete contiguous first-run journal")
        if any(r["phase"] == "selection_sealed" for r in self.rows) or "science/data/RESULT.json" in self.raw:
            raise ValueError("This recovery is only for the unsealed failed first run")
        log.event("original_admitted", original_exit_code=1, outer_payloads=len(outer),
                  source_manifest=p.SCIENCE, complete_archive_checked=True)

    def manifest(self, prefix, name, expected):
        raw = self.raw[prefix+name]
        if identity(raw)["sha256"] != expected:
            raise ValueError("Nested manifest identity: "+prefix+name)
        files = json.loads(raw)["files"]
        for key, value in files.items():
            if identity(self.raw[prefix+key]) != value:
                raise ValueError("Original member identity: "+prefix+key)
        return files

    def arrays(self, relative):
        if relative not in self.cache:
            self.cache[relative] = npz(self.raw[relative])
        return self.cache[relative]

    def returned(self, row):
        return typed(self.arrays("science/data/"+row["original"]["path"]))

    def extra(self, scope, label):
        suffix = "_"+scope+"_"+label+".npz"
        rows = [r for r in self.rows if r["phase"] == "retained_arrays" and r["path"].endswith(suffix)]
        if len(rows) != 1:
            raise ValueError("A unique saved extra array is required: "+suffix)
        return self.arrays("science/data/"+rows[0]["path"])
