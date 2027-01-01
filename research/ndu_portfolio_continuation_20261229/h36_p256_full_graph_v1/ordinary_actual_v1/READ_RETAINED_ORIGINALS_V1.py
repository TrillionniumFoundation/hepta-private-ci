"""Read-only bounded retention check; never imports or calls tested modules."""
import base64, hashlib, io, json, os, resource, signal, stat, sys, time, zipfile
from pathlib import Path, PurePosixPath
BEGAN = time.monotonic()
def alarm(*args): raise TimeoutError("READBACK_30_SECONDS")
signal.signal(signal.SIGALRM, alarm)
signal.setitimer(signal.ITIMER_REAL, 30)
resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
resource.setrlimit(resource.RLIMIT_CPU, (15, 15))
resource.setrlimit(resource.RLIMIT_FSIZE, (2 << 20, 2 << 20))
os.umask(0o077)
def check():
    if time.monotonic() - BEGAN > 30: raise TimeoutError("READBACK_FINAL_DEADLINE")
def ident(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()}
def close_preserve(obj, first):
    if obj is not None:
        try: obj.close()
        except BaseException as error:
            if first is None: first = (error, error.__traceback__)
    return first
def read(path, limit):
    fd, first, data = None, None, bytearray()
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        s = os.fstat(fd)
        if not stat.S_ISREG(s.st_mode) or s.st_uid != os.getuid() or not 0 <= s.st_size <= limit:
            raise ValueError("OWNED_REGULAR_FILE_CAP")
        while len(data) <= limit:
            check()
            part = os.read(fd, min(65536, limit + 1 - len(data)))
            if not part: break
            data.extend(part)
        if len(data) != s.st_size or len(data) > limit: raise ValueError("READ_SIZE")
    except BaseException as error: first = (error, error.__traceback__)
    finally:
        if fd is not None:
            try: os.close(fd)
            except BaseException as error:
                if first is None: first = (error, error.__traceback__)
    if first is not None: raise first[0].with_traceback(first[1])
    return bytes(data)
def pairs(items):
    out = {}
    for key, value in items:
        if key in out: raise ValueError("DUPLICATE_JSON_KEY")
        out[key] = value
    return out
def parse(data): return json.loads(data, object_pairs_hook=pairs)
def member(z, info):
    stream, first, data = None, None, bytearray()
    try:
        stream = z.open(info)
        while len(data) <= info.file_size:
            check()
            block = stream.read(min(65536, info.file_size + 1 - len(data)))
            if not block: break
            data.extend(block)
        if len(data) != info.file_size: raise ValueError("ZIP_MEMBER_SIZE")
    except BaseException as error: first = (error, error.__traceback__)
    finally: first = close_preserve(stream, first)
    if first is not None: raise first[0].with_traceback(first[1])
    return bytes(data)
