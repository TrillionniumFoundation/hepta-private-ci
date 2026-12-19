import hashlib, io, json, os, pathlib, resource, signal, stat, sys, time, urllib.error, urllib.parse, urllib.request, zipfile, zlib
ROOT = pathlib.Path("/Users/qianqi/HeptaRuntimeTasks/ndu-rollover-original-50410430082-v1")
EXPECTED_SIZE = 1886627
EXPECTED_SHA = "914988d53c39cd90603d61bd69c7f9660f1a92b31771ebc5cd52e9044efe7fab"
def fail_timeout(*_):
    raise TimeoutError("pure reception 60-second deadline")
def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}
signal.signal(signal.SIGALRM, fail_timeout)
signal.alarm(60)
resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
resource.setrlimit(resource.RLIMIT_FSIZE, (64 * 1024**2, 64 * 1024**2))
if sys.platform != "darwin": raise ValueError("fixed ordinary Mac data reader")
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
start = time.monotonic()
request_raw = sys.stdin.buffer.readline(16385)
if not request_raw.endswith(b"\n") or len(request_raw) > 16384:
    raise ValueError("bounded complete one-line request")
request = json.loads(request_raw)
if set(request) != {"source_zip", "source_version"}:
    raise ValueError("fixed existing archive input")
source_zip = pathlib.Path(request["source_zip"])
if str(source_zip) != "/private/tmp/hepta-ndu-rollover-reception-4vj5ahpx/artifact.zip" or source_zip.resolve() != source_zip:
    raise ValueError("original canonical archive")
if request["source_version"] != "16777232:757367157:1886627:1797645999104328978:1797645999104588102":
    raise ValueError("original archive version")
ROOT.mkdir(mode=0o700, parents=True, exist_ok=False)
(ROOT / "originals").mkdir()
report = {"schema": "hepta.rollover-original-artifact.reception.v1", "run_id": 50410430082,
          "artifact_id": 17282666363, "expected_zip_bytes": EXPECTED_SIZE,
          "expected_zip_sha256": EXPECTED_SHA, "members": [], "passed": False,
          "science_or_candidate_execution": False, "address_space_limit_enforced": False,
          "memory_scope": "fixed ZIP identity and bounded member bytes; no OS physical-memory bound"}
try:
    with os.fdopen(os.open(source_zip, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        before = os.fstat(stream.fileno())
        version = lambda s: ":".join(str(x) for x in (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns))
        if not stat.S_ISREG(before.st_mode) or version(before) != request["source_version"]:
            raise ValueError("original archive descriptor")
        raw = stream.read(EXPECTED_SIZE + 1)
        if version(os.fstat(stream.fileno())) != request["source_version"]:
            raise ValueError("original archive changed")
    report["source_zip"] = str(source_zip)
    report["source_version"] = request["source_version"]
    report["http_requests"] = 0
    report["origin"] = "previous successful normal GitHub artifact download; ROOT H job 1a28c0cffa5-774e-6eb5; request digest 651f65d587f3412669fa14fae046bab248d183023cba9e8041e3934b594a11ab"
    with (ROOT / "original_artifact.zip").open("xb") as stream:
        stream.write(raw)
    report["zip_identity"] = identity(raw)
    if len(raw) != EXPECTED_SIZE or report["zip_identity"]["sha256"] != EXPECTED_SHA:
        raise ValueError("original platform ZIP identity")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        if len(infos) > 1024 or len({i.filename for i in infos}) != len(infos):
            raise ValueError("bounded unique ZIP members")
        if sum(i.file_size for i in infos) > 16 * 1024**2:
            raise ValueError("uncompressed cap")
        for info in infos:
            path = pathlib.PurePosixPath(info.filename)
            if not info.filename or path.is_absolute() or ".." in path.parts or "\\" in info.filename or "\0" in info.filename:
                raise ValueError("ZIP member path")
            mode = (info.external_attr >> 16) & 0xFFFF
            if stat.S_ISLNK(mode) or info.flag_bits & 1 or info.file_size > 8 * 1024**2:
                raise ValueError("ZIP member type or size")
            dest = ROOT / "originals" / path
            if info.is_dir():
                dest.mkdir(parents=True, exist_ok=True)
                continue
            data = archive.read(info)
            crc = zlib.crc32(data) & 0xFFFFFFFF
            if len(data) != info.file_size or crc != info.CRC:
                raise ValueError("full member size/CRC")
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as stream:
                stream.write(data)
            report["members"].append({"path": info.filename, **identity(data), "crc32": "%08x" % crc,
                                      "compressed_bytes": info.compress_size, "crc_verified": True})
        report["central_directory_entries"] = len(infos)
        report["file_members"] = len(report["members"])
        report["uncompressed_file_bytes"] = sum(i["bytes"] for i in report["members"])
        report["all_member_crc_verified"] = True
    report["passed"] = True
except BaseException as error:
    report["error_type"] = type(error).__name__
    report["error"] = str(error) if not isinstance(error, urllib.error.URLError) else type(error).__name__
finally:
    report["elapsed_seconds"] = time.monotonic() - start
    report["resource_usage"] = {k: getattr(resource.getrusage(resource.RUSAGE_SELF), k) for k in ("ru_utime", "ru_stime", "ru_maxrss")}
    (ROOT / "RECEPTION.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    signal.alarm(0)
print(json.dumps({k: report.get(k) for k in ("passed", "zip_identity", "file_members", "uncompressed_file_bytes", "error")}), flush=True)
raise SystemExit(0 if report["passed"] else 1)
