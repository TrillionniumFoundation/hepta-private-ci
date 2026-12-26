import ast, hashlib, json, os, pathlib, platform, resource, sys, time, traceback, zipfile
ROOT = pathlib.Path("/home/qian-qi/work/ndu-natural400-shared-text-real8-29c21622-20261226-v1")
EXPECTED_PACKET = "f92c30087d84f1ab0ff333afff45a03d5259822bd553c7f2654d685c973caf7f"
START = time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
resource.setrlimit(resource.RLIMIT_AS, (768 * 2**20, 768 * 2**20))
resource.setrlimit(resource.RLIMIT_FSIZE, (32 * 2**20, 32 * 2**20))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
def create(path, raw):
    with path.open("xb", buffering=0) as out:
        view = memoryview(raw)
        while view:
            count = out.write(view)
            if count is None or count <= 0:
                raise OSError("No progress in create-only write")
            view = view[count:]
        os.fsync(out.fileno())
    actual = path.read_bytes()
    if actual != raw:
        raise OSError("Create-only readback mismatch: " + str(path))
    return {"bytes": len(raw), "sha256": sha(raw)}
raw_input = sys.stdin.buffer.read(2**20 + 1)
if len(raw_input) > 2**20:
    raise ValueError("Static input exceeds 1 MiB")
envelope = json.loads(raw_input)
packet_text = envelope["packet_text"]
packet_raw = packet_text.encode("utf-8")
if len(packet_raw) != 745360 or sha(packet_raw) != EXPECTED_PACKET:
    raise ValueError("Immutable packet mismatch")
packet = json.loads(packet_text)
if packet["owned_work_root"] != str(ROOT):
    raise ValueError("Wrong owned root")
ROOT.mkdir(exist_ok=False)
prep = ROOT / "preparation"
prep.mkdir()
status = 1
report = {"schema": "natural400.shared-text-real8.static-materialization.v1",
          "status": "FAILED", "source_packet_sha256": EXPECTED_PACKET,
          "source_packet_bytes": len(packet_raw), "packet_blob": "955f98a6784bd5d5bb03096c8e2f8bc67eb6f932",
          "host_observation": platform.node(), "platform": platform.platform(),
          "python": sys.version, "executable": sys.executable,
          "mode": "stdlib-only source materialization plus ast.parse and compile; no candidate import or execution",
          "candidate_imports": 0, "scientific_calls": 0, "solver_calls": 0, "bank_reads": 0,
          "qualification_calls": 0, "files": {}, "python_checks": [], "failures": []}
