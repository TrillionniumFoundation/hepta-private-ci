import hashlib, json, os, pathlib, resource, stat, sys, time, traceback, zlib

START = time.monotonic()
ROOT = pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-n7-cold-probes-fixed-transport-v1")
SOURCE = pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-head-bias-joint-cold-v1/actual_one")
FILE_LIMIT = 8 * 1024 * 1024
TOTAL_LIMIT = 16 * 1024 * 1024
JSON_LIMIT = 65536
MANIFEST_PIN = {"bytes":5112,"sha256":"01a00860c74e7686191d36ea6805678a3d4ff8c0f38f0567bcfe7210b0ae7d34"}
FILES = json.loads(r'''[{"bytes":242312,"name":"probe/00.zip","sha256":"8eeb74988796773400b7c82d0ec778c85909f5fe1b68debce247800c2ecd86f9"},{"bytes":242312,"name":"probe/01.zip","sha256":"a536a1342d761e4a5e8a25940dd7c029e8b99488415f3e24fead5f9b6bd96ec7"},{"bytes":242312,"name":"probe/02.zip","sha256":"767d0f679e1630bf8d42aeddcbea2ec7e908661c6ce6bc8761cda7cbda4d7800"},{"bytes":242312,"name":"probe/03.zip","sha256":"a70e83cb3346742d813f5b91f825e68e64e97556e45411c07c5fa180b164e277"},{"bytes":242312,"name":"probe/04.zip","sha256":"c2361647bc69bbc109cf9dfe66560bfc56fbaf7fcc3b4af92ceeddccd0e6ca88"},{"bytes":242318,"name":"probe/05.zip","sha256":"89ea4107312a10f790bd89af82fc1613653583c5280d3b6911a144eb9a4eff9e"},{"bytes":242318,"name":"probe/06.zip","sha256":"7b3684a06114a3326ffc50a6cc4ba59c24c589bc4e8465940db6d1119bc61078"},{"bytes":242318,"name":"probe/07.zip","sha256":"af6ded01b2a148dc899040a5f6d6eb827bb85fd3b5a363bc3b31a0741648197d"}]''')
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
need([x["name"] for x in FILES] == ["probe/00.zip","probe/01.zip","probe/02.zip","probe/03.zip","probe/04.zip","probe/05.zip","probe/06.zip","probe/07.zip"], "exact cold binary probe menu")
ORIGINAL_TOTAL = sum(x["bytes"] for x in FILES)
need(ORIGINAL_TOTAL <= TOTAL_LIMIT and all(0 <= x["bytes"] <= FILE_LIMIT for x in FILES), "fixed aggregate input cap")
need(not ROOT.exists() and not ROOT.is_symlink(), "fresh output root")
ROOT.mkdir(mode=0o700)
need(ROOT.resolve(strict=True) == ROOT and stat.S_ISDIR(ROOT.lstat().st_mode), "owned output root")
records = []
result = {
    "schema":"n7-cold-probes-fixed-deflate-readonly-transport.v1", "status":"failed",
    "source_root":str(SOURCE), "output_root":str(ROOT),
    "source_manifest_git_blob":"d7e6fd0a480035f517b540b2d601d988b0cd1fd7",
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
    need(all(current.get(x["name"]) == x for x in FILES), "eight complete cold manifest tuples")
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
    need(after_manifest == manifest_raw and manifest_after == manifest_before, "cold manifest pre/post identity")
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
    print(json.dumps({"schema":"n7-cold-probes-fixed-transport-publication.v1",
        "status":result["status"], "exit_code":exit_code,
        "manifest":{"path":str(result_path), **pin(output_json)},
        "output_payload_bytes":total_written,
        "original_total_bytes":ORIGINAL_TOTAL}), flush=True)
raise SystemExit(exit_code)