def main():
    run_path, output_path, error_path, report_path = map(Path, sys.argv[1:5])
    outer_exit, member_cap = int(sys.argv[5]), int(sys.argv[6])
    run_bytes = read(run_path, 262144); run = parse(run_bytes)
    if member_cap != run["bounds"]["archive_originals"] + 1 or member_cap not in (64, 96, 112, 115, 138, 144, 169):
        raise ValueError("EXACT_MEMBER_CAP")
    output = read(output_path, 4 << 20); errors = read(error_path, 512 << 10)
    first_line = output.split(b"\n", 1)[0]
    carrier = parse(first_line)
    if carrier["request_id"] != run["request_id"]: raise ValueError("REQUEST")
    a = carrier["archive"]
    if type(a) is not dict or type(a["data_base64"]) is not str: raise ValueError("NO_COMPLETE_ARCHIVE")
    if not 0 < a["archive_bytes"] <= 2 << 20 or len(a["data_base64"]) > 4 * (((2 << 20) + 2) // 3):
        raise ValueError("ZIP_CAP")
    zipped = base64.b64decode(a["data_base64"].encode("ascii"), validate=True)
    if len(zipped) != a["archive_bytes"] or hashlib.sha256(zipped).hexdigest() != a["archive_sha256"]:
        raise ValueError("CARRIER_ZIP_IDENTITY")
    zip_path = Path(run["host_root"]) / "ORDINARY_TEST_ORIGINALS.zip"
    if str(zip_path) != a["archive_path"] or read(zip_path, 2 << 20) != zipped: raise ValueError("LOCAL_ZIP_IDENTITY")
    z, first, contents, infos = None, None, {}, []
    try:
        z = zipfile.ZipFile(io.BytesIO(zipped), "r")
        infos = z.infolist()
        if len(infos) != a["members"] or not 1 <= len(infos) <= member_cap: raise ValueError("MEMBER_COUNT")
        if sum(x.file_size for x in infos) > 4 << 20: raise ValueError("EXPANDED_INCLUSIVE_CAP")
        for info in infos:
            rel = PurePosixPath(info.filename)
            if (info.filename in contents or info.is_dir() or rel.is_absolute() or ".." in rel.parts
                    or "\\" in info.filename or info.flag_bits & 1
                    or stat.S_ISLNK(info.external_attr >> 16) or not 0 <= info.file_size <= 2 << 20):
                raise ValueError("ZIP_MEMBER_DOMAIN")
            contents[info.filename] = member(z, info)
    except BaseException as error: first = (error, error.__traceback__)
    finally: first = close_preserve(z, first)
    if first is not None: raise first[0].with_traceback(first[1])
    manifest = parse(contents["ARCHIVE_MANIFEST.json"])
    originals = manifest["originals"]
    names = [r["path"] for r in originals]
    if len(set(names)) != len(names) or list(contents) != names + ["ARCHIVE_MANIFEST.json"]:
        raise ValueError("EXACT_MANIFEST_ORDER_AND_SET")
    if sum(r["bytes"] for r in originals) != a["original_bytes"]: raise ValueError("ORIGINAL_BYTES")
    pins = []
    for row in originals:
        v = ident(contents[row["path"]])
        if v["bytes"] != row["bytes"] or v["sha256"] != row["sha256"]: raise ValueError("MANIFEST_PIN")
        pins.append({"path": row["path"], **v})
    source_expected = {"source/" + r["path"]: r for r in run["source_files"]}
    if {n for n in names if n.startswith("source/")} != set(source_expected): raise ValueError("EXACT_SOURCE_SET")
    for name, row in source_expected.items():
        v = ident(contents[name])
        if any(v[k] != row[k] for k in ("bytes", "sha256", "git_blob")): raise ValueError("SOURCE_PIN")
    allowed_actual = {"RUN_ORIGINAL.json", "SOURCE_BEFORE.json", "ENVIRONMENT_BEFORE.json",
        "SUPERVISOR_COMMAND.json", "unittest.stdout.log", "unittest.stderr.log",
        "SUPERVISION.json", "SOURCE_AFTER.json", "TERMINAL.json"}
    if any(n[7:] not in allowed_actual for n in names if n.startswith("actual/")):
        raise ValueError("UNEXPECTED_ACTUAL_FILE")
    if any(not n.startswith(("source/", "actual/")) for n in names): raise ValueError("UNEXPECTED_PREFIX")
    if contents["actual/RUN_ORIGINAL.json"] != run_bytes: raise ValueError("RUN_BYTES")
    before, after = (parse(contents["actual/" + n]) for n in ("SOURCE_BEFORE.json", "SOURCE_AFTER.json"))
    if before != after or len(before) != len(run["source_files"]): raise ValueError("SOURCE_AFTER")
    supervision, terminal = (parse(contents["actual/" + n]) for n in ("SUPERVISION.json", "TERMINAL.json"))
    if carrier["supervision"] != supervision or terminal["supervision"] != supervision:
        raise ValueError("SUPERVISION_LINK")
    if not supervision["complete_tree_quiescent"] or not supervision["cleanup"]["complete"]:
        raise ValueError("NO_ECHILD")
    test_passed = terminal["ordinary_tests_passed"] is True
    if test_passed and terminal["observed_passed_test_methods"] != sorted(run["test_methods"]):
        raise ValueError("TEST_METHODS")
    overall = bool(outer_exit == 0 and carrier["passed"] is True and test_passed
                   and supervision["passed"] is True and supervision["scientific_exit_code"] == 0)
    result = {"schema": "hepta.ordinary-four.retained-archive-readback.v1", "retention_verified": True,
        "outer_exit_code": outer_exit, "ordinary_tests_passed": test_passed, "overall_passed": overall,
        "request_id": run["request_id"], "RUN": ident(run_bytes), "stdout": ident(output), "stderr": ident(errors),
        "archive": {k:v for k,v in a.items() if k != "data_base64"},
        "expanded_inclusive_bytes": sum(len(b) for b in contents.values()), "member_cap": member_cap,
        "all_members_crc_and_sha_verified": True, "all_source_pins_exact": True,
        "source_before_after_equal": True, "originals": pins, "manifest": ident(contents["ARCHIVE_MANIFEST.json"]),
        "supervision": supervision, "terminal": terminal,
        "unittest_stdout": contents["actual/unittest.stdout.log"].decode("utf-8"),
        "unittest_stderr": contents["actual/unittest.stderr.log"].decode("utf-8"),
        "carrier_without_zip": {**carrier, "archive": {k:v for k,v in a.items() if k != "data_base64"}},
        "new_test_candidate_reference_model_calls": 0, "elapsed_seconds": time.monotonic()-BEGAN}
    raw = (json.dumps(result, sort_keys=True, ensure_ascii=True, separators=(",",":"), allow_nan=False)+"\n").encode()
    if len(raw) > 1 << 20: raise ValueError("REPORT_CAP")
    fd, first = None, None
    try:
        fd = os.open(report_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        view = memoryview(raw)
        while view:
            n = os.write(fd, view)
            if n <= 0: raise OSError("SHORT_REPORT_WRITE")
            view = view[n:]
        os.fsync(fd)
    except BaseException as error: first = (error,error.__traceback__)
    finally:
        if fd is not None:
            try: os.close(fd)
            except BaseException as error:
                if first is None: first = (error,error.__traceback__)
    if first is not None: raise first[0].with_traceback(first[1])
    check()
    print(raw.decode("ascii"), end="", flush=True)
if __name__ == "__main__": main()
