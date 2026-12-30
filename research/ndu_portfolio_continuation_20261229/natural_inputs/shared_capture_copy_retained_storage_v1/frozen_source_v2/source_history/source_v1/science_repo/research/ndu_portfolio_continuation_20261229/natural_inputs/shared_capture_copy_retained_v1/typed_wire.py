"""A bounded typed tree, with no pickle, ZIP writer, compression, or aliases."""
from dataclasses import dataclass
import struct
import hashlib
import json
from .retained_contract import (MAX_BLOB, MAX_DEPTH, MAX_NODES, SHAPES,
    Envelope, Unsupported, envelope)

MAGIC = b"HCSCF32\x01"

@dataclass(frozen=True)
class TensorBytes:
    shape: tuple
    data: bytes

def _shape(shape):
    if (type(shape) is not tuple or any(type(d) is not int for d in shape)
            or shape not in tuple(SHAPES.values())):
        raise Unsupported("only four frozen F32 tensor shapes")
    size = 4
    for item in shape:
        size *= item
    return size

def infer_envelope(tree):
    if type(tree) is TensorBytes:
        for role in ("image", "video"):
            if tree.shape == SHAPES[role]:
                return envelope("emission_" + role)
        raise Unsupported("only original image/video output shapes")
    if type(tree) is not dict:
        raise Unsupported("one complete member payload or one original emission")
    schema = tree.get("schema")
    if schema == "hepta.joint-controller-state.v1":
        return envelope("controller")
    if schema in ("hepta.paid-copy-decision-state.v1",
                  "hepta.paid-pruned-copy-decision-state.v1"):
        text = tree.get("value_json")
        if text is not None and (type(text) is not str or len(text.encode("utf-8")) > 65536):
            raise Unsupported("original value JSON remains bounded by 65536 bytes")
        proof = tree.get("storage_proof_json")
        if proof is not None and (type(proof) is not str or len(proof.encode("utf-8")) > 16384):
            raise Unsupported("separate persisted proof is bounded by 16384 bytes")
        return envelope("decision")
    if schema == "hepta.copy-choice-state.v1":
        branch, inner = tree.get("branch"), tree.get("inner")
        history = tree.get("history")
        if type(history) is not list or len(history) > 1:
            raise Unsupported("one image history")
        if branch in (None, "absent"):
            if inner is not None or history:
                raise Unsupported("uninitialized/absent image retains no tensors")
            return envelope("image", "absent")
        if type(inner) is not dict or inner.get("history") is None:
            raise Unsupported("exact nested image branch")
        if len(inner["history"]) != len(history):
            raise Unsupported("both image histories are retained")
        if branch == "copy":
            return envelope("image", branch, int(bool(history)))
        if branch == "learned":
            index = 2 if history else int(inner.get("states") is not None)
            return envelope("image", branch, index)
        raise Unsupported("frozen image branch")
    if schema == "hepta.video-patch-forward-state.v1":
        state, pending, history = tree.get("state"), tree.get("pending"), tree.get("history")
        if type(history) is not list or len(history) > 4:
            raise Unsupported("four video history limit")
        if state is None:
            if pending is not None or history:
                raise Unsupported("uninitialized video retains no tensors")
            shapes = ()
        else:
            if type(state) is not dict or set(state) != {"neural", "last"}:
                raise Unsupported("original two-field video state")
            shapes = (SHAPES["video_fast"],) * 4 + (SHAPES["video"],) * (
                1 + len(history) + int(pending is not None))
        if len(shapes) > 9:
            raise Unsupported("video prefix envelope")
        return Envelope("video", shapes, 8192)
    raise Unsupported("unsupported payload schema; no old-wire relabeling")

def _encode(tree):
    output = bytearray(MAGIC)
    stats = {"nodes": 0, "string_bytes": 0, "tensor_shapes": [], "tensor_bytes": 0}
    def visit(item, depth):
        stats["nodes"] += 1
        if stats["nodes"] > MAX_NODES or depth > MAX_DEPTH:
            raise Unsupported("bounded tree structure")
        if item is None:
            output.extend(b"N")
        elif type(item) is bool:
            output.extend(b"T" if item else b"F")
        elif type(item) is int:
            if not -(1 << 63) <= item < (1 << 63):
                raise Unsupported("signed 64-bit payload integer")
            output.extend(b"I" + struct.pack("<q", item))
        elif type(item) is str:
            raw = item.encode("utf-8")
            stats["string_bytes"] += len(raw)
            if stats["string_bytes"] > 98304:
                raise Unsupported("bounded UTF8 metadata")
            output.extend(b"S" + struct.pack("<I", len(raw)) + raw)
        elif type(item) in (tuple, list):
            if len(item) > 256:
                raise Unsupported("sequence bound")
            output.extend((b"P" if type(item) is tuple else b"L") + struct.pack("<H", len(item)))
            for child in item:
                visit(child, depth + 1)
        elif type(item) is dict:
            if len(item) > 64 or any(type(k) is not str for k in item):
                raise Unsupported("mapping bound and exact string keys")
            output.extend(b"D" + struct.pack("<H", len(item)))
            for key, value in item.items():  # Preserve insertion order as well as values.
                visit(key, depth + 1)
                visit(value, depth + 1)
        elif type(item) is TensorBytes:
            size = _shape(item.shape)
            if type(item.data) is not bytes or len(item.data) != size:
                raise Unsupported("exact frozen storage bytes")
            if any((word & 0x7f800000) == 0x7f800000 for (word,) in struct.iter_unpack("<I", item.data)):
                raise Unsupported("finite F32 bit patterns")
            stats["tensor_shapes"].append(item.shape)
            stats["tensor_bytes"] += size
            if len(stats["tensor_shapes"]) > 9 or stats["tensor_bytes"] > 77824:
                raise Unsupported("bounded plain Tensor occurrences")
            output.extend(b"f" + bytes([len(item.shape)]))
            for dimension in item.shape:
                output.extend(struct.pack("<I", dimension))
            output.extend(struct.pack("<I", size) + item.data)
        else:
            raise Unsupported("unsupported payload type")
    visit(tree, 0)
    return bytes(output), stats

