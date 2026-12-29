#!/usr/bin/env python3
"""Read one pinned JSON manifest only. No tensor, weight, or pack files are opened."""
import argparse
import collections
import hashlib
import json
import math
from pathlib import Path


def need(t, why):
    if not t:
        raise ValueError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(d):
    return json.dumps(d, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def distinct(pairs):
    result = dict(pairs)
    need(len(pairs) == len(result), "duplicate JSON key")
    return result


def project(raw, selected, piece_bytes, batch):
    obj = json.loads(raw, object_pairs_hook=distinct)
    need(obj["format"] == "npy-v1-f32le", "flat F32 source profile")
    rows = obj["tensors"]
    need(0 < len(rows) <= 16384 and 0 < batch <= len(rows), "projection size")
    names = {row["name"] for row in rows}
    need(len(names) == len(rows), "unique names")
    need(all(type(k) is str and k and k != "__metadata__" and
             not any(ord(c) <= 31 or 127 <= ord(c) <= 159 for c in k) for k in names),
         "tensor name profile")
    need(len(selected) == len(set(selected)) and set(selected) <= set(range(len(rows))),
         "selected indices")
    large, others, spec, ranks = [], [], [], collections.Counter()
    dims_max = payload = vectors = roster_bytes = 0
    for i, row in enumerate(rows):
        c, = row["chunks"]
        n = row["numel"]
        dims = row["shape"]
        need(c["file"] == f"chunk_{i:08d}.npy" and c["offset"] == 0 and
             row["dtype"] == "<f4" and row["category"] == "parameter", "source schema")
        need(type(dims) is list and all(type(d) is int and 1 <= d <= 2**32 - 1 for d in dims)
             and type(n) is int and c["count"] == n == math.prod(dims)
             and c["file_bytes"] == 128 + 4 * n, "logical coverage")
        spec.append([i, row["name"], dims, row["dtype"], c["file"], n, row["payload_sha256"]])
        (large if n * 4 == piece_bytes else others).append(i)
        ranks[len(dims)] += 1
        vectors += int(dims == [n])
        dims_max = max([dims_max] + dims)
        payload += n * 4
        roster_bytes += 4 + len(row["name"].encode()) + 8 * len(dims)
    groups = [large[i:i + batch] for i in range(0, len(large), batch)]
    need(groups, "at least one full-size tensor")
    groups[-1].extend(others)
    packs, chosen = [], []
    for j, group in enumerate(groups):
        # Check the proposed order afterwards against the actual writer receipt.
        # The original manifest order and physical order are independent.
        order = sorted(group, key=lambda i: rows[i]["name"])
        header, material, pairs = {}, [], []
        start = 0
        for ordinal, i in enumerate(order):
            row = rows[i]
            c, = row["chunks"]
            name, dims = row["name"], row["shape"]
            end = start + 4 * row["numel"]
            header[name] = dict(dtype="F32", shape=dims, data_offsets=[start, end])
            material.append([i, name, dims, "F32", start, end])
            pairs.append([i, c["sha256"], row["payload_sha256"]])
            if i in selected:
                pin = [i, name, c["file"], dims, c["file_bytes"], c["sha256"], row["payload_sha256"]]
                chosen.append(dict(index=i, pack=j, ordinal=ordinal, key_and_prior_sha256=sha(canonical(pin)),
                                   flat=[row["numel"]], logical=dims, payload_interval=[start, end]))
            start = end
        plain = json.dumps(header, separators=(",", ":")).encode()
        padded = plain.ljust((len(plain) + 7) // 8 * 8, b" ")
        packs.append(dict(index=j, count=len(group), payload_bytes=start, header_bytes=len(padded),
                          header_sha256=sha(padded), order_sha256=sha(canonical(order)),
                          name_axes_dtype_offsets_sha256=sha(canonical(material)),
                          reverse_pairs_sha256=sha(canonical(pairs))))
    return dict(manifest_sha256=sha(raw), manifest_bytes=len(raw), piece_bytes=piece_bytes,
                batch=batch, count=len(rows), payload_bytes=payload, physical_rank=1,
                equal_flat_shape=vectors, reshaped=len(rows) - vectors, rank_counts=dict(ranks),
                max_dimension=dims_max, max_name_bytes=max(len(k.encode()) for k in names),
                tmt1_wire_bytes_if_one_roster=40 + 4 * len(groups) + roster_bytes,
                groups_sha256=sha(canonical(groups)), tensor_spec_sha256=sha(canonical(spec)),
                packs=packs, selected=sorted(chosen, key=lambda v: v["index"]))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest", type=Path)
    p.add_argument("--digest", required=True)
    p.add_argument("--piece", required=True, type=int)
    p.add_argument("--batch", required=True, type=int)
    p.add_argument("--indices", type=int, nargs="+", required=True)
    a = p.parse_args()
    path = a.manifest.expanduser().absolute()
    need(path.name == "manifest.json" and path.resolve(strict=True) == path
         and path.is_file() and path.stat().st_size < 4 * 1024**2, "manifest path")
    raw = path.read_bytes()
    need(sha(raw) == a.digest, "independent manifest digest")
    print(canonical(project(raw, a.indices, a.piece, a.batch)).decode())


if __name__ == "__main__":
    main()
