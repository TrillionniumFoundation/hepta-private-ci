"""Retain and bind the actual Agentd qualification inputs for one owner profile.

The closure contains the supplied Python executable, not an operating-system
image. The isolated interpreter's standard-library prefix and platform are
recorded as host facts. No earlier preparation receipt substitutes for inspect.
"""

import base64
import copy
import hashlib
import json
import os
from pathlib import Path
import socket
import stat
import subprocess
import tempfile
import uuid


INPUT_ENV = "HEPTA_CANONICAL_GENERATION_QUALIFICATION_INPUT"
SHA_ENV = "HEPTA_CANONICAL_GENERATION_QUALIFICATION_SHA256"
SOCKET_ENV = "HEPTA_TEST_SOCKET_TMPDIR"
SCHEMA = "codex.hia.agentd-fixture-inputs.v1"
INPUT_SCHEMA = "hepta.canonical-generation-qualification-input.v1"
SCRIPTS = ("generation_tokenizer_artifact.py", "exact_tokenizer_artifact.py",
           "exact_tokenizer_pins.json")
ASSETS = ("config.json", "tokenizer.json", "tokenizer_config.json")
IDENTITY = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_uid", "st_gid",
            "st_size", "st_mtime_ns", "st_ctime_ns")
DIRECTORY_IDENTITY = ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid")
MAX_FILE = 64 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError("Agentd fixture " + message)


def identity(info, fields=IDENTITY):
    return [getattr(info, key) for key in fields]


def physical(path):
    path = Path(path)
    require(path.is_absolute() and ".." not in path.parts
            and all(not item.is_symlink() for item in (path, *path.parents)),
            "path must be physical and absolute: " + str(path))
    return path


def observe(path, expected=None, maximum=MAX_FILE):
    path = physical(path)
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
            and 0 < before.st_size <= maximum, "input is not a bounded independent file")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        require(identity(os.fstat(stream.fileno())) == identity(before), "descriptor changed")
        raw = stream.read(maximum + 1)
        require(identity(os.fstat(stream.fileno())) == identity(before), "input changed during read")
    require(identity(path.lstat()) == identity(before) and len(raw) == before.st_size,
            "input changed during observation")
    record = {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
              "mode": stat.S_IMODE(before.st_mode), "identity": identity(before)}
    if expected is not None:
        require(all(record[key] == value for key, value in expected.items()), "input pin mismatch")
    return raw, record


def object_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "JSON has a duplicate field")
        result[key] = value
    return result


def parse(raw):
    return json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=object_pairs,
                      parse_constant=lambda _: require(False, "JSON has a nonfinite value"))


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def sha(value):
    require(isinstance(value, str) and len(value) == 64 and value != "0" * 64
            and all(c in "0123456789abcdef" for c in value), "SHA256 is not canonical")
    return value


def directory_names(names):
    return {str(parent) for name in names for parent in Path(name).parents if str(parent) != "."}


def tree(root, files):
    root = physical(root)
    require(root.is_dir(), "inventory root is not a directory")
    directories = directory_names(files)
    observed = {}
    for path in (root, *sorted(root.rglob("*"))):
        name = str(path.relative_to(root))
        info = path.lstat()
        require((stat.S_ISDIR(info.st_mode) and (name == "." or name in directories))
                or (stat.S_ISREG(info.st_mode) and name in files and info.st_nlink == 1),
                "unexpected inventory entry: " + str(path))
        observed[name] = identity(info)
    require(set(observed) == {".", *files, *directories}, "incomplete input inventory")
    return {"path": str(root), "files": sorted(files), "entries": observed}


