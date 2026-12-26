"""Local-only extraction for RAVDESS speech (Livingstone & Russo, 2018).

Source DOI 10.5281/zenodo.1188976. Read only Audio-Video speech members.
Do not publish recordings, extracted features, or per-actor predictions.
"""

import argparse
import hashlib
import io
import json
import os
import re
import struct
import time
import urllib.error
import urllib.request
import zipfile
import zlib
from pathlib import Path

import av
import numpy as np
from scipy.signal import resample_poly

RECORD = "https://zenodo.org/api/records/1188976"
DURATION = 2.8
SIZE = 32
RATE = 8000
FRAMES = 28


def get(url, extent):
    a, b, total = extent
    for attempt in range(6):
        try:
            req = urllib.request.Request(
                url,
                headers={"Range": f"bytes={a}-{b - 1}", "Accept-Encoding": "identity"},
            )
            with urllib.request.urlopen(req, timeout=90) as r:
                if (
                    r.status != 206
                    or r.headers.get("Content-Range") != f"bytes {a}-{b - 1}/{total}"
                ):
                    raise ValueError("server did not deliver exact range")
                data = r.read(b - a + 1)
                if len(data) != b - a:
                    raise OSError("partial range")
                return data
        except urllib.error.HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt == 5:
                raise
            delay = max(2**attempt, int(exc.headers.get("Retry-After", "5")))
        except (OSError, TimeoutError) as exc:
            if attempt == 5:
                raise
            print("interrupted", type(exc).__name__, a, b, flush=True)
            delay = 2**attempt
        time.sleep(delay)
    raise OSError("unreachable")


def decode(raw):
    with av.open(io.BytesIO(raw)) as movie:
        video = movie.streams.video[0]
        audio = movie.streams.audio[0]
        video.thread_count = 1
        rate = audio.codec_context.sample_rate
        if rate != 48000:
            raise ValueError("unexpected audio sample rate")
        frames = []
        samples = []
        times = []
        end = None
        for frame in movie.decode(video=0, audio=0):
            t = frame.pts * float(frame.time_base)
            if isinstance(frame, av.VideoFrame):
                # Last frame no later than the slot end, using its PTS.
                if 0 <= t < DURATION:
                    slot = int(t * 10)
                    if len(frames) <= slot:
                        if len(frames) != slot:
                            raise ValueError("missing frame slot")
                        frames.append(None)
                        times.append(None)
                    if t <= (slot + 0.99) / 10:
                        frames[slot] = frame.reformat(
                            width=SIZE,
                            height=SIZE,
                            format="rgb24",
                            interpolation="AREA",
                        ).to_ndarray()
                        times[slot] = t
            else:
                k = round(t * rate)
                if end is not None and abs(k - end) > 1:
                    raise ValueError("audio discontinuity")
                if end is None and k > 0:
                    raise ValueError("delayed audio")
                end = k + frame.samples
                if end > 0 and k < round(rate * DURATION):
                    if frame.format.name != "fltp":
                        raise ValueError("expected planar floating PCM")
                    samples.append(frame.to_ndarray().mean(0)[max(0, -k) :])
            if (
                t > DURATION + 0.12
                and len(frames) == FRAMES
                and end
                and end >= round(rate * DURATION)
            ):
                break
    if len(frames) != FRAMES or any(f is None for f in frames):
        raise ValueError("short video")
    pcm = np.concatenate(samples)[: round(rate * DURATION)]
    if len(pcm) != round(rate * DURATION) or not np.isfinite(pcm).all():
        raise ValueError("short audio")
    # Resample each 100ms separately, never filter across a decision boundary.
    low = resample_poly(
        pcm.astype(np.float64).reshape(FRAMES, -1), 1, rate // RATE, axis=1
    )
    wav = np.rint(np.clip(low * 32768, -32768, 32767)).astype("<i2")
    if wav.shape != (FRAMES, 800):
        raise ValueError("bad waveform dimensions")
    return np.stack(frames), wav, np.asarray(times)


def save(path, **arrays):
    with path.open("xb") as f:
        np.savez(f, **arrays)
    with np.load(path, allow_pickle=False) as z:
        for k, v in arrays.items():
            if not np.array_equal(z[k], v):
                raise ValueError("write mismatch")


