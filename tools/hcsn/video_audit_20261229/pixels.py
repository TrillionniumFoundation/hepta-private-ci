"""Independent DAVIS RGB32 baseline replay. No training, tensor library or private outputs."""
import hashlib
import io
import json
import math
import os
from pathlib import Path
import stat
import struct
from zipfile import ZipFile

SHA = "411fb60aefa6047801adea783b5a24bdb56980abf57eb8b4e32898b04c2e1cdb"
MANIFEST = "3abe4c6121a1b641047ee147781bd21213d1ef06a1fe7e48f1d682c098ca8497"
C = 32 * 32 * 3
SPLITS = dict(train=["dance-jump", "mallard-water", "stroller", "horsejump-low"],
              validation=["boat", "hockey"], test=["camel", "goat"])
LAST, MEAN = "last_observed_frame", "training_mean_future_frames"
F32 = struct.Struct("<f")


def require(pred, msg):
    if not pred:
        raise ValueError(msg)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bounded(path, limit):
    """Read one local regular file. Walk from root without following links."""
    p = Path(path).absolute()
    fd = os.open(os.sep, os.O_DIRECTORY | os.O_RDONLY)
    try:
        for name in p.parts[1:-1]:
            require(name not in ("", ".", ".."), "invalid component")
            child = os.open(name, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = child
        filefd = os.open(p.name, os.O_NOFOLLOW | os.O_NONBLOCK | os.O_RDONLY, dir_fd=fd)
    finally:
        os.close(fd)
    with os.fdopen(filefd, "rb") as handle:
        s = os.fstat(handle.fileno())
        require(stat.S_ISREG(s.st_mode) and 0 < s.st_size <= limit, "type or size")
        b = handle.read(limit + 1)
        require(s.st_size == len(b), "unstable")
        return b


def archive_bytes(blob, receipt, source):
    require(len(blob) == receipt["archive_bytes"] == 528164 and
            sha(blob) == receipt["archive_sha256"] == SHA, "subset identity")
    names = {"manifest.json", "UPSTREAM_README.md", "ATTRIBUTION.md"}
    names.update(split + ".rgb8" for split in SPLITS)
    data, seen, files = {}, set(), set()
    with ZipFile(io.BytesIO(blob)) as z:
        require(len(z.infolist()) == len(names) and set(z.namelist()) == names, "members")
        require(all(item.file_size <= 300000 for item in z.infolist()) and z.testzip() is None, "crc")
        manifest = z.read("manifest.json")
        require(sha(manifest) == receipt["manifest_sha256"] == MANIFEST, "manifest identity")
        m = json.loads(manifest)
        require(m == source and m["capture_disjoint"] and m["context_frames"] == m["future_frames"] == 4
                and m["storage_dtype"] == "uint8", "public binding")
        for doc, key in (("ATTRIBUTION.md", "attribution_sha256"),
                         ("UPSTREAM_README.md", "publisher_readme_sha256")):
            require(sha(z.read(doc)) == receipt["source_identities"][doc] == m[key], "attribution")
        for split, names in SPLITS.items():
            part = m["splits"][split]
            summary = receipt["splits"][split]
            require({k: part[k] for k in summary} == summary and
                    part["captures"] == names and part["shape"] == [len(names), 24, 32, 32, 3] and
                    part["windows"] == 17 * len(names) and
                    len(part["records"]) == part["frames"] == 24 * len(names), "shape")
            member = split + ".rgb8"
            payload = z.read(member)
            require(len(payload) == len(names) * 24 * C and
                    part["files"][member] == dict(bytes=len(payload), sha256=sha(payload)), "payload")
            for i, row in enumerate(part["records"]):
                name = names[i // 24]
                idx = i % 24
                frame = payload[C * i:C * (i + 1)]
                require((name, idx) not in seen and row["capture"] == name and row["frame_index"] == idx
                        and row["source_member"] == f"DAVIS/JPEGImages/480p/{name}/{idx:05d}.jpg"
                        and row["decoded_rgb8_sha256"] == sha(frame), "frame binding")
                seen.add((name, idx))
                files.add(row["source_jpeg_sha256"])
                data.setdefault(name, []).append(frame)
    require(len(files) == len(seen) == 192 and len(data) == 8, "source frame count")
    return data


def f32(x):
    return F32.unpack(F32.pack(x))[0]


def training_mean(col):
    """68 float32 terms. Sum in four blocks of 16 and a tail of 4, then divide."""
    require(len(col) == 68, "training windows")
    coarse = chunk = 0.
    for i, x in enumerate(col, 1):
        chunk = f32(chunk + x)
        if i % 16 == 0:
            coarse = f32(coarse + chunk)
            chunk = 0.
    return f32(f32(chunk + coarse) / 68)


def psnr(x):
    return -10 * math.log10(max(x, 1e-30))


def evaluate(frames, names, template):
    """All windows. Return aggregate measurements only, never individual outputs."""
    horizon, per_capture, win = [[] for _ in range(4)], {}, []
    sums = dict(mae=[], target=[], pred=[], delta=[], level=[], centered=[])
    for name in names:
        seq = frames[name]
        local = []
        for start in range(17):
            target = seq[start + 4:start + 8]
            out = template if template is not None else [seq[start + 3]] * 4
            err = [tuple(x - y for x, y in zip(a, b)) for a, b in zip(out, target)]
            level = [math.fsum(col) / 4 for col in zip(*err)]
            sums["level"].append(math.fsum(x*x for x in level) / C)
            sums["centered"].append(math.fsum((e - u)**2 for vec in err
                                               for e, u in zip(vec, level)) / (4*C))
            sums["mae"].append(math.fsum(abs(e) for row in err for e in row) / (4*C))
            for key, rows in (("target", target), ("pred", out), ("delta", err)):
                diffs = (x - y for a, b in zip(rows[1:], rows) for x, y in zip(a, b))
                sums[key].append(math.fsum(d*d if key == "delta" else abs(d) for d in diffs) / (3*C))
            values = [math.fsum(x*x for x in row) / C for row in err]
            for i, x in enumerate(values):
                horizon[i].append(x)
            local.append(math.fsum(values) / 4)
        win.extend(local)
        per_capture[name] = dict(windows=len(local), mse=math.fsum(local)/len(local))
    n = len(win)
    mean = lambda z: math.fsum(z) / n
    mse = mean(win)
    h = [dict(horizon=i+1, mse=mean(row), psnr_from_mse_db=psnr(mean(row)))
         for i, row in enumerate(horizon)]
    q, r = divmod(9*(n-1), 10)
    low, high = sorted(win)[q:q+2]
    p90 = ((10-r)*low + r*high) / 10
    score = dict(windows=n, frames=4*n, pixels=C*4*n, mse=mse, mae=mean(sums["mae"]),
                 psnr_from_global_mse_db=psnr(mse), per_window_p90_mse=p90, per_capture=per_capture,
                 per_horizon=h, temporal_delta_mse=mean(sums["delta"]),
                 target_temporal_mean_absolute_delta=mean(sums["target"]),
                 predicted_temporal_mean_absolute_delta=mean(sums["pred"]))
    split = dict(common_four_frame_mse=mean(sums["level"]), centered_mse=mean(sums["centered"]))
    require(abs(math.fsum(split.values()) - mse) < 1e-14, "orthogonality")
    return dict(score=score, decomposition=split)


def integer_certificate(data, names):
    """Second arithmetic route using unrounded bytes, before float32 normalization."""
    num = [sum((v-u)**2 for name in names for t in range(17)
               for v, u in zip(data[name][t+4+h], data[name][t+3])) for h in range(4)]
    denom = 4 * 17 * len(names) * C * 255**2
    return dict(sse_by_horizon=num, denominator=denom, mse=sum(num)/denom)


def replay(path, receipt, source):
    data = archive_bytes(bounded(path, 528164), receipt, source)
    lut = tuple(f32(i / 255) for i in range(256))
    frames = {k: [tuple(lut[x] for x in row) for row in rows] for k, rows in data.items()}
    order = [(name, t) for name in SPLITS["train"] for t in range(17)]
    train = [tuple(map(training_mean, zip(*(frames[k][t+4+h] for k, t in order)))) for h in range(4)]
    # Verify the fixed graph probe without reading any saved model or predictions.
    buf = b"".join(F32.pack(v) for k, t in order[:8] for f in frames[k][t:t+4]
                   for c in range(3) for v in f[c::3])
    results = {}
    for split in ("validation", "test"):
        names = SPLITS[split]
        results[split] = {LAST: evaluate(frames, names, None), MEAN: evaluate(frames, names, train),
                          "unrounded_last": integer_certificate(data, names)}
    return dict(schema="davis.rgb32.replay.1", archive_sha256=SHA, certificate=results,
                graph_probe_inputs_sha256=sha(buf), checked_frames=192, checked_members=6)
