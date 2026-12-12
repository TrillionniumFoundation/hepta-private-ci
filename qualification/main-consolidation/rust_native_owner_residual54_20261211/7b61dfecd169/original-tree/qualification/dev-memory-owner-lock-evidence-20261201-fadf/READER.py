import base64, hashlib, io, json, os, stat, sys, tempfile, urllib.request, zipfile
from pathlib import Path, PurePosixPath

def require(value, message):
    if not value:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def parse(raw):
    def unique(pairs):
        value = {}
        for k, v in pairs:
            require(k not in value, "duplicate JSON key")
            value[k] = v
        return value
    return json.loads(raw, object_pairs_hook=unique)

request = parse(sys.stdin.read())
require(request["artifact"] == 15487909347, "wrong artifact input")
directory = Path(tempfile.mkdtemp(prefix="hepta-owner-lock-15487909347-fadf-")).resolve()
os.chmod(directory, 0o700)
with (directory / "READER.py").open("x") as stream:
    stream.write(request["reader_source"])
with (directory / "SOURCE_GIT_INPUT.json").open("x") as stream:
    json.dump(request["git_input"], stream, indent=2)
print(json.dumps({"status": "started", "output": str(directory)}), flush=True)
try:
    # This purpose-built URL comes from the authorized GitHub artifact tool.
    # No GitHub token, Authorization header, shell, or credential probe is used.
    require(request["url"].startswith("https://"), "expected HTTPS artifact URL")
    try:
        with urllib.request.urlopen(urllib.request.Request(request["url"]), timeout=60) as response:
            raw = response.read(787969)
    except Exception:
        raise ValueError("fixed archive download failed; signed URL omitted") from None
    require(len(raw) == 787968 and sha(raw) ==
            "96c644e817d55b201541326ee49632fb81ffa47e91684d7c690e4fa50a9c5692",
            "original archive byte identity differs")
    with (directory / "ORIGINAL.zip").open("xb") as stream:
        stream.write(raw)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        require(len(infos) == 270 and len({x.filename for x in infos}) == 270,
                "original member count or uniqueness differs")
        require(sum(x.file_size for x in infos) <= 32 * 1024 * 1024, "expanded archive exceeds bound")
        for info in infos:
            path = PurePosixPath(info.filename)
            require(not info.is_dir() and not path.is_absolute() and
                    path.as_posix() == info.filename and
                    not any(p in {"", ".", ".."} for p in path.parts) and
                    stat.S_IFMT(info.external_attr >> 16) in {0, stat.S_IFREG},
                    "invalid original member")
        members = {x.filename: archive.read(x) for x in infos}
    manifest = parse(members["MANIFEST.json"])
    require(len(manifest) == 269 and set(manifest) == set(members) - {"MANIFEST.json"},
            "original manifest coverage differs")
    for name, identity in manifest.items():
        require(len(members[name]) == identity["bytes"] and
                sha(members[name]) == identity["sha256"], "original manifest byte mismatch")
    source = parse(members["SOURCE.json"])
    require(source["commit"] == "9b4818f8561d48cb6e16ef30d59c4ddad1bcf1ab" and
            source["tree"] == "234f74cc5374598c6531dfecf79cd7188bc822c0" and
            source["product"] == "f641cc8c7e154c2298b2229da0c6a55d79d2e752",
            "source epoch differs")
    supplied = request["git_input"]
    require(supplied["tree"] == source["tree"] and supplied["truncated"] is False and
            supplied["full_tree_entries"] == 12726, "actual Git tree input differs")
    git = {x["path"]: x for x in supplied["selected"]}
    require(len(git) == len(supplied["selected"]) == len(source["files"]) == 243 and
            set(git) == set(source["files"]), "selected source set differs")
    require({name for name in members if name.startswith("SOURCE_BEFORE/")} ==
            {"SOURCE_BEFORE/" + name for name in git}, "source coverage differs")
    compared = []
    for path, identity in source["files"].items():
        data = members["SOURCE_BEFORE/" + path]
        require(len(data) == identity["bytes"] == git[path]["size"] and
                sha(data) == identity["sha256"] and blob(data) == git[path]["sha"],
                "source raw bytes differ from original manifest or actual Git tree")
        compared.append(dict(path=path, bytes=len(data), sha256=sha(data), git_blob=blob(data)))
    execution = parse(members["EXECUTION.json"])
    names = ["just-version", "bazel-version", "source-fmt", "bazel-lock-update",
             "bazel-lock-check", "new-binary-query", "diff-check"]
    require(execution["status"] == "completed" and execution["native_tests_run"] is False and
            execution["model_evaluation_run"] is False and not execution["preservation_errors"],
            "original execution incomplete")
    require([x["name"] for x in execution["commands"]] == names, "command order differs")
    for result in execution["commands"]:
        name = result["name"]
        intent = parse(members["logs/" + name + ".intent.json"])
        require(result["exit_code"] == 0 and
                parse(members["logs/" + name + ".json"]) == result and
                intent["name"] == name and intent["argv"] == result["argv"],
                "original command intent/result differs")
    old, new = members["SOURCE_BEFORE/MODULE.bazel.lock"], members["MODULE.bazel.lock"]
    unchanged = old == new
    require(bool(members["SOURCE_DIFF.patch"]) == (not unchanged), "lock diff and bytes disagree")
    require(members["SOURCE_STATUS.txt"] == (b"" if unchanged else b" M MODULE.bazel.lock\n"),
            "original source status differs")
    with (directory / "GENERATED_MODULE.bazel.lock").open("xb") as stream:
        stream.write(new)
    with (directory / "EXECUTION.json").open("xb") as stream:
        stream.write(members["EXECUTION.json"])
    report = dict(status="verified", run=46647328591, job=142641929021, artifact=15487909347,
                  original_zip=dict(bytes=len(raw), sha256=sha(raw), git_blob=blob(raw)),
                  members=270, manifest=269, compared_sources=compared,
                  original_lock=blob(old), generated_lock=blob(new), lock_unchanged=unchanged,
                  commands=execution["commands"], reader=blob(request["reader_source"].encode()),
                  original_tree=supplied["tree"], normalized_git_tree_metadata_sha256=supplied["tree_metadata_sha256"],
                  source_scope="All raw SOURCE_BEFORE bytes matched the pinned full Git tree; no independent source blob download.",
                  native_or_model_or_archive_code_execution=False)
    encoded = (json.dumps(report, indent=2) + "\n").encode()
    with (directory / "READBACK.json").open("xb") as stream:
        stream.write(encoded)
    print(json.dumps(dict(status="verified", output=str(directory), zip=report["original_zip"],
                          readback=dict(bytes=len(encoded), sha256=sha(encoded), git_blob=blob(encoded)),
                          sources=len(compared), manifest=269, lock_unchanged=unchanged,
                          generated_lock=blob(new))), flush=True)
except BaseException as error:
    with (directory / "FAILURE.json").open("x") as stream:
        json.dump(dict(status="failed", type=type(error).__name__, message=str(error)), stream, indent=2)
    print(json.dumps(dict(status="failed", type=type(error).__name__, output=str(directory))), flush=True)
    raise