def _check(stats, env):
    if (stats["nodes"] > env.nodes or stats["string_bytes"] > env.string_bytes
            or sorted(stats["tensor_shapes"]) != sorted(env.tensor_shapes)
            or stats["tensor_bytes"] != env.tensor_bytes):
        raise Unsupported("actual complete state does not satisfy its fixed shape/metadata envelope")

def encode_tree(tree):
    env = infer_envelope(tree)
    raw, stats = _encode(tree)
    _check(stats, env)
    if len(raw) > env.serialized_bytes or len(raw) > MAX_BLOB:
        raise AssertionError("inductive wire bound violated")
    return raw, stats, env

def decode_tree(raw):
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_BLOB or raw[:8] != MAGIC:
        raise Unsupported("new typed wire magic and size")
    position, nodes, strings, tensors, tensor_bytes = 8, 0, 0, 0, 0
    def take(count):
        nonlocal position
        if count < 0 or position + count > len(raw):
            raise Unsupported("truncated typed tree")
        result = raw[position:position + count]
        position += count
        return result
    def visit(depth):
        nonlocal nodes, strings, tensors, tensor_bytes
        nodes += 1
        if nodes > MAX_NODES or depth > MAX_DEPTH:
            raise Unsupported("wire nesting/node bound")
        tag = take(1)
        if tag in (b"N", b"T", b"F"):
            return {b"N": None, b"T": True, b"F": False}[tag]
        if tag == b"I":
            return struct.unpack("<q", take(8))[0]
        if tag == b"S":
            count = struct.unpack("<I", take(4))[0]
            strings += count
            if strings > 98304:
                raise Unsupported("wire string bound")
            return take(count).decode("utf-8")
        if tag in (b"P", b"L", b"D"):
            count = struct.unpack("<H", take(2))[0]
            if count > (64 if tag == b"D" else 256):
                raise Unsupported("wire container bound")
            if tag == b"D":
                result = {}
                for _ in range(count):
                    key = visit(depth + 1)
                    if type(key) is not str or key in result:
                        raise Unsupported("unique string mapping keys")
                    result[key] = visit(depth + 1)
                return result
            result = [visit(depth + 1) for _ in range(count)]
            return tuple(result) if tag == b"P" else result
        if tag == b"f":
            rank = take(1)[0]
            if not 1 <= rank <= 4:
                raise Unsupported("wire tensor rank")
            shape = tuple(struct.unpack("<I", take(4))[0] for _ in range(rank))
            expected = _shape(shape)
            size = struct.unpack("<I", take(4))[0]
            tensors += 1
            tensor_bytes += size
            if size != expected or tensors > 9 or tensor_bytes > 77824:
                raise Unsupported("wire storage size")
            return TensorBytes(shape, take(size))
        raise Unsupported("unknown wire tag")
    tree = visit(0)
    if position != len(raw):
        raise Unsupported("trailing bytes")
    rebuilt, _, _ = encode_tree(tree)
    if rebuilt != raw:
        raise Unsupported("noncanonical typed value")
    return tree

def tree_identity(tree):
    """Exact original state_codec.tree_digest on this strictly smaller domain."""
    state = hashlib.sha256()
    size = 0
    def field(tag, data):
        nonlocal size
        size += len(data)
        if size > MAX_BLOB:
            raise Unsupported("original tree digest byte limit")
        state.update(tag + struct.pack("<Q", len(data)) + data)
    def visit(item):
        if type(item) is TensorBytes:
            metadata = json.dumps(["torch.float32", list(item.shape)],
                                  separators=(",", ":")).encode()
            field(b"T", metadata)
            field(b"B", item.data)
        elif type(item) is dict:
            field(b"D", str(len(item)).encode())
            for key in sorted(item):
                field(b"K", key.encode("utf-8"))
                visit(item[key])
        elif type(item) in (tuple, list):
            field(b"P" if type(item) is tuple else b"L", str(len(item)).encode())
            for child in item:
                visit(child)
        else:
            field(b"J", json.dumps(item, ensure_ascii=False,
                                   separators=(",", ":")).encode("utf-8"))
    encode_tree(tree)  # Enforce the same complete supported domain first.
    visit(tree)
    return state.hexdigest()