def input_document(raw, physical_paths=True):
    doc = parse(raw)
    require(isinstance(doc, dict) and set(doc) == {
        "schema", "qualification_only", "runtime", "selection", "binding", "assets"}
        and doc["schema"] == INPUT_SCHEMA and doc["qualification_only"] is True,
        "explicit qualification input is required")
    runtime, selection = doc["runtime"], doc["selection"]
    require(isinstance(runtime, dict) and set(runtime) == {
        "python", "python_sha256", "producer", "runtime_root", "artifact_root", "manifest"},
        "runtime fields differ")
    require(isinstance(selection, dict) and set(selection) == {
        "provider_id", "model", "revision", "manifest_sha256", "counting_profile_sha256"}
        and selection["provider_id"] == "qualification-real-engine"
        and selection["model"] == "synthetic-causal-bpe" and selection["revision"] == "1" * 40,
        "original qualification model differs")
    require(isinstance(doc["binding"], dict) and isinstance(doc["assets"], dict)
            and set(doc["assets"]) == set(ASSETS), "complete original three assets are required")
    for name in ("python", "producer", "runtime_root", "artifact_root", "manifest"):
        require(isinstance(runtime[name], str), "runtime path is not text")
        path = Path(runtime[name])
        require(path.is_absolute() and ".." not in path.parts, "runtime path is not absolute")
        if physical_paths:
            physical(path)
    sha(runtime["python_sha256"])
    sha(selection["manifest_sha256"])
    sha(selection["counting_profile_sha256"])
    for pin in doc["assets"].values():
        require(isinstance(pin, dict) and set(pin) == {"bytes", "sha256"}
                and type(pin["bytes"]) is int and 0 < pin["bytes"] <= 4 * 1024 * 1024,
                "asset pin differs")
        sha(pin["sha256"])
    return doc


def producer_environment(environment):
    temp = str(physical(environment["TMPDIR"]))
    return {"PATH": environment.get("PATH", os.defpath), "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
            "TMPDIR": temp, "TMP": temp, "TEMP": temp, "PYTHONDONTWRITEBYTECODE": "1"}


def inspect(doc, environment):
    runtime, selection = doc["runtime"], doc["selection"]
    command = [runtime["python"], "-I", "-S", "-B", runtime["producer"], "inspect"]
    for option, value in (("runtime-root", runtime["runtime_root"]),
                          ("artifact-root", runtime["artifact_root"]),
                          ("manifest", runtime["manifest"]),
                          ("manifest-sha256", selection["manifest_sha256"]),
                          ("provider-id", selection["provider_id"]),
                          ("model", selection["model"]), ("revision", selection["revision"]),
                          ("profile-sha256", selection["counting_profile_sha256"])):
        command.extend(["--" + option, value])
    result = subprocess.run(command, env=producer_environment(environment),
                            capture_output=True, timeout=40, check=True)
    require(not result.stderr and 0 < len(result.stdout) <= 16 * 1024,
            "current producer inspect output differs")
    require(parse(result.stdout) == doc["binding"], "current producer inspect binding differs")
    return result.stdout


def host_facts(python, environment):
    source = ("import json,sys,platform; print(json.dumps({"
              "'sys_version':sys.version,'sys_prefix':sys.prefix,"
              "'sys_base_prefix':sys.base_prefix,'sys_executable':sys.executable,"
              "'platform':platform.platform(),'machine':platform.machine(),"
              "'isolated':sys.flags.isolated,'no_site':sys.flags.no_site,"
              "'dont_write_bytecode':sys.dont_write_bytecode},sort_keys=True))")
    result = subprocess.run([python, "-I", "-S", "-B", "-c", source],
                            env=producer_environment(environment), capture_output=True,
                            timeout=10, check=True)
    require(not result.stderr and 0 < len(result.stdout) <= 16 * 1024, "Python host probe differs")
    facts = parse(result.stdout)
    require(facts["isolated"] == facts["no_site"] == 1 and facts["dont_write_bytecode"] is True,
            "Python isolation flags differ")
    return result.stdout


def protected_directory(path):
    path = physical(path)
    records = {}
    for current in (path, *path.parents):
        info = current.lstat()
        require(stat.S_ISDIR(info.st_mode) and info.st_uid in {0, os.geteuid()},
                "socket ancestry has a foreign owner")
        require(not info.st_mode & 0o022 or (info.st_uid == 0 and info.st_mode & stat.S_ISVTX),
                "socket ancestry is writable")
        records[str(current)] = identity(info, DIRECTORY_IDENTITY)
    info = path.lstat()
    require(info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o700,
            "socket directory must be private mode 0700")
    return records


