"""Unexecuted custody selector: copy only existing full Gaussian T=64 frames.
No source actor import, array decoder, RNG, filter or metric calculation.
The frozen future owner supplies the ORIGINAL family trace SHA and model IDs.
"""
import hashlib
import json
import os
from pathlib import Path
import struct

HEADER = struct.Struct("<8sIIQ")
FRAME = struct.Struct("<4sBBHIIII")
FOOTER = struct.Struct("<8sIQ32s")
MAX_TRACE_BYTES = 96*1024**2


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_exact(stream, n):
    b = stream.read(n)
    require(len(b) == n, "truncated original trace")
    return b


def unique(pairs):
    d = {}
    for k, v in pairs:
        require(k not in d, "duplicate metadata key")
        d[k] = v
    return d


def select_family(path, output, *, expected_sha256, first_flow, model_ids):
    require(type(first_flow) is int and first_flow in (0, 32), "family flow offset")
    require(type(expected_sha256) is str and len(expected_sha256) == 64
            and all(c in "0123456789abcdef" for c in expected_sha256),
            "original whole trace identity")
    require(set(model_ids) == {"gaussian", "direct"}
            and all(type(v) is str and len(v) == 64 for v in model_ids.values()),
            "original two model identities")
    path, output = Path(path), Path(output)
    require(path.is_file() and not path.is_symlink()
            and 76 <= path.stat().st_size <= MAX_TRACE_BYTES, "bounded source")
    output.mkdir(parents=True, exist_ok=False)
    whole, body = hashlib.sha256(), hashlib.sha256()
    rows, total_slots, frame_bytes = [], 0, 0
    with path.open("rb") as stream:
        raw = read_exact(stream, HEADER.size)
        require(HEADER.unpack(raw) == (b"HPTNSD01", 1, 4160, 10387584),
                "original family header")
        whole.update(raw); body.update(raw)
        for ordinal in range(4160):
            offset = stream.tell()
            raw_header = read_exact(stream, FRAME.size)
            magic, version, sparse, reserved, n, kept, meta_n, mask_n = FRAME.unpack(raw_header)
            flow = first_flow+ordinal//130
            cursor, position = divmod(ordinal % 130, 2)
            order = (("gaussian", "direct") if cursor == 0 or (flow+cursor) % 2 == 0
                     else ("direct", "gaussian"))
            method = order[position]
            expected_n = 2178 if method == "gaussian" else (2 if cursor == 0 else 2*cursor*(cursor+1))
            require((magic, version, reserved) == (b"HGF1", 1, 0)
                    and sparse == int(method == "direct") and n == expected_n
                    and 0 <= kept <= n and meta_n <= 2016
                    and mask_n == ((n+7)//8 if sparse else 0)
                    and (sparse or kept == n), "original bounded frame shape")
            payload = read_exact(stream, meta_n+mask_n+8*kept)
            check = read_exact(stream, 32)
            require(hashlib.sha256(raw_header+payload).digest() == check, "frame SHA")
            meta = json.loads(payload[:meta_n], object_pairs_hook=unique)
            require(type(meta) is dict and set(meta) == {"flow", "method", "cursor", "model_id"}
                    and type(meta["flow"]) is int and type(meta["cursor"]) is int
                    and type(meta["method"]) is str and type(meta["model_id"]) is str,
                    "typed original frame identity")
            require(meta == dict(flow=flow, method=method, cursor=cursor,
                                 model_id=model_ids[method]), "frame identity/order")
            raw_frame = raw_header+payload+check
            whole.update(raw_frame); body.update(raw_frame)
            total_slots += n; frame_bytes += len(raw_frame)
            if method == "gaussian" and cursor == 64:
                target = output/("%02d.GAUSSIAN_T64.frame" % flow)
                with target.open("xb") as f:
                    require(f.write(raw_frame) == len(raw_frame), "short selected write")
                    f.flush(); os.fsync(f.fileno())
                rows.append(dict(flow=flow, cursor=cursor, source_offset=offset,
                                 source_frame_bytes=len(raw_frame),
                                 frame_sha256=hashlib.sha256(raw_frame).hexdigest(),
                                 path=target.name, original_state_words=2178))
        raw_footer = read_exact(stream, FOOTER.size)
        whole.update(raw_footer)
        require(FOOTER.unpack(raw_footer) ==
                (b"HNSDDONE", 4160, frame_bytes, body.digest()), "complete footer")
        require(total_slots == 10387584 and stream.read(1) == b"", "complete slots/EOF")
    require(whole.hexdigest() == expected_sha256, "whole original trace SHA")
    require(len(rows) == 32, "all and only terminal Gaussian frames")
    return dict(schema="hepta.representation48.terminal-custody.v1",
                input_sha256=expected_sha256, selected=rows,
                full_frames_hashed=4160, metadata_objects_parsed=4160,
                gaussian_frames_copied=32, gaussian_slots_selected=69696,
                F64_values_decoded=0, original_actor_calls=0,
                full_original_numeric_reverification_claimed=False)

