import hashlib, json, os, pathlib, resource, stat, sys, time, traceback, zlib

START = time.monotonic()
ROOT = pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-n7-fixed-deflate-transport-v1")
SOURCE = pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-head-bias-joint-v1/actual_one")
FILE_LIMIT = 8 * 1024 * 1024
TOTAL_LIMIT = 16 * 1024 * 1024
JSON_LIMIT = 65536
MANIFEST_PIN = {"bytes":5654,"sha256":"400182d0a96428ba1a5e59358039355c3ce2a1f402f9680f6d0992bcabc68267"}
FILES = json.loads(r'''[{"bytes":3308492,"name":"checkpoints/head_bias_joint.f32le","sha256":"730850021879811924ad26260bb719ae7b97718552f28761ea8cfd4055cd46c2"},{"bytes":242316,"name":"probe/00.zip","sha256":"191766fdc203f32802bb4d01547f1a80b5eab83bcb038449fa603268b807acdc"},{"bytes":242316,"name":"probe/01.zip","sha256":"6e5f2b6b2694aa705c410877ba5ff010afff24e34933dee06e27cabfdfe739e8"},{"bytes":242316,"name":"probe/02.zip","sha256":"227bfa7d634fe2142adbc0a913e098d343e0f53e66fa31b9c08535f22d7bf4ba"},{"bytes":242316,"name":"probe/03.zip","sha256":"9a118adcf7e6ac7691a54858c098b9e9aec95d7c3615866ae6cb2966125d0e59"},{"bytes":242316,"name":"probe/04.zip","sha256":"267a724b87b79ab66983ebd1ddc2df88ccc21762ae735d954fb33ca1e02d7db0"},{"bytes":242322,"name":"probe/05.zip","sha256":"c04d0c924b5dd62d2b0cdcddf0689f1429ead04d4ee38dc8b5e30360e3562ec4"},{"bytes":242322,"name":"probe/06.zip","sha256":"016d50f641903f502b9cb740ce07407e7ca710efd9a0bcb975527a5d8c1132b6"},{"bytes":242322,"name":"probe/07.zip","sha256":"7dcc3380d2ac69a3d2b303702aec4b7ccc19185d548e0a60258e30177f4573f9"},{"bytes":1103550,"name":"trees/mean_lambda_1/train/00.zip","sha256":"09f0efbcdab8574f6dcd36dd5dbd4f65ccf4918bd6cc7aaf0ca4be5011f2136b"},{"bytes":1103715,"name":"trees/mean_lambda_1/train/01.zip","sha256":"534ae617ceb7c2f8dfb826221866a0aac804eb7f7b2092c385ff682e1c69c2a2"},{"bytes":1103605,"name":"trees/mean_lambda_1/train/02.zip","sha256":"1388f3eb9ee439555a63104acb689d7f3c66fbad87bdb6789a9d0d48def71a73"},{"bytes":1103451,"name":"trees/mean_lambda_1/train/03.zip","sha256":"933f2c9ddb47b319d29623d2f78ef9487c534e7a19049175b5cfafe94207e8b7"},{"bytes":1103799,"name":"trees/mean_lambda_1/train/04.zip","sha256":"4edcbdf863ae6dec8599554c9f0b1bf3eb28d1691ab715ab8ba49060c686d412"},{"bytes":1103454,"name":"trees/mean_lambda_1/train/05.zip","sha256":"eb79ba07c0f2719fd055f5dcb822ac4048cbad7ef7ce709fa52a05a81a3cf1fc"},{"bytes":1103650,"name":"trees/mean_lambda_1/train/06.zip","sha256":"1f829b525731ecd2b2854661a94d47b2fb66210633f7f0c2e3cdb789be23c413"},{"bytes":1103462,"name":"trees/mean_lambda_1/train/07.zip","sha256":"8e44727de28a4bd88dd769f072facb0df5789608729b4e8a75cc3651c5efba11"}]''')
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

need(len(FILES) == 17 and len({x["name"] for x in FILES}) == 17, "exact seventeen files")
need([x["name"] for x in FILES] == ["checkpoints/head_bias_joint.f32le","probe/00.zip","probe/01.zip","probe/02.zip","probe/03.zip","probe/04.zip","probe/05.zip","probe/06.zip","probe/07.zip","trees/mean_lambda_1/train/00.zip","trees/mean_lambda_1/train/01.zip","trees/mean_lambda_1/train/02.zip","trees/mean_lambda_1/train/03.zip","trees/mean_lambda_1/train/04.zip","trees/mean_lambda_1/train/05.zip","trees/mean_lambda_1/train/06.zip","trees/mean_lambda_1/train/07.zip"], "exact warm binary menu")
ORIGINAL_TOTAL = sum(x["bytes"] for x in FILES)
need(ORIGINAL_TOTAL <= TOTAL_LIMIT and all(0 <= x["bytes"] <= FILE_LIMIT for x in FILES), "fixed aggregate input cap")
need(not ROOT.exists() and not ROOT.is_symlink(), "fresh output root")
ROOT.mkdir(mode=0o700)
need(ROOT.resolve(strict=True) == ROOT and stat.S_ISDIR(ROOT.lstat().st_mode), "owned output root")
records = []
result = {
    "schema":"n7-fixed-deflate-readonly-transport.v1", "status":"failed",
    "source_root":str(SOURCE), "output_root":str(ROOT),
    "source_manifest_git_blob":"ffa784ee2de0eb85759b898fc9adc261b45740b1",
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
    need(all(current.get(x["name"]) == x for x in FILES), "seventeen complete warm manifest tuples")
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
    need(len(records) == 17, "complete transport menu")
    result.update(status="complete", source_post_verified=True,
                  source_manifest_pre=manifest_before, source_manifest_post=manifest_after)
    exit_code = 0
except Exception as error:
    result["error"] = {"type":type(error).__name__, "message":str(error)[:2048],
                       "traceback":traceback.format_exc()[-4096:]}
finally:
    own = list(ROOT.iterdir())
    need(all(x.name in {"%02d.deflate" % i for i in range(17)} and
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
    print(json.dumps({"schema":"n7-fixed-transport-publication.v1",
        "status":result["status"], "exit_code":exit_code,
        "manifest":{"path":str(result_path), **pin(output_json)},
        "output_payload_bytes":total_written,
        "original_total_bytes":ORIGINAL_TOTAL}), flush=True)
raise SystemExit(exit_code)