def prepare_socket(environment):
    temp = physical(environment["TMPDIR"])
    require(temp.is_dir(), "TMPDIR is not a directory")
    base = Path(environment.get(SOCKET_ENV, str(temp)))
    protected_directory(base)
    require(base.stat().st_dev == temp.stat().st_dev, "socket base is on a different filesystem")
    directory = Path(tempfile.mkdtemp(prefix="ad-", dir=base))
    directory.chmod(0o700)
    # Exercise the native capture fixture's complete, longest pathname, using
    # its real compact agent key and a conservative eight-character temp suffix.
    probe = Path(tempfile.mkdtemp(prefix="ncap", dir=directory))
    run = probe / "fleet/run"
    run.mkdir(parents=True, mode=0o700)
    observer = probe / "observer-timeout"
    observer.mkdir(mode=0o700)
    key = base64.b32encode(uuid.UUID("00000000-0000-4000-8000-000000000032").bytes).decode().lower().rstrip("=")
    paths = [run / ("a" + key + "." + suffix) for suffix in ("ctl", "mx", "app")]
    paths.append(observer / "observer.sock")
    for path in paths:
        require(len(os.fsencode(path)) <= 103, "socket path is too long; provide a shorter " + SOCKET_ENV)
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as server:
            server.bind(str(path))
        path.unlink()
    for path in (run, run.parent, observer, probe):
        path.rmdir()
    return {"path": str(directory), "base": str(base), "temp": str(temp),
            "ancestors": protected_directory(directory),
            "temp_identity": identity(temp.lstat(), DIRECTORY_IDENTITY),
            "probe_paths": list(map(str, paths)), "successful_binds": len(paths),
            "maximum_socket_path_bytes": 103, "fixture_random_suffix_characters": 8}


def copy_input(raw, path, executable=False):
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
    path.chmod(0o500 if executable else 0o400)
    return observe(path)[1]


def prepare(repo, environment, output, prefix):
    require(environment.get(INPUT_ENV) and environment.get(SHA_ENV), "canonical input and SHA256 are required")
    repo, output = physical(repo), physical(output)
    raw, initial = observe(environment[INPUT_ENV], {"sha256": sha(environment[SHA_ENV])}, 16 * 1024)
    original = input_document(raw)
    runtime, selection = original["runtime"], original["selection"]
    archive = output / "agentd-fixture-inputs" / prefix
    archive.parent.mkdir(mode=0o700, exist_ok=True)
    archive.mkdir(mode=0o700)
    originals, copies = {"original-input.json": initial}, {}
    copies["original-input.json"] = copy_input(raw, archive / "original-input.json")

    def retain(name, source, expected=None, maximum=MAX_FILE):
        payload, record = observe(source, expected, maximum)
        originals[name] = record
        copies[name] = copy_input(payload, archive / name, name == "python")
        return payload

    python = retain("python", runtime["python"], {"sha256": runtime["python_sha256"]})
    require(originals["python"]["mode"] & 0o111 and python, "Python input is not executable")
    producer = physical(runtime["producer"])
    require(producer.name == SCRIPTS[0], "producer filename differs")
    for script in SCRIPTS:
        current, record = observe(repo / "scripts" / script, maximum=128 * 1024)
        originals["source/" + script] = record
        retain("scripts/" + script, producer.with_name(script),
               {"bytes": len(current), "sha256": record["sha256"]}, 128 * 1024)
    pins = parse((archive / "scripts" / SCRIPTS[2]).read_bytes())
    runtime_files = pins["runtime_files"]
    require(pins["schema"] == "hepta.exact-tokenizer-pins.v1"
            and isinstance(runtime_files, dict) and len(runtime_files) == 25,
            "current runtime pin population differs")
    for name, pin in runtime_files.items():
        require(name.startswith("tokenizers/") and ".." not in Path(name).parts,
                "runtime pin path differs")
        retain("runtime/" + name, Path(runtime["runtime_root"]) / name, pin)
    manifest = parse(retain("manifest.json", runtime["manifest"],
                            {"sha256": selection["manifest_sha256"]}, 16 * 1024))
    require(manifest["assets"] == original["assets"], "manifest asset pins differ")
    for name, pin in original["assets"].items():
        retain("assets/" + name, Path(runtime["artifact_root"]) / name, pin, 4 * 1024 * 1024)
    artifact_names = set(ASSETS)
    if Path(runtime["manifest"]).is_relative_to(runtime["artifact_root"]):
        artifact_names.add(str(Path(runtime["manifest"]).relative_to(runtime["artifact_root"])))
    inventories = [tree(runtime["runtime_root"], runtime_files), tree(runtime["artifact_root"], artifact_names)]
    copies["inspect-original.json"] = copy_input(inspect(original, environment), archive / "inspect-original.json")
    derived = copy.deepcopy(original)
    derived["runtime"].update(python=str(archive / "python"),
        producer=str(archive / "scripts" / SCRIPTS[0]), runtime_root=str(archive / "runtime"),
        artifact_root=str(archive / "assets"), manifest=str(archive / "manifest.json"))
    copies["input.json"] = copy_input(encoded(derived), archive / "input.json")
    require(copies["input.json"]["bytes"] <= 16 * 1024, "retained input exceeds consumer bound")
    copies["inspect-frozen.json"] = copy_input(inspect(derived, environment), archive / "inspect-frozen.json")
    copies["python-host.json"] = copy_input(host_facts(derived["runtime"]["python"], environment),
                                            archive / "python-host.json")
    socket_record = prepare_socket(environment)
    for directory in sorted((p for p in archive.rglob("*") if p.is_dir()), reverse=True):
        directory.chmod(0o500)
    archive.chmod(0o500)
    record = {"schema": SCHEMA, "qualification_only": True,
              "original_environment": {INPUT_ENV: environment[INPUT_ENV], SHA_ENV: environment[SHA_ENV]},
              "environment": {INPUT_ENV: str(archive / "input.json"),
                              SHA_ENV: copies["input.json"]["sha256"], SOCKET_ENV: socket_record["path"]},
              "archive_root": str(archive), "archive_relative": str(archive.relative_to(output)),
              "source_root": str(repo), "originals": originals, "files": copies,
              "inventories": inventories, "archive_inventory": tree(archive, copies),
              "socket": socket_record, "pinned_input_files": 34,
              "host_scope": "Python executable retained; standard library and operating system are host facts"}
    environment.update(record["environment"])
    recheck(record, environment)
    return record


