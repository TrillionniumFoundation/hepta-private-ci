"""SOURCE ONLY: sequential original-shard I/O; no weight files or inference."""
import hashlib
import json
import math
import time

def require(ok, code):
    if not ok:
        raise ValueError(code)

def unique_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate_json_key")
            result[key] = value
        return result
    def nonfinite(_):
        raise ValueError("nonfinite_json")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=nonfinite)

class SequentialBytes:
    def __init__(self, raw, size, deadline):
        self.raw, self.size, self.deadline = raw, size, deadline
        self.offset, self.hasher = 0, hashlib.sha256()

    def exact(self, size):
        require(type(size) is int and 0 <= size <= self.size - self.offset, "stream_size")
        output = bytearray(size)
        view, done = memoryview(output), 0
        while done < size:
            require(time.monotonic() < self.deadline, "load_deadline")
            chunk = self.raw.read(min(4 * 1024 * 1024, size - done))
            require(isinstance(chunk, bytes) and 0 < len(chunk) <= size - done, "short_stream")
            view[done:done + len(chunk)] = chunk
            self.hasher.update(chunk)
            self.offset += len(chunk)
            done += len(chunk)
        return output

    def finish(self, expected):
        require(self.offset == self.size, "incomplete_shard")
        require(time.monotonic() < self.deadline, "load_deadline")
        require(self.raw.read(1) == b"", "extra_shard_bytes")
        require(self.hasher.hexdigest() == expected, "full_shard_sha256")
        return self.hasher.hexdigest()

def tensor_plan(raw, shard, weight_map, pinned_tensors):
    require(len(raw) == shard["header_bytes"], "header_size")
    require(hashlib.sha256(raw).hexdigest() == shard["header_sha256"], "header_sha256")
    require(int.from_bytes(raw[:8], "little") + 8 == len(raw), "header_prefix")
    header = unique_json(raw[8:].decode("utf-8"))
    require(isinstance(header, dict), "header_object")
    meta = header.pop("__metadata__", {})
    require(isinstance(meta, dict) and all(isinstance(k, str) and isinstance(v, str)
                                          for k, v in meta.items()), "header_metadata")
    expected = {k for k, value in weight_map.items() if value == shard["name"]}
    require(set(header) == expected and len(header) == shard["tensors"], "header_index_keys")
    entries = []
    for name, item in header.items():
        require(isinstance(item, dict) and set(item) == {"dtype", "shape", "data_offsets"},
                "tensor_header")
        shape, offsets = item["shape"], item["data_offsets"]
        require(item["dtype"] == "BF16" and isinstance(shape, list) and
                all(type(n) is int and n > 0 for n in shape), "tensor_shape_dtype")
        require(isinstance(offsets, list) and len(offsets) == 2 and
                all(type(n) is int and n >= 0 for n in offsets), "tensor_offsets")
        fixed = pinned_tensors[name]
        require(fixed["shard"] == shard["name"] and
                all(item[k] == fixed[k] for k in ("dtype", "shape", "data_offsets")), "tensor_pin")
        entries.append((offsets[0], offsets[1], name, shape))
    cursor = 0
    for begin, end, name, shape in sorted(entries):
        require(begin == cursor and end - begin == 2 * math.prod(shape), "data_region")
        cursor = end
    require(cursor + len(raw) == shard["size"], "complete_data_region")
    return sorted(entries)

def stream_checkpoint(index, shards, pinned_tensors, open_response, install, record,
                      *, max_tensor_bytes, deadline):
    """Callbacks are separately bound: ordinary HTTPS GET, synchronous install and small log.
    Returns a commit only after four complete original-file hashes. No automatic retry.
    """
    weights = index["weight_map"]
    require(len(shards) == 4 and len(weights) == len(pinned_tensors) == 1260, "fixed_inventory")
    require(len({s["name"] for s in shards}) == 4 and
            set(weights.values()) == {s["name"] for s in shards}, "fixed_shards")
    require(set(weights) == set(pinned_tensors), "fixed_key_set")
    loaded, verified = set(), []
    for shard in shards:
        with open_response(shard) as response:
            require(response.status_code == 200, "whole_shard_response")
            require(response.headers.get("Content-Encoding", "identity").lower() == "identity",
                    "content_encoding")
            length = response.headers.get("Content-Length")
            require(length is None or int(length) == shard["size"], "content_length")
            reader = SequentialBytes(response.raw, shard["size"], deadline)
            prefix = reader.exact(8)
            count = int.from_bytes(prefix, "little")
            require(count + 8 == shard["header_bytes"] and count <= 1024 * 1024, "header_bound")
            raw = bytes(prefix) + bytes(reader.exact(count))
            for begin, end, name, shape in tensor_plan(raw, shard, weights, pinned_tensors):
                require(name not in loaded and end - begin <= max_tensor_bytes, "tensor_bound")
                payload = reader.exact(end - begin)
                try:
                    install(name, shape, payload)
                finally:
                    del payload
                loaded.add(name)
                record({"event": "installed_uncommitted", "name": name, "bytes": end - begin})
                require(time.monotonic() < deadline, "load_deadline")
            sha = reader.finish(shard["sha256"])
            verified.append({"name": shard["name"], "bytes": shard["size"], "sha256": sha})
            record({"event": "full_shard_verified", **verified[-1]})
    require(loaded == set(weights), "original_key_coverage")
    require(sum(n.startswith("model.audio_model.") for n in loaded) == 917, "audio_encoder_keys")
    require(sum(n.startswith("model.audio_projection.") for n in loaded) == 4, "audio_projector_keys")
    return {"all_shards_verified": True, "tensor_keys": 1260, "audio_keys": 921,
            "original_shard_bytes": sum(x["bytes"] for x in verified), "shards": verified,
            "weight_files_written": 0, "neural_forward_calls": 0}
