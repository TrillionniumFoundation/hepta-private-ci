import hashlib, json, os, pathlib, resource, stat, sys, time, traceback, zlib

START = time.monotonic()
ROOT = pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-n6-fixed-deflate-transport-v1")
SOURCE = pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-head-event-one-row-v1/actual_one")
FILE_LIMIT = 8 * 1024 * 1024
TOTAL_LIMIT = 16 * 1024 * 1024
JSON_LIMIT = 65536
MANIFEST_PIN = {"bytes":5483,"sha256":"5de27f2f47c4e6c8e5554e321b9e630d914ad5ccaee67939aeb8f05fe5682ada"}
FILES = json.loads(r'''[{"bytes":1103573,"name":"trees/mean_lambda_1/train/00.zip","sha256":"d5612f58447ba9bbc010bc736cb759080d52d8f587ed5e66c9e2db8608b27c7e"},{"bytes":1103667,"name":"trees/mean_lambda_1/train/01.zip","sha256":"9f093d0217424c66ea81ff3a8812ec337c54af0d9c2ada92610a9ab6a2528d71"},{"bytes":1103579,"name":"trees/mean_lambda_1/train/02.zip","sha256":"8a412e37b04d009a352fe24a48be480d5b740b12e03e0d7c4608361c36eafb59"},{"bytes":1103452,"name":"trees/mean_lambda_1/train/03.zip","sha256":"3a2d90afcef63f6e8b7f406a8f2311dfcc44aa5aed871d055729c1e104991e4d"},{"bytes":1103769,"name":"trees/mean_lambda_1/train/04.zip","sha256":"b65bb879371f751b951ef8165cd350e6443140e79a47df4041914c917942b7b9"},{"bytes":1103444,"name":"trees/mean_lambda_1/train/05.zip","sha256":"4adfc3d16e9c60dd56ebbe60d01e94bb3704a40835b052bbd993c0a291ac4e3f"},{"bytes":1103568,"name":"trees/mean_lambda_1/train/06.zip","sha256":"118ad7192b5ec6686fa3e2b59d25154b87f6fba94b7b42a558d368008aa25497"},{"bytes":1103443,"name":"trees/mean_lambda_1/train/07.zip","sha256":"d129a5c35f1c247adc97fa6fcfbffb790fc00bed82c7bc086f8c1ca1a1070d5c"}]''')
os.umask(0o077)
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_AS, (128 * 1024 * 1024, 128 * 1024 * 1024))
resource.setrlimit(resource.RLIMIT_CPU, (24, 25))
resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_LIMIT, FILE_LIMIT))

def need(ok, reason):
    if not ok:
        raise ValueError(reason)

def deadline():
    need(time.monotonic() - START < 24, "fixed 24s work deadline")

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def pin(raw):
    header = ("blob " + str(len(raw)) + "\0").encode("ascii")
    git = hashlib.sha1()
    git.update(header)
    git.update(raw)
    return {"bytes":len(raw), "sha256":sha(raw), "git_blob":git.hexdigest()}

def stamp(s):
    return {key:str(getattr(s, key)) for key in (
        "st_dev", "st_ino", "st_mode", "st_nlink", "st_uid", "st_gid",
        "st_size", "st_mtime_ns", "st_ctime_ns")}

def read_stable(path, expected):
    deadline()
    need(path.is_absolute() and path.resolve(strict=True) == path, "no symlink source components")
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode), "ordinary regular input")
        need(0 <= before.st_size <= FILE_LIMIT and before.st_size == expected["bytes"], "whole input size")
        need(stamp(path.lstat()) == stamp(before), "opened input identity")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(expected["bytes"] + 1)
        after = os.fstat(fd)
        need(stamp(before) == stamp(after) == stamp(path.lstat()), "input changed during full read")
        need(len(raw) == expected["bytes"] and sha(raw) == expected["sha256"], "whole input SHA")
        return raw, stamp(before)
    finally:
        os.close(fd)