try:
    create(prep / "STATIC_INPUT.original.json", raw_input)
    create(prep / "SOURCE_PACKET.original.json", packet_raw)
    request = dict(envelope["request_without_stdin"])
    request["stdin"] = raw_input.decode("utf-8")
    create(prep / "OPERATOR_REQUEST.original.json", encoded(request))
    create(prep / "BUILDER.original.py", request["args"][-1].encode("utf-8"))
    report["limits"] = {name: list(resource.getrlimit(getattr(resource, name))) for name in
                        ("RLIMIT_CPU", "RLIMIT_AS", "RLIMIT_FSIZE", "RLIMIT_CORE")}
    source = ROOT / "frozen_source"
    source.mkdir()
    execution = source / "execution"
    execution.mkdir()
    for label, mapping, folder, manifest_name, expected_manifest, expected_count in (
        ("science", packet["science_files"], source, "SOURCE_MANIFEST.json", packet["science_manifest"], 74),
        ("executor", packet["executor_files"], execution, "EXECUTOR_MANIFEST.json", packet["executor_manifest"], 12)):
        if len(mapping) != expected_count:
            raise ValueError("Payload count mismatch")
        manifest_raw = mapping[manifest_name].encode("utf-8")
        if sha(manifest_raw) != expected_manifest:
            raise ValueError("Manifest identity mismatch")
        declared = json.loads(manifest_raw)["files"]
        if set(declared) != set(mapping) - {manifest_name}:
            raise ValueError("Manifest closure mismatch")
        if label == "science" and not (1 <= len(declared) <= 96):
            raise ValueError("Science member admission mismatch")
        total = 0
        for name in sorted(mapping):
            if pathlib.PurePosixPath(name).name != name or name in (".", "..") or "\\" in name:
                raise ValueError("Non-flat candidate filename")
            raw = mapping[name].encode("utf-8")
            if len(raw) > 262144:
                raise ValueError("Source member exceeds 262144 bytes")
            if name != manifest_name and declared[name] != {"bytes": len(raw), "sha256": sha(raw)}:
                raise ValueError("Manifest member mismatch")
            total += len(raw)
            relative = ("execution/" if label == "executor" else "") + name
            report["files"][relative] = create(folder / name, raw)
            if name.endswith(".py"):
                parsed = ast.parse(raw.decode("utf-8"), filename=str(folder / name), mode="exec")
                compile(parsed, str(folder / name), "exec", dont_inherit=True, optimize=0)
                report["python_checks"].append({"path": relative, "ast": "PASS", "compile_only": "PASS"})
            if time.monotonic() - START > 35:
                raise TimeoutError("Static-only cooperative deadline")
        if total > 2**20:
            raise ValueError("Source component exceeds 1 MiB")
        report[label + "_bytes"] = total
        report[label + "_manifest_sha256"] = expected_manifest
    report["payload_files"] = len(report["files"])
    report["python_files"] = len(report["python_checks"])
    report["status"] = "PASSED"
    status = 0
except BaseException as error:
    report["failures"].append({"type": type(error).__name__, "message": str(error),
                               "traceback": traceback.format_exc()})
    status = 1
report["elapsed_seconds"] = time.monotonic() - START
report["cpu_seconds"] = time.process_time()
try:
    create(prep / "STATIC_REPORT.json", encoded(report))
except BaseException as error:
    status = 1
    print("STATIC_REPORT_RETENTION_FAILURE " + repr(error), file=sys.stderr, flush=True)
try:
    index = {}
    for path in sorted(ROOT.rglob("*")):
        if path.is_file():
            raw = path.read_bytes()
            index[str(path.relative_to(ROOT))] = {"bytes": len(raw), "sha256": sha(raw)}
    create(prep / "STATIC_FILE_MANIFEST.json", encoded({"schema": "static-originals.v1", "files": index}))
    archive = ROOT / "STATIC_ORIGINALS.zip"
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as out:
        for path in sorted(ROOT.rglob("*")):
            if path.is_file() and path != archive:
                out.write(path, str(path.relative_to(ROOT)))
    with archive.open("rb") as inp:
        os.fsync(inp.fileno())
    with zipfile.ZipFile(archive) as inp:
        if inp.testzip() is not None:
            raise ValueError("Static archive CRC failure")
        expected_names = set(index) | {"preparation/STATIC_FILE_MANIFEST.json"}
        if set(inp.namelist()) != expected_names:
            raise ValueError("Static archive membership mismatch")
        for name in expected_names:
            if inp.read(name) != (ROOT / name).read_bytes():
                raise ValueError("Static archive byte mismatch")
    receipt = {"status": report["status"], "actual_exit_intent": status, "root": str(ROOT),
               "report": {"bytes": (prep / "STATIC_REPORT.json").stat().st_size,
                          "sha256": sha((prep / "STATIC_REPORT.json").read_bytes())},
               "archive": {"path": str(archive), "bytes": archive.stat().st_size,
                           "sha256": sha(archive.read_bytes()), "members": len(expected_names)},
               "source_files": len(report["files"]), "python_files": len(report["python_checks"]),
               "scientific_calls": 0, "candidate_imports": 0}
    create(prep / "STATIC_RECEIPT.json", encoded(receipt))
    print(json.dumps(receipt, sort_keys=True), flush=True)
except BaseException as error:
    status = 1
    print("STATIC_FINALIZATION_FAILURE " + repr(error), file=sys.stderr, flush=True)
sys.exit(status)
