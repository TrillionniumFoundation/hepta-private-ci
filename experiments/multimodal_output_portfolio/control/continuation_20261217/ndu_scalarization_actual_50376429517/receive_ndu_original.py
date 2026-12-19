import hashlib, io, json, pathlib, resource, signal, stat, sys, time, urllib.error, urllib.parse, urllib.request, zipfile, zlib
ROOT = pathlib.Path("/dev/shm/hepta-ndu-repo-audit-publication/ndu_actual_50376429517")
EXPECTED_SIZE = 2118106
EXPECTED_SHA = "97794b982c43036b047b0268129013a2b3cc9d2939c2b2ed3698b7defe5aa5a0"
def fail_timeout(*_):
    raise TimeoutError("pure reception 60-second deadline")
def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}
signal.signal(signal.SIGALRM, fail_timeout)
signal.alarm(60)
resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
resource.setrlimit(resource.RLIMIT_FSIZE, (64 * 1024**2, 64 * 1024**2))
resource.setrlimit(resource.RLIMIT_AS, (256 * 1024**2, 256 * 1024**2))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
start = time.monotonic()
request_raw = sys.stdin.buffer.readline(16385)
if not request_raw.endswith(b"\n") or len(request_raw) > 16384:
    raise ValueError("bounded complete one-line request")
request = json.loads(request_raw)
url = request["download_url"]
parts = urllib.parse.urlsplit(url)
if parts.scheme != "https" or parts.hostname != "sdmntpreastus3.oaiusercontent.com" or parts.username or parts.password:
    raise ValueError("fixed normal HTTPS artifact host")
ROOT.mkdir(parents=True, exist_ok=False)
(ROOT / "originals").mkdir()
report = {"schema": "hepta.ndu-original-artifact.reception.v1", "run_id": 50376429517,
          "artifact_id": 17264118884, "expected_zip_bytes": EXPECTED_SIZE,
          "expected_zip_sha256": EXPECTED_SHA, "members": [], "passed": False,
          "science_or_candidate_execution": False}
try:
    with urllib.request.urlopen(url, timeout=15) as response:
        if response.status != 200:
            raise ValueError("artifact HTTP status")
        raw = response.read(EXPECTED_SIZE + 1)
    with (ROOT / "original_artifact.zip").open("xb") as stream:
        stream.write(raw)
    report["zip_identity"] = identity(raw)
    if len(raw) != EXPECTED_SIZE or report["zip_identity"]["sha256"] != EXPECTED_SHA:
        raise ValueError("original platform ZIP identity")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        if len(infos) > 2048 or len({i.filename for i in infos}) != len(infos):
            raise ValueError("bounded unique ZIP members")
        if sum(i.file_size for i in infos) > 128 * 1024**2:
            raise ValueError("uncompressed cap")
        for info in infos:
            path = pathlib.PurePosixPath(info.filename)
            if not info.filename or path.is_absolute() or ".." in path.parts or "\\" in info.filename or "\0" in info.filename:
                raise ValueError("ZIP member path")
            mode = (info.external_attr >> 16) & 0xFFFF
            if stat.S_ISLNK(mode) or info.flag_bits & 1 or info.file_size > 32 * 1024**2:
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
