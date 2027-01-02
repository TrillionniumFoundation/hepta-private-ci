"""Bounded streaming tar output; no scientific computation."""
import hashlib
import json
from pathlib import Path
import tarfile


class SplitOutput:
    def __init__(self, directory, piece_bytes=3*1024*1024, count=16):
        self.directory = Path(directory)
        self.piece_bytes, self.count = piece_bytes, count
        self.stream = None
        self.parts = []
        self.total = 0
        self.full_sha = hashlib.sha256()

    def _open(self):
        if len(self.parts) >= self.count:
            raise OverflowError("archive exceeds declared split capacity")
        name = "pythia_heat_cell_part_%02d.bin" % len(self.parts)
        self.stream = (self.directory/name).open("xb")
        self.parts.append({"file": name, "bytes": 0, "digest": hashlib.sha256()})

    def write(self, value):
        data = memoryview(value)
        consumed = 0
        while consumed < len(data):
            if self.stream is None:
                self._open()
            p = self.parts[-1]
            n = min(len(data)-consumed, self.piece_bytes-p["bytes"])
            piece = data[consumed:consumed+n]
            self.stream.write(piece)
            p["digest"].update(piece)
            self.full_sha.update(piece)
            p["bytes"] += n
            self.total += n
            consumed += n
            if p["bytes"] == self.piece_bytes:
                self.stream.close()
                self.stream = None
        return len(value)

    def flush(self):
        if self.stream is not None:
            self.stream.flush()

    def finish(self, complete, error):
        if self.stream is not None:
            self.stream.close()
            self.stream = None
        while len(self.parts) < self.count:
            self._open()
            self.stream.close()
            self.stream = None
        records = [{"file": p["file"], "bytes": p["bytes"], "sha256": p["digest"].hexdigest()} for p in self.parts]
        manifest = {"schema": "hepta.pythia.streamed-parts.v2", "archive_complete": complete,
                    "error": error, "piece_capacity": self.piece_bytes, "part_count": self.count,
                    "total_bytes": self.total, "concatenated_sha256": self.full_sha.hexdigest(),
                    "parts": records, "join_order": [p["file"] for p in records]}
        (self.directory/"pythia_heat_cell_parts.json").write_text(json.dumps(manifest, indent=2)+"\n")
        return manifest


def archive_paths(directory, sources, piece_bytes=3*1024*1024, count=16):
    output = SplitOutput(directory, piece_bytes, count)
    complete, error = False, None
    try:
        with tarfile.open(fileobj=output, mode="w|gz") as archive:
            for path in sources:
                path = Path(path)
                if path.exists():
                    archive.add(path, arcname=path.name, recursive=True)
        complete = True
    except Exception as exc:
        error = {"type": type(exc).__name__, "message": str(exc)}
    return output.finish(complete, error)

# Standalone transport only. Frozen scientific files are not modified.
import os
import subprocess
import sys
import time
import traceback

PAYLOAD_SHA = "ee4eca2b4f4817f6326b2d740848ea25313acdc85f8cd84c09cebd5e23ca87a4"
SCIENCE_MANIFEST_SHA = "bdf6e5b6f8ffc01ff256b0690f38be54372c68ab902e9411b5ea4c4a079ff937"

def main():
    root = Path.cwd()
    start = time.perf_counter()
    marker = root/"PYTHIA_WRAPPER_STARTED.json"
    with marker.open("x") as f:
        json.dump({"payload_sha256": PAYLOAD_SHA, "scientific_runs_requested": 1}, f)
    work = root/"pythia_heat_cell_payload"
    report = {"schema": "hepta.pythia.private-wrapper.v2", "payload_sha256": PAYLOAD_SHA,
              "scientific_invocations": 0, "cwd": str(root), "status": "starting"}
    stdout, stderr, code = b"", b"", 1
    try:
        payload = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])/"pythia_heat_cell_frozen.tar.gz"
        if hashlib.sha256(payload.read_bytes()).hexdigest() != PAYLOAD_SHA:
            raise ValueError("private input hash mismatch")
        work.mkdir(exist_ok=False)
        total = 0
        with tarfile.open(payload, "r:gz") as archive:
            for member in archive:
                destination = work/member.name
                if not member.isfile() or not destination.resolve().is_relative_to(work.resolve()):
                    raise ValueError("unsafe frozen member")
                total += member.size
                if member.size > 3*1024*1024 or total > 1024*1024:
                    raise ValueError("frozen payload admission size")
                destination.parent.mkdir(parents=True, exist_ok=True)
                with destination.open("xb") as f:
                    f.write(archive.extractfile(member).read())
        manifest = work/"FROZEN_MANIFEST.json"
        if hashlib.sha256(manifest.read_bytes()).hexdigest() != SCIENCE_MANIFEST_SHA:
            raise ValueError("scientific manifest hash mismatch")
        report["scientific_invocations"] = 1
        child = subprocess.run([sys.executable, "-B", str(work/"run_once.py")], cwd=work,
                               capture_output=True, timeout=540, check=False)
        stdout, stderr, code = child.stdout, child.stderr, child.returncode
        report.update(status="child_completed", returncode=code)
    except subprocess.TimeoutExpired as exc:
        stdout, stderr, code = exc.stdout or b"", exc.stderr or b"", 124
        report.update(status="child_timeout_preserved", exception=str(exc))
    except Exception as exc:
        report.update(status="wrapper_failed_preserved", exception=type(exc).__name__+": "+str(exc),
                      traceback=traceback.format_exc())
    (root/"pythia_heat_cell_stdout.log").write_bytes(stdout)
    (root/"pythia_heat_cell_stderr.log").write_bytes(stderr)
    report["wrapper_seconds_before_archiving"] = time.perf_counter()-start
    (root/"pythia_heat_cell_execution.json").write_text(json.dumps(report, indent=2)+"\n")
    archive_start = time.perf_counter()
    result = archive_paths(root, [work, marker, root/"pythia_heat_cell_execution.json",
                                 root/"pythia_heat_cell_stdout.log", root/"pythia_heat_cell_stderr.log"])
    result["archive_wall_seconds"] = time.perf_counter()-archive_start
    result["wrapper_total_seconds"] = time.perf_counter()-start
    (root/"pythia_heat_cell_parts.json").write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps({"status": report["status"], "returncode": code,
                      "archive_complete": result["archive_complete"], "archive_bytes": result["total_bytes"]}))
    return code if result["archive_complete"] else 3

if __name__ == "__main__":
    sys.exit(main())
