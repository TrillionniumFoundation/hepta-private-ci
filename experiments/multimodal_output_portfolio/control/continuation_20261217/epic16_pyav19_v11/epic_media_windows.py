"""Finite original-PTS extraction, canonical bytes, and predetermined corruption."""
from fractions import Fraction as F
import hashlib
import struct
import zlib


def need(ok, why):
    if not ok:
        raise ValueError(why)


def rational(value):
    need(value is not None, "missing time base")
    out = F(value.numerator, value.denominator)
    need(0 < out <= 1, "positive bounded time base")
    return out


def stamp(frame):
    need(type(frame.pts) is int and not frame.is_corrupt, "actual noncorrupt frame PTS")
    base = rational(frame.time_base)
    return frame.pts * base


def timestamp(value):
    h, m, s = value.split(":")
    return 3600*int(h)+60*int(m)+F(s)


def frames(container, stream, check, audit):
    for packet in container.demux(stream):
        check()
        audit["packets"] += 1
        need(audit["packets"] <= 8192 and 0 <= packet.size <= 8*1024*1024, "packet work cap")
        decoded = packet.decode()
        need(len(decoded) <= 64, "frames per packet cap")
        for frame in decoded:
            audit["frames"] += 1
            need(audit["frames"] <= 2048, "decoded frame cap")
            yield frame


def stream_record(stream):
    return {"index": stream.index, "time_base": str(rational(stream.time_base)),
            "start_time": stream.start_time, "duration": stream.duration,
            "codec": stream.codec_context.name,
            "thread_count": stream.codec_context.thread_count}