def runtime_snapshot(record):
    return {"schema": SCHEMA, "environment": record["environment"],
            "files": {value["path"]: value["identity"] for value in record["files"].values()},
            "archive": record["archive_inventory"], "socket": record["socket"]}


def recheck(record, environment):
    require(record.get("schema") == SCHEMA and record.get("qualification_only") is True,
            "support receipt differs")
    require(all(environment.get(key) == value for key, value in record["environment"].items()),
            "runtime environment changed")
    for expected in (*record["originals"].values(), *record["files"].values()):
        require(observe(expected["path"])[1] == expected, "physical input changed")
    for expected in (*record["inventories"], record["archive_inventory"]):
        require(tree(expected["path"], expected["files"]) == expected, "input inventory changed")
    socket_record = record["socket"]
    require(protected_directory(socket_record["path"]) == socket_record["ancestors"]
            and identity(physical(socket_record["temp"]).lstat(), DIRECTORY_IDENTITY) == socket_record["temp_identity"]
            and Path(socket_record["path"]).stat().st_dev == Path(socket_record["temp"]).stat().st_dev,
            "socket physical identity changed")
    return {"schema": SCHEMA, "inputs_unchanged": True, "qualification_only": True,
            "environment": record["environment"], "originals": record["originals"],
            "files": record["files"], "archive_inventory": record["archive_inventory"],
            "inventories": record["inventories"], "socket": socket_record}


