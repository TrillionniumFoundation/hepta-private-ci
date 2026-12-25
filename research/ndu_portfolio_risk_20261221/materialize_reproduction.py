import argparse
import ast
import base64
import hashlib
import io
import json
from pathlib import Path
import tarfile
import zipfile


MAX_BYTES = 32 * 1024 * 1024


def filename(name):
    if not isinstance(name, str) or not name or Path(name).name != name or name in (".", ".."):
        raise ValueError("Expected one ordinary filename")
    return name


def verified_files(directory):
    manifest = json.loads((directory / "MANIFEST.json").read_text())
    if manifest["schema"] != "hepta.ndu.portfolio-reproduction.v1":
        raise ValueError("Unknown reproduction manifest schema")
    captured = {}
    for name, expected in manifest["files"].items():
        path = directory / filename(name)
        if not path.is_file() or path.is_symlink() or path.stat().st_size > MAX_BYTES:
            raise ValueError("Invalid or oversized evidence file")
        payload = path.read_bytes()
        if len(payload) != expected["bytes"] or hashlib.sha256(payload).hexdigest() != expected["sha256"]:
            raise ValueError("Changed evidence: " + name)
        captured[name] = payload
    return manifest, captured


def bundled_source(code):
    payloads = []
    for statement in ast.parse(code.decode("utf-8")).body:
        if not isinstance(statement, ast.Assign) or not isinstance(statement.value, ast.Call):
            continue
        function = statement.value.func
        if not (isinstance(function, ast.Attribute) and function.attr == "b64decode"
                and isinstance(function.value, ast.Name) and function.value.id == "base64"):
            continue
        if any(isinstance(target, ast.Name) and target.id == "payload" for target in statement.targets):
            payloads.append(base64.b64decode(ast.literal_eval(statement.value.args[0]), validate=True))
    if len(payloads) != 1:
        raise ValueError("Expected exactly one static source bundle")
    captured = {}
    total = 0
    with zipfile.ZipFile(io.BytesIO(payloads[0])) as archive:
        members = archive.infolist()
        if len(members) > 64:
            raise ValueError("Too many source members")
        for member in members:
            name = filename(member.filename)
            total += member.file_size
            if name in captured or member.is_dir() or total > MAX_BYTES:
                raise ValueError("Duplicate, directory or oversized source member")
            captured[name] = archive.read(member)
    return captured


def checked_manifest(captured, name):
    manifest = json.loads(captured[name])
    for member, expected in manifest["files"].items():
        payload = captured[filename(member)]
        if len(payload) != expected["bytes"] or hashlib.sha256(payload).hexdigest() != expected["sha256"]:
            raise ValueError("Changed bundled input or source: " + member)
    return manifest


def unpack_archive(payload, destination):
    captured = {}
    total = 0
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as archive:
        members = archive.getmembers()
        if len(members) > 512:
            raise ValueError("Too many output members")
        for member in members:
            relative = Path(member.name)
            if relative.is_absolute() or ".." in relative.parts or not (member.isdir() or member.isfile()):
                raise ValueError("Unsafe output archive member")
            if member.isdir():
                continue
            total += member.size
            if str(relative) in captured or total > MAX_BYTES:
                raise ValueError("Duplicate or oversized output member")
            with archive.extractfile(member) as stream:
                captured[str(relative)] = stream.read()
    destination.mkdir(exist_ok=False)
    for relative, content in captured.items():
        path = destination / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(content)
    return len(captured)


def materialize(directory, destination):
    if destination.exists():
        raise ValueError("Extraction destination must be absent")
    manifest, files = verified_files(directory)
    base = manifest["cohorts"]["v2"]
    parent_source = bundled_source(files[base["runner"]])
    parent_manifest = checked_manifest(parent_source, "INPUT_MANIFEST.json")
    destination.mkdir(parents=True, exist_ok=False)
    records = []
    labels = ("v2", *(label for label in manifest["cohorts"] if label != "v2"))
    for label in labels:
        cohort = manifest["cohorts"][label]
        filename(label)
        sources = dict(parent_source)
        if label != "v2":
            extra = bundled_source(files[cohort["runner"]])
            if set(extra) & set(sources):
                raise ValueError("Overlapping source names")
            followup_manifest = checked_manifest(extra, "FOLLOWUP_MANIFEST.json")
            if followup_manifest["parent_manifest_sha256"] != hashlib.sha256(parent_source["INPUT_MANIFEST.json"]).hexdigest():
                raise ValueError("Wrong parent input manifest")
            parent_result = (destination / "v2" / "training" / "RESULT.json").read_bytes()
            if followup_manifest["parent_training_result_sha256"] != hashlib.sha256(parent_result).hexdigest():
                raise ValueError("Wrong parent training result")
            sources.update(extra)
        cohort_directory = destination / label
        output_count = unpack_archive(files[cohort["archive"]], cohort_directory)
        source_directory = cohort_directory / "pilot_source"
        source_directory.mkdir(exist_ok=False)
        for name, payload in sources.items():
            with (source_directory / filename(name)).open("xb") as stream:
                stream.write(payload)
        records.append(dict(cohort=label, output_files=output_count, source_files=len(sources)))
    return dict(verified=True, executed_artifact_code=False, cohorts=records,
                parent_files=len(parent_manifest["files"]), hashed_files=len(files))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--directory", type=Path, default=Path(__file__).parent / "repro")
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    print(json.dumps(materialize(arguments.directory, arguments.output), indent=2))