def video_pixels(path, row, av, np, check):
    start, end = F(row["window_start_seconds_exact"]), F(row["window_end_seconds_exact"])
    low, high = timestamp(row["annotation"]["start_timestamp"]), timestamp(row["annotation"]["stop_timestamp"])
    queries = sorted([(start+F(2*j+1, 8), "v"+str(j)) for j in range(4)]
                     + [(start+F(1, 2), "image")])
    selected, audit, previous = {}, {"packets": 0, "frames": 0, "selected": []}, None
    with av.open(str(path), mode="r") as container:
        need(len(container.streams.video) == len(container.streams.audio) == 1,
             "exactly one actual video and audio stream")
        stream = container.streams.video[0]
        stream.codec_context.thread_count = 1
        need(stream.start_time == 0 and stream.metadata.get("rotate", "0") in ("0", "0.0"),
             "annotation zero origin / unsupported rotation")
        audit.update(stream=stream_record(stream), container_start_time=container.start_time,
                     annotation_time_origin="video stream start_time exactly zero")
        at = max(F(0), start-F(1, 10))
        container.seek(int(at/rational(stream.time_base)), stream=stream,
                       backward=True, any_frame=False)
        for frame in frames(container, stream, check, audit):
            now = stamp(frame)
            need(f"{frame.width}x{frame.height}" == row["resolution"] and
                 frame.width*frame.height <= 4096*2160, "frozen source resolution")
            need(previous is None or previous[0] < now, "strict video PTS order")
            while queries and queries[0][0] < now:
                query, key = queries.pop(0)
                need(previous is not None and previous[0] <= query, "missing last frame before query")
                t, chosen = previous
                duration = chosen.duration
                need(type(duration) is int and duration > 0, "positive actual frame duration")
                coverage_end = t+duration*rational(chosen.time_base)
                effective_end = min(coverage_end, now)
                need(start <= t <= query < effective_end and query < end and
                     low < t and now < high, "actual frame covers query without crossing a hole")
                image = chosen.to_ndarray(format="rgb24", threads=1)
                need(image.dtype == np.uint8 and image.shape == (chosen.height, chosen.width, 3),
                     "actual RGB24 frame")
                xs = [min(chosen.width-1, ((2*j+1)*chosen.width)//64) for j in range(32)]
                ys = [min(chosen.height-1, ((2*j+1)*chosen.height)//64) for j in range(32)]
                raw = np.ascontiguousarray(image[ys][:, xs, :]).tobytes()
                need(len(raw) == 3072, "center-nearest RGB shape")
                selected[key] = raw
                audit["selected"].append({"role": key, "query_seconds": str(query),
                    "pts": chosen.pts, "time_base": str(rational(chosen.time_base)),
                    "seconds": str(t), "duration_ticks": duration,
                    "declared_coverage_end_seconds": str(coverage_end),
                    "effective_coverage_end_seconds": str(effective_end),
                    "next_pts": frame.pts, "next_time_base": str(rational(frame.time_base)),
                    "next_seconds": str(now), "coverage_interval": "left closed, right open",
                    "selection": "greatest observed PTS not exceeding query, with positive duration coverage",
                    "width": chosen.width, "height": chosen.height,
                    "pixel_format": chosen.format.name,
                    "colorspace": str(getattr(chosen, "colorspace", None)),
                    "color_range": str(getattr(chosen, "color_range", None)),
                    "rgb_conversion": "PyAV rgb24/threads=1; colorspace=None/frame, color-range=None/UNSPECIFIED",
                    "x_source_indices": xs, "y_source_indices": ys,
                    "resize": "floor((2*j+1)*source_size/64), clamp at last pixel",
                    "side_data_types": [str(s.type) for s in chosen.side_data.values()],
                    "display_matrix_auto_applied": False,
                    "rgb32_sha256": hashlib.sha256(raw).hexdigest()})
            if not queries:
                break
            previous = (now, frame)
    need(set(selected) == {"v0", "v1", "v2", "v3", "image"}, "all fixed image/video queries")
    return selected["image"], b"".join(selected["v"+str(j)] for j in range(4)), audit


def mono(frame, np):
    channels, n = len(frame.layout.channels), frame.samples
    need(1 <= channels <= 8 and 1 <= n <= 16384, "bounded source audio shape")
    values = frame.to_ndarray()
    if frame.format.is_planar:
        need(values.shape == (channels, n), "planar PCM shape")
    else:
        need(values.shape == (1, channels*n), "packed PCM shape")
        values = values.reshape(n, channels).T
    kind, size = values.dtype.kind, values.dtype.itemsize
    need((kind, size) in (("u", 1), ("i", 2), ("i", 4), ("f", 4), ("f", 8)),
         "supported decoded PCM dtype")
    values = values.astype(np.float64)
    if kind == "u":
        values = (values-128)/128
    elif kind == "i":
        values /= 2**(8*size-1)
    need(bool(np.isfinite(values).all()), "finite decoded PCM")
    with np.errstate(over="raise", invalid="raise"):
        averaged = values.mean(axis=0)
    need(bool(np.isfinite(averaged).all()), "finite mono arithmetic mean")
    return averaged


def audio_samples(path, row, av, np, check):
    start, end = F(row["window_start_seconds_exact"]), F(row["window_end_seconds_exact"])
    audit = {"packets": 0, "frames": 0, "contributing_frames": []}
    blocks, origin, finish, rate, count = [], None, None, None, 0
    with av.open(str(path), mode="r") as container:
        need(len(container.streams.audio) == len(container.streams.video) == 1, "single AV streams")
        need(container.streams.video[0].start_time == 0, "same video annotation origin")
        stream = container.streams.audio[0]
        stream.codec_context.thread_count = 1
        audit["stream"] = stream_record(stream)
        container.seek(int(max(F(0), start-F(1, 10))/rational(stream.time_base)),
                       stream=stream, backward=True, any_frame=False)
        for frame in frames(container, stream, check, audit):
            t = stamp(frame)
            fs = frame.sample_rate
            need(type(fs) is int and 32000 <= fs <= 192000 and 1 <= frame.samples <= 16384,
                 "finite native audio rate / frame size")
            stop = t+F(frame.samples, fs)
            if stop <= start:
                continue
            need(rate is None or fs == rate, "one native sample rate")
            need(finish is None or t == finish, "no source PCM gaps or overlap")
            if origin is None:
                need(t <= start, "source audio covers window start")
                origin, rate = t, fs
            values = mono(frame, np)
            audit["contributing_frames"].append({"pts": frame.pts,
                "time_base": str(rational(frame.time_base)), "samples": frame.samples,
                "global_sample_start": count, "sample_rate": fs,
                "format": frame.format.name, "layout": frame.layout.name,
                "mono_f64le_sha256": hashlib.sha256(values.astype("<f8").tobytes()).hexdigest()})
            count += frame.samples
            need(count <= rate+32768, "bounded one-second PCM support")
            blocks.append(values)
            finish = stop
            if finish >= end:
                break
    need(origin is not None and finish >= end, "complete source audio coverage")
    raw_mono = np.concatenate(blocks)
    coords = [(start+F(2*j+1, 32000)-origin)*rate for j in range(16000)]
    left = [v.numerator//v.denominator for v in coords]
    alpha = [v-i for v, i in zip(coords, left)]
    right = [i+(a != 0) for i, a in zip(left, alpha)]
    need(all(0 <= l <= r < count and start <= origin+F(l, rate) <=
             start+F(2*j+1, 32000) <= origin+F(r, rate) < end
             for j, (l, r) in enumerate(zip(left, right))), "complete in-window linear interpolation brackets")
    weights = np.array([float(v) for v in alpha], dtype=np.float64)
    with np.errstate(over="raise", invalid="raise"):
        chosen = (1-weights)*raw_mono[left]+weights*raw_mono[right]
        need(bool(np.isfinite(chosen).all()), "finite interpolated PCM")
        clipped = int(((chosen < -1) | (chosen > 1)).sum())
        scaled = np.rint(np.clip(chosen, -1, 1)*32767)
        need(bool(np.isfinite(scaled).all()) and bool(((scaled >= -32767) & (scaled <= 32767)).all()),
             "finite bounded ties-even PCM16")
    pcm = scaled.astype("<i2").tobytes()
    audit.update(native_rate=rate, mono_rule="F64 arithmetic channel mean",
        sampling_rule="linear adjacent-sample interpolation at each 16kHz cell midpoint",
        rounding_rule="clamp [-1,1], multiply 32767, ties-to-even rint; little-endian signed16",
        saturated_samples=clipped, origin_seconds=str(origin),
        decoded_support_end_seconds=str(finish), interpolation_count=16000,
        coordinate_rule={"query_first": str(start+F(1, 32000)), "query_step": "1/16000",
            "query_count": 16000, "x": "(query-origin_seconds)*native_rate",
            "left": "floor(x)", "alpha": "x-floor(x)",
            "right": "left if alpha=0 else left+1", "weights": "(1-alpha,alpha)",
            "source_time": "origin_seconds+global_sample_index/native_rate",
            "arithmetic": "exact rational coordinates, represented F64 interpolation"},
        first_bracket={"left": left[0], "right": right[0], "alpha": str(alpha[0])},
        last_bracket={"left": left[-1], "right": right[-1], "alpha": str(alpha[-1])},
        first_used_seconds=str(origin+F(left[0], rate)),
        last_used_seconds=str(origin+F(right[-1], rate)),
        maximum_bracket_span_seconds=str(F(1, rate) if any(alpha) else F(0)),
        left_u32le_sha256=hashlib.sha256(struct.pack("<16000I", *left)).hexdigest(),
        right_u32le_sha256=hashlib.sha256(struct.pack("<16000I", *right)).hexdigest(),
        left_values_f64le_sha256=hashlib.sha256(raw_mono[left].astype("<f8").tobytes()).hexdigest(),
        right_values_f64le_sha256=hashlib.sha256(raw_mono[right].astype("<f8").tobytes()).hexdigest(),
        interpolated_f64le_sha256=hashlib.sha256(chosen.astype("<f8").tobytes()).hexdigest(),
        source_sample_values_saved_in_trace=False)
    return pcm, audit


def pack(mode, values, codec):
    if mode == 0:
        raw = values
    elif mode == 1:
        rows = b"".join(b"\0"+values[96*y:96*(y+1)] for y in range(32))
        raw = (b"\x89PNG\r\n\x1a\n"+codec.png_chunk(b"IHDR", struct.pack(">IIBBBBB", 32, 32, 8, 2, 0, 0, 0))
               +codec.png_chunk(b"IDAT", zlib.compress(rows, 0))+codec.png_chunk(b"IEND", b""))
    elif mode == 2:
        raw = codec.chunk(b"RIFF", b"WAVE"+codec.chunk(b"fmt ", struct.pack("<HHIIHH", 1, 1, 16000, 32000, 2, 16))
                          +codec.chunk(b"data", values))
    else:
        bgr = [bytes(values[3072*i+(31-y)*96+3*x+c] for y in range(32)
                     for x in range(32) for c in (2, 1, 0)) for i in range(4)]
        raw = codec.chunk(b"RIFF", b"AVI "+codec.avi_header()+codec.chunk(b"LIST", b"movi"
                          +b"".join(codec.chunk(b"00db", frame) for frame in bgr))
                          +codec.chunk(b"idx1", codec.avi_index()))
    need(codec.decode(mode, raw)[0], "canonical target/input decoded")
    return raw


def extract(path, row, av, np, codec, check):
    start, end = F(row["window_start_seconds_exact"]), F(row["window_end_seconds_exact"])
    low, high = timestamp(row["annotation"]["start_timestamp"]), timestamp(row["annotation"]["stop_timestamp"])
    need(end-start == 1 and low+F(1, 10) <= start < end <= high-F(1, 10), "fixed narration window")
    text = bytes.fromhex(row["target_utf8_hex"])
    need(text == row["annotation"]["narration"].encode("utf8") and 1 <= len(text) <= 63,
         "unchanged bounded publisher narration")
    image, video, vi = video_pixels(path, row, av, np, check)
    audio, au = audio_samples(path, row, av, np, check)
    original = [text, image, audio, video]
    damaged = [b"", bytearray(image), bytearray(audio), bytearray(video)]
    damaged[0] = "".join(c if c.isspace() or j % 2 == 0 else "_"
                          for j, c in enumerate(text.decode("utf8"))).encode("utf8")
    for y in range(8, 24):
        for x in range(8, 24):
            damaged[1][96*y+3*x:96*y+3*x+3] = bytes([128])*3
    damaged[2][8000:24000] = bytes(16000)
    damaged[3][3072:9216] = bytes([128])*6144
    targets = [pack(m, value, codec) for m, value in enumerate(original)]
    inputs = [pack(m, bytes(value), codec) for m, value in enumerate(damaged)]
    return inputs, targets, {"video": vi, "audio": au, "window": [str(start), str(end)],
        "semantic_caption_truth_validated": False, "resampling_is_bandlimited": False,
        "video_serialized_timebase": "1/4", "video_serialized_pts": [0, 1, 2, 3],
        "source_queries_equal_serialized_frame_times": False}
