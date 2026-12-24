import base64, hashlib, json, os, stat, time
from pathlib import Path
src = Path("/home/qian-qi/.cache/ndu-omni-fulltext-282018167c22-maps-diagnostics-v1/cloud_result_v1/ndu_full_evidence.tar.xz")
out = src.parent / "root_archive_transfer_v1"
want = "b7117d23a90c39e7498bfbb37542f97857faa623bd6fea0c4f7bfbef54220cc7"
cpu, wall = time.process_time_ns(), time.monotonic_ns()
fd = os.open(src, os.O_RDONLY | os.O_NOFOLLOW)
try:
    before = os.fstat(fd)
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size != 3782192:
        raise ValueError("source_regular_size")
    with os.fdopen(os.dup(fd), "rb") as handle:
        data = handle.read(3782193)
    after = os.fstat(fd)
    if len(data) != 3782192 or hashlib.sha256(data).hexdigest() != want:
        raise ValueError("source_identity")
    if (before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
        raise ValueError("source_changed")
finally:
    os.close(fd)
out.mkdir(mode=0o700, exist_ok=False)
(out / "parts").mkdir()
(out / "segments").mkdir()
def ident(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob_sha1": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}
def write(name, raw):
    path = out / name
    with path.open("xb") as handle:
        handle.write(raw)
    if path.read_bytes() != raw:
        raise ValueError("write_readback")
    return ident(raw)
parts, segments = [], []
for i, start in enumerate(range(0, len(data), 196605)):
    raw = data[start:start + 196605]
    name = "parts/%03d.bin" % i
    part = dict(path=name, offset=start, **write(name, raw))
    encoded = base64.b64encode(raw)
    names = []
    for j, at in enumerate(range(0, len(encoded), 65532)):
        seg = "segments/%03d_%02d.b64" % (i, j)
        names.append(seg)
        segments.append(dict(path=seg, part=name, index=j, **write(seg, encoded[at:at+65532])))
    part["transfer_segments"] = names
    parts.append(part)
if b"".join((out / item["path"]).read_bytes() for item in parts) != data:
    raise ValueError("aggregate_bytes")
manifest = {"schema": "hepta.omni.full-evidence.archive-transfer.v1",
            "provider_job_id": "a719f37d-769b-4797-add2-7696e307ca72",
            "source_archive": dict(name=src.name, members=321, **ident(data)),
            "parts": parts, "transfer_segments": segments,
            "scientific_run_replayed": False, "source_imports": 0, "model_calls": 0,
            "transfer_segments_are_local_only": True}
manifest_raw = (json.dumps(manifest, separators=(",", ":"), sort_keys=True) + "\n").encode()
mi = write("MANIFEST.json", manifest_raw)
result = {"schema": "hepta.omni.archive-transfer.actual.v1", "passed": True,
          "source": ident(data), "part_count": len(parts), "segment_count": len(segments),
          "manifest": mi, "cpu_ns_before_final_write": time.process_time_ns()-cpu,
          "wall_ns_before_final_write": time.monotonic_ns()-wall,
          "model_calls": 0, "cloud_calls": 0}
raw = (json.dumps(result, separators=(",", ":"), sort_keys=True) + "\n").encode()
ri = write("RESULT.json", raw)
print(json.dumps({"root": str(out), "result": ri, "parts": len(parts), "segments": len(segments)}))