need(len(FILES) == 8 and len({x["name"] for x in FILES}) == 8, "exact eight files")
need([x["name"] for x in FILES] == ["trees/mean_lambda_1/train/%02d.zip" % i for i in range(8)], "exact warm tree menu")
ORIGINAL_TOTAL = sum(x["bytes"] for x in FILES)
need(ORIGINAL_TOTAL <= TOTAL_LIMIT and all(0 <= x["bytes"] <= FILE_LIMIT for x in FILES), "fixed aggregate input cap")
need(not ROOT.exists() and not ROOT.is_symlink(), "fresh output root")
ROOT.mkdir(mode=0o700)
need(ROOT.resolve(strict=True) == ROOT and stat.S_ISDIR(ROOT.lstat().st_mode), "owned output root")
records = []
result = {
    "schema":"n6-fixed-deflate-readonly-transport.v1", "status":"failed",
    "source_root":str(SOURCE), "output_root":str(ROOT),
    "source_manifest_git_blob":"666ce8f504dfaf8a17f36b047ce448677294ee79",
    "source_manifest_pin":MANIFEST_PIN,
    "codec":"raw-deflate-fixed-or-stored-v1",
    "compression":{"level":9,"wbits":-15,"strategy":"Z_FIXED","memLevel":8},
    "zlib_runtime_version":zlib.ZLIB_RUNTIME_VERSION,
    "max_original_file_bytes":FILE_LIMIT, "max_original_total_bytes":TOTAL_LIMIT,
    "actual_original_total_bytes":ORIGINAL_TOTAL,
    "output_payload_cap_bytes":ORIGINAL_TOTAL, "output_json_cap_bytes":JSON_LIMIT,
    "original_write_calls":0, "source_post_verified":False, "model_executions":0, "files":records,
}
exit_code = 1
try:
    manifest_raw, manifest_before = read_stable(SOURCE / "MANIFEST.json", MANIFEST_PIN)
    manifest = json.loads(manifest_raw)
    current = {x["name"]:x for x in manifest["files"]}
    need(all(current.get(x["name"]) == x for x in FILES), "eight complete warm manifest tuples")
    before = {}
    for index, expected in enumerate(FILES):
        raw, original_stat = read_stable(SOURCE / expected["name"], expected)
        before[expected["name"]] = original_stat
        compressor = zlib.compressobj(level=9, method=zlib.DEFLATED, wbits=-15, memLevel=8, strategy=zlib.Z_FIXED)
        encoded = compressor.compress(raw) + compressor.flush(zlib.Z_FINISH)
        deadline()
        need(len(encoded) <= len(raw), "compression not beneficial; original retained, no expansion written")
        need(zlib.decompress(encoded, wbits=-15) == raw, "stdlib lossless roundtrip")
        original_pin, transport_pin = pin(raw), pin(encoded)
        name = "%02d.deflate" % index
        output = ROOT / name
        with output.open("xb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        checked, output_stat = read_stable(output, transport_pin)
        need(checked == encoded, "complete transport file readback")
        records.append({
            "source_name":expected["name"], "codec":"raw-deflate-fixed-or-stored-v1",
            "original":original_pin, "source_pre":original_stat,
            "transport":{"name":name, **transport_pin},
            "transport_stat":output_stat, "stdlib_roundtrip_equal":True,
        })
    for expected, row in zip(FILES, records):
        again, after = read_stable(SOURCE / expected["name"], expected)
        need(after == before[expected["name"]], "original stat changed after compression")
        need(pin(again) == row["original"], "complete original identity changed after compression")
        row["source_post"] = after
        row["source_pre_post_equal"] = True
    after_manifest, manifest_after = read_stable(SOURCE / "MANIFEST.json", MANIFEST_PIN)
    need(after_manifest == manifest_raw and manifest_after == manifest_before, "warm manifest pre/post identity")
    need(len(records) == 8, "complete transport menu")
    result.update(status="complete", source_post_verified=True,
                  source_manifest_pre=manifest_before, source_manifest_post=manifest_after)
    exit_code = 0
except Exception as error:
    result["error"] = {"type":type(error).__name__, "message":str(error)[:2048],
                       "traceback":traceback.format_exc()[-4096:]}
finally:
    own = list(ROOT.iterdir())
    need(all(x.name in {"%02d.deflate" % i for i in range(8)} and
             stat.S_ISREG(x.lstat().st_mode) and not x.is_symlink() for x in own),
         "only fresh transport files")
    total_written = sum(x.stat().st_size for x in own)
    need(total_written <= ORIGINAL_TOTAL, "total new payload bound")
    result.update(exit_code=exit_code, output_payload_bytes=total_written,
                  process_cpu_seconds_before_publication=time.process_time(),
                  elapsed_seconds_before_publication=time.monotonic()-START)
    output_json = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
    need(len(output_json) <= JSON_LIMIT, "small metadata cap")
    result_path = ROOT / "TRANSPORT.json"
    with result_path.open("xb") as stream:
        stream.write(output_json)
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({"schema":"n6-fixed-transport-publication.v1",
        "status":result["status"], "exit_code":exit_code,
        "manifest":{"path":str(result_path), **pin(output_json)},
        "output_payload_bytes":total_written,
        "original_total_bytes":ORIGINAL_TOTAL}), flush=True)
raise SystemExit(exit_code)