def extract(desc, actor, root):
    t0 = time.perf_counter()
    url = desc["links"]["self"]
    if url != f"{RECORD}/files/Video_Speech_Actor_{actor:02d}.zip/content":
        raise ValueError("non-speech archive")
    total = desc["size"]
    start = total - 65536
    directory = root / f"actor{actor:02d}"
    directory.mkdir(mode=0o700, exist_ok=True)
    tail = root / f"index{actor:02d}.bin"
    if not tail.exists():
        tail.write_bytes(get(url, (start, total, total)))
    with zipfile.ZipFile(io.BytesIO(tail.read_bytes())) as z:
        entries = z.infolist()
        files = [
            f
            for f in entries
            if re.fullmatch(
                rf"Actor_{actor:02d}/01-01-0[1-8]-0[12]-0[12]-0[12]-{actor:02d}\.mp4",
                f.filename,
            )
        ]
    if len(files) != 60 or len({f.filename for f in files}) != 60:
        raise ValueError("speech roster mismatch")
    compressed = 0
    for idx in range(0, len(files), 4):
        pack = files[idx : idx + 4]
        offsets = [f.header_offset + start for f in pack]
        a = offsets[0]
        b = (
            offsets[-1]
            + pack[-1].compress_size
            + 30
            + len(pack[-1].filename)
            + len(pack[-1].extra)
        )
        if b - a > 48 * 2**20:
            raise ValueError("unexpected range size")
        part = directory / f"part{idx:02d}.npz"
        if part.exists():
            with np.load(part, allow_pickle=False) as old:
                if old["crc"].tolist() != [f.CRC for f in pack] or len(
                    old["frames"]
                ) != len(pack):
                    raise ValueError("inconsistent resume")
            continue
        data = get(url, (a, min(total, b + 256), total))
        compressed += len(data)
        batch = []
        hashes = []
        scripts = []
        for member, offset in zip(pack, offsets, strict=True):
            off = offset - a
            header = struct.unpack_from("<IHHHHHIIIHH", data, off)
            if header[0] != 0x04034B50 or header[3] != 8 or header[2] & 1:
                raise ValueError("zip encoding")
            if data[off + 30 : off + 30 + header[-2]].decode() != member.filename:
                raise ValueError("zip name mismatch")
            first = off + 30 + header[-2] + header[-1]
            if not 1 <= member.file_size < 32 * 2**20:
                raise ValueError("unexpected MP4 extent")
            d = zlib.decompressobj(-15)
            raw = d.decompress(
                data[first : first + member.compress_size], member.file_size + 1
            )
            if (
                not d.eof
                or d.unused_data
                or len(raw) != member.file_size
                or zlib.crc32(raw) != member.CRC
            ):
                raise ValueError("MP4 member mismatch")
            hashes.append(hashlib.sha256(raw).hexdigest())
            batch.append(decode(raw))
            scripts.append(int(Path(member.filename).name.split("-")[4]) - 1)
        image, wave, pts = map(np.stack, zip(*batch, strict=True))
        save(
            part,
            frames=image,
            wav=wave,
            times=pts,
            script=np.array(scripts, dtype="u1"),
            crc=np.array([x.CRC for x in pack], dtype="<u4"),
            sha=np.array(hashes),
        )
        print(
            "checked",
            actor,
            idx + len(pack),
            round(time.perf_counter() - t0, 2),
            flush=True,
        )
    print("completed", actor, compressed, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("metadata", type=Path)
    parser.add_argument("root", type=Path)
    parser.add_argument("actors", type=int, nargs="+")
    args = parser.parse_args()
    os.umask(0o077)
    args.root.mkdir(mode=0o700, exist_ok=True)
    record = json.loads(args.metadata.read_bytes())
    if record["metadata"]["doi"] != "10.5281/zenodo.1188976":
        raise ValueError("wrong edition")
    for actor in args.actors:
        extract(
            next(
                f
                for f in record["files"]
                if f["key"] == f"Video_Speech_Actor_{actor:02d}.zip"
            ),
            actor,
            args.root,
        )
