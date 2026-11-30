"""Authenticate retained originals; decode only H, graphs and KEEP score frames."""
import gzip
import hashlib
import io
import json
from pathlib import Path
import struct
import zipfile


CAP = 32 << 20
MAGIC = b"HBFQ1\r\n\x00"
FITS = (11, 23, 37, 53, 71)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def parsed(raw):
    def unique(items):
        answer = {}
        for k, v in items:
            if k in answer:
                raise ValueError("duplicate JSON key")
            answer[k] = v
        return answer
    def invalid(value):
        raise ValueError("nonfinite JSON " + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def count(work, name, n=1):
    work[name] = work.get(name, 0) + n


def checked(path, pin, work, budget):
    budget(); path = Path(path)
    count(work, "file_reads_attempted")
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular authenticated original")
    with path.open("rb") as stream:
        raw = stream.read(CAP + 1)
    count(work, "file_bytes_read", len(raw))
    if len(raw) > CAP or dict(bytes=len(raw), sha256=sha(raw)) != pin:
        raise ValueError("whole original byte pin")
    count(work, "file_reads_verified"); budget()
    return raw


def relative(root, name):
    path = Path(name)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise ValueError("bounded original relative path")
    return Path(root) / path


def archive(raw, max_members, max_total, work, budget):
    result = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        info = z.infolist()
        if (not 1 <= len(info) <= max_members or len({x.filename for x in info}) != len(info)
                or sum(x.file_size for x in info) > max_total):
            raise ValueError("complete bounded archive catalog")
        for item in info:
            budget()
            if item.is_dir() or item.flag_bits & 1 or item.file_size > CAP:
                raise ValueError("regular unencrypted archive members")
            relative("unused", item.filename)
            count(work, "archive_members_read_attempted")
            with z.open(item) as stream:
                body = stream.read(item.file_size + 1)
            count(work, "archive_member_bytes_read", len(body))
            if len(body) != item.file_size:
                raise ValueError("complete CRC-checked archive member")
            result[item.filename] = body
            count(work, "archive_members_crc_verified")
    return result


def originals(root, p, work, budget):
    raw = checked(Path(root)/"ORIGINAL_PROTOCOL.json", p["original_protocol"], work, budget)
    original = parsed(raw)
    if original["fit_ids"] != list(FITS) or set(original["fits"]) != set(map(str, FITS)):
        raise ValueError("fixed original five-parent family")
    members = {}
    for fit in FITS:
        spec = original["fits"][str(fit)]
        if len(spec["graphs"]) != 32 or len({g["world_index"] for g in spec["graphs"]}) != 32:
            raise ValueError("fixed original 32 worlds")
        for item in [spec["model"], spec["hidden"]] + [g["graph"] for g in spec["graphs"]]:
            if item["path"] in members:
                raise ValueError("unique original170 membership")
            members[item["path"]] = checked(relative(root, item["path"]),
                {k:item[k] for k in ("bytes", "sha256")}, work, budget)
    if len(members) != 170 or sum(map(len, members.values())) > 64 << 20:
        raise ValueError("complete original170 byte bound")
    # Model containers are authenticated, never decoded or executed.
    return original, members


def calibration(root, p, np, work, budget):
    raw = {name:checked(Path(root)/name, pin, work, budget)
           for name, pin in p["calibration_originals"].items()}
    final, process = (parsed(raw[name]) for name in ("OWNED_FINAL.json", "PROCESS_RESULT.json"))
    if (final["terminal"] != "SUCCEEDED" or final["scientific_complete"] is not True
            or final["process"] != process or process["child_exit_code"] != 0
            or process["child_reaped"] is not True or process["all_children_absent_echild"] is not True
            or process["cleanup_certain"] is not True):
        raise ValueError("original successful closed calibration owner")
    bodies = archive(raw["RESULTS.zip"], 13, CAP, work, budget)
    manifest = parsed(bodies["ARTIFACT_MEMBERS.json"])
    if len(bodies) != 13 or set(bodies) != set(manifest) | {"ARTIFACT_MEMBERS.json"}:
        raise ValueError("complete original calibration catalog")
    for name, pin in manifest.items():
        body = bodies[name]
        if dict(bytes=len(body), sha256=sha(body)) != pin:
            raise ValueError("original complete member pin")
    if manifest != p["calibration_members"]:
        raise ValueError("predeclared complete calibration manifest")
    result = parsed(bodies["RESULT.json"])
    if result["status"] != "COMPLETE" or result["acknowledged_frame_count"] != 2445 or result["frame_write_unknown"]:
        raise ValueError("original complete calibration frames")
    index = parsed(bodies["FRAME_INDEX.json"])
    if len(index["frames"]) != 2445:
        raise ValueError("all original2445 frame commitments")
    keep = {}
    for fit in FITS:
        name = "FIT_"+str(fit)+".frames"; data = bodies[name]
        frames = [x for x in index["frames"] if x["path"] == name]
        position = len(MAGIC)
        if not data.startswith(MAGIC):
            raise ValueError("original frame magic")
        for item in frames:
            budget(); size = item["payload_bytes"]
            if (item["fit"] != fit or item["offset"] != position or not 0 < size <= 8 << 20
                    or position + 40 + size > len(data)):
                raise ValueError("bounded complete original frame")
            header = data[position:position+40]; payload = data[position+40:position+40+size]
            if (struct.unpack(">Q", header[:8])[0] != size or header[8:].hex() != item["payload_sha256"]
                    or sha(payload) != item["payload_sha256"]):
                raise ValueError("original frame byte identity")
            count(work, "all_original_frame_headers_verified"); position += 40 + size
            if item["stage"] != "KEEP_SCORES":
                continue
            decoded = archive(payload, 2, 16 << 20, work, budget)
            if set(decoded) != {"_record.npy", "scores.npy"}:
                raise ValueError("only complete retained KEEP score payload")
            record_array = np.load(io.BytesIO(decoded["_record.npy"]), allow_pickle=False)
            if record_array.dtype != np.dtype("u1") or record_array.ndim != 1 or record_array.size > 65536:
                raise ValueError("bounded original frame record")
            record = parsed(record_array.tobytes())
            scores = np.load(io.BytesIO(decoded["scores.npy"]), allow_pickle=False)
            observed = dict(shape=list(scores.shape), dtype=scores.dtype.str,
                bytes=scores.nbytes, sha256=sha(scores.tobytes(order="C")))
            if (record["fit"] != fit or record["stage"] != "KEEP_SCORES"
                    or set(record["metadata"]) != {"world_index"}
                    or record["arrays"] != {"scores":observed}
                    or scores.dtype != np.dtype("<f8") or scores.ndim != 2 or scores.shape[1] != 6
                    or not np.isfinite(scores).all()):
                raise ValueError("original complete six-score array")
            key = (fit, record["metadata"]["world_index"])
            if key in keep:
                raise ValueError("one KEEP frame per original world")
            keep[key] = dict(scores=scores, pin=observed, frame=item)
            count(work, "keep_score_frames_decoded")
        if position != len(data) or sum(k[0] == fit for k in keep) != 32:
            raise ValueError("no unknown frame suffix; all32 retained KEEP scores")
    if len(keep) != 160 or work["all_original_frame_headers_verified"] != 2445:
        raise ValueError("complete calibration KEEP family")
    return keep, dict(original_members=manifest, original_frames=2445, keep_frames=160,
        source_work=result["source_work"], original_protocol_sha256=final["protocol_sha256"])


def gzip_json(raw):
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
        body = stream.read(CAP + 1)
    if len(body) > CAP:
        raise ValueError("bounded original decoded graph")
    return parsed(body)


def hidden(raw, np, work, budget):
    decoded = archive(raw, 1, CAP, work, budget)
    if set(decoded) != {"H.npy"}:
        raise ValueError("one original hidden matrix")
    h = np.load(io.BytesIO(decoded["H.npy"]), allow_pickle=False)
    if h.dtype != np.dtype("<f8") or h.ndim != 2 or h.shape[1] != 49:
        raise ValueError("complete original H49 layout")
    return h