def replay(root, record, post):
    require(record.get("schema") == SCHEMA and record.get("qualification_only") is True
            and post == {key: record[key] for key in ("schema", "qualification_only", "environment",
                "originals", "files", "archive_inventory", "inventories", "socket")} | {"inputs_unchanged": True},
            "transported input posthash differs")
    relative = Path(record["archive_relative"])
    require(not relative.is_absolute() and ".." not in relative.parts
            and len(relative.parts) == 2 and relative.parts[0] == "agentd-fixture-inputs",
            "transported archive location differs")
    archive = physical(Path(root) / relative)
    require(record["archive_inventory"]["path"] == record["archive_root"], "archive root differs")
    loaded = {}
    for name, expected in record["files"].items():
        require(not Path(name).is_absolute() and ".." not in Path(name).parts
                and expected["path"] == str(Path(record["archive_root"]) / name), "archive member path differs")
        payload, current = observe(archive / name)
        require(all(current[key] == expected[key] for key in ("bytes", "sha256", "mode")),
                "transported input bytes changed: " + name)
        loaded[name] = payload
    tree(archive, loaded)
    original = input_document(loaded["original-input.json"], physical_paths=False)
    derived = input_document(loaded["input.json"], physical_paths=False)
    expected_derived = copy.deepcopy(original)
    old_archive = Path(record["archive_root"])
    expected_derived["runtime"].update(python=str(old_archive / "python"),
        producer=str(old_archive / "scripts" / SCRIPTS[0]), runtime_root=str(old_archive / "runtime"),
        artifact_root=str(old_archive / "assets"), manifest=str(old_archive / "manifest.json"))
    require(derived == expected_derived, "retained input changed more than its frozen paths")
    pins = parse(loaded["scripts/" + SCRIPTS[2]])
    runtime_files = pins["runtime_files"]
    expected_names = {"original-input.json", "input.json", "python", "manifest.json",
                      "inspect-original.json", "inspect-frozen.json", "python-host.json",
                      *("scripts/" + name for name in SCRIPTS),
                      *("assets/" + name for name in ASSETS),
                      *("runtime/" + name for name in runtime_files)}
    require(pins["schema"] == "hepta.exact-tokenizer-pins.v1" and len(runtime_files) == 25
            and set(loaded) == expected_names and record["pinned_input_files"] == 34,
            "transported closure is incomplete")
    origin_names = expected_names - {"input.json", "inspect-original.json", "inspect-frozen.json", "python-host.json"}
    require(set(record["originals"]) == origin_names | {"source/" + name for name in SCRIPTS},
            "original input closure is incomplete")
    for name in origin_names:
        require(all(record["files"][name][key] == record["originals"][name][key]
                    for key in ("bytes", "sha256")), "frozen input differs from its original")
    for name in SCRIPTS:
        source = record["originals"]["source/" + name]
        require(source["path"] == str(Path(record["source_root"]) / "scripts" / name)
                and all(source[key] == record["files"]["scripts/" + name][key]
                        for key in ("bytes", "sha256")), "current source binding differs")
    manifest = parse(loaded["manifest.json"])
    require(manifest["assets"] == original["assets"], "transported manifest assets differ")
    for name, pin in {**{"runtime/" + name: pin for name, pin in runtime_files.items()},
                      **{"assets/" + name: pin for name, pin in original["assets"].items()}}.items():
        require(all(record["files"][name][key] == pin[key] for key in ("bytes", "sha256")),
                "transported pinned population differs")
    require(record["files"]["python"]["sha256"] == original["runtime"]["python_sha256"]
            and record["files"]["manifest.json"]["sha256"] == original["selection"]["manifest_sha256"]
            and record["original_environment"] == {
                INPUT_ENV: record["originals"]["original-input.json"]["path"],
                SHA_ENV: record["files"]["original-input.json"]["sha256"]}
            and record["environment"] == {INPUT_ENV: str(old_archive / "input.json"),
                SHA_ENV: record["files"]["input.json"]["sha256"], SOCKET_ENV: record["socket"]["path"]},
            "transported input environment differs")
    require(parse(loaded["inspect-original.json"]) == parse(loaded["inspect-frozen.json"]) == original["binding"],
            "transported current producer observation differs")
    facts = parse(loaded["python-host.json"])
    require(facts["isolated"] == facts["no_site"] == 1 and facts["dont_write_bytecode"] is True
            and record["socket"]["successful_binds"] == len(record["socket"]["probe_paths"]) == 4,
            "transported host probe differs")
    return {"pinned_input_files": 34, "retained_files": len(loaded), "qualification_only": True}


# Embedded in the hash-bound nextest wrapper. Full byte checks occur at prepare
# and posthash; each invocation additionally observes the exact frozen inodes,
# the complete archive population and the protected socket directory.
RUNTIME_CHECK = r'''
fixture=data["fixture_inputs"]
require(fixture["schema"]=="codex.hia.agentd-fixture-inputs.v1","Agentd fixture schema changed")
fields=("st_dev","st_ino","st_mode","st_nlink","st_uid","st_gid","st_size","st_mtime_ns","st_ctime_ns")
for path,expected in fixture["files"].items():
    p=Path(path)
    require(p.is_absolute() and all(not part.is_symlink() for part in (p,*p.parents)),"Agentd fixture path changed")
    require([getattr(p.lstat(),key) for key in fields]==expected,"Agentd fixture physical input changed")
archive=fixture["archive"]
root=Path(archive["path"])
observed={str(p.relative_to(root)):[getattr(p.lstat(),key) for key in fields] for p in (root,*root.rglob("*"))}
require(observed==archive["entries"],"Agentd fixture archive population changed")
for path,expected in fixture["socket"]["ancestors"].items():
    p=Path(path)
    require(not p.is_symlink() and [getattr(p.lstat(),key) for key in ("st_dev","st_ino","st_mode","st_uid","st_gid")]==expected,"Agentd fixture socket ancestry changed")
require(all(data["bindings"].get(key)==value for key,value in fixture["environment"].items()),"Agentd fixture runtime binding changed")
'''
