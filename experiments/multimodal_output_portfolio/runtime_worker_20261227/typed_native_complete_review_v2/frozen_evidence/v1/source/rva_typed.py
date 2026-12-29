"""Independent inert-only v2 adapter; vendor decoder remains unchanged.
Original stored graph traversal is counted before decoding, with fixed4M cap.
Content-identical arrays share one immutable original NPY-backed buffer; no
owner constructor, numerical forward or mutable array cache is used.
No model-class restoration is permitted.
"""
from dataclasses import fields
import io
import ast
import hashlib
import struct
import numpy as np
import n4_fraction

INERT = "__retained_class__"

def count_capture_nodes(capture):
    """Count exactly the visits made by decode_capture, without creating values.

    The qualified frame reader has already checked every node/content hash,
    array, bytes record, reference and depth. This independent count includes
    scalar media samples; it is not merely a count of interned object nodes.
    """
    stack=[(capture['value'],0)];visits=0;max_depth=0;objects=0;refs=0
    while stack:
        v,d=stack.pop();visits+=1;max_depth=max(max_depth,d)
        if visits>4_000_000 or d>256:raise ValueError('Independent complete descriptor visit bound4M/depth256')
        if v is None or type(v) in (str,bool,int):continue
        if type(v) is not dict:raise TypeError('Original typed descriptor required')
        keys=set(v)
        if keys in (n4_fraction.FIELDS,{'python_float_hex','ieee754_le_hex'},
                    {'numpy_scalar_dtype','raw_hex'},{'python_bytes','length'},{'module','source_file','sha256'}):continue
        if keys=={'object_ref'}:refs+=1;continue
        objects+=1
        if keys=={'object_id','array'}:continue
        if keys in ({'object_id','tuple'},{'object_id','list'}):
            rows=v['tuple'] if 'tuple' in v else v['list']
            stack.extend((x,d+1) for x in reversed(rows))
        elif keys=={'object_id','dict_items'}:
            for k,x in reversed(v['dict_items']):stack.extend(((x,d+1),(k,d+1)))
        elif keys=={'object_id','class','fields'}:
            stack.extend((x,d+1) for _,x in reversed(v['fields']))
        else:raise ValueError('Unknown original descriptor')
    return {'descriptor_visits':visits,'max_depth':max_depth,'unique_object_descriptors':objects,
            'object_references':refs,'fixed_visit_cap':4_000_000,'fixed_depth_cap':256}


ARRAY_CACHE={}
ARRAY_BYTES=0

def immutable_array(raw,row):
    global ARRAY_BYTES
    key=row["content"]
    # Original RecordReader hashes this exact content on every read.
    if len(raw)>16<<20 or hashlib.sha256(raw).hexdigest()!=key.split(":",1)[1]:raise ValueError("Original NPY content identity")
    if key in ARRAY_CACHE:
        a=ARRAY_CACHE[key]
        if a.dtype.str!=row["dtype"] or list(a.shape)!=row["shape"]:raise ValueError("Shared immutable NPY descriptor differs")
        return a
    ver=tuple(raw[6:8]);width=2 if ver==(1,0) else 4
    size=int.from_bytes(raw[8:8+width],"little");offset=8+width+size
    header=ast.literal_eval(raw[8+width:offset].decode("utf8" if ver==(3,0) else "latin1"))
    dtype=np.dtype(header["descr"]);shape=header["shape"]
    if dtype.hasobject or dtype.fields is not None or dtype.str!=row["dtype"] or list(shape)!=row["shape"]:raise ValueError("Original safe numeric array")
    if ARRAY_BYTES+len(raw)>256<<20:raise ValueError("Fixed256MiB unique content cache")
    a=np.ndarray(shape=shape,dtype=dtype,buffer=raw,offset=offset,order="F" if header["fortran_order"] else "C")
    a.setflags(write=False);ARRAY_CACHE[key]=a;ARRAY_BYTES+=len(raw)
    return a

def decode_capture(capture, *, actual_actor24_classes=False):
    """Actual classes require a separately authenticated original actor24 capture.

    Only its saved fields and seals are restored. No initializer/forward runs;
    an old Tree is never renamed, missing fields are never manufactured. The
    consumer verifies completed normal/source/archive/capture admission first.
    """
    if actual_actor24_classes is not False:
        raise TypeError("Only inert original words, no model class restoration")
    allowed = {}
    seen, active = {}, set()
    count = 0
    def walk(value, depth=0):
        nonlocal count
        count += 1
        if count > 4_000_000 or depth > 256:
            raise ValueError("Finite retained graph bound")
        if value is None or type(value) in (str, bool, int):
            return value
        if type(value) is not dict:
            raise TypeError("Original independent-reader descriptor")
        keys = set(value)
        if keys == n4_fraction.FIELDS:
            return n4_fraction.decode(value)
        if keys == {"python_float_hex", "ieee754_le_hex"}:
            item = struct.unpack("<d", bytes.fromhex(value["ieee754_le_hex"]))[0]
            if item.hex() != value["python_float_hex"]:
                raise ValueError("Exact original scalar word")
            return item
        if keys == {"numpy_scalar_dtype", "raw_hex"}:
            dtype = np.dtype(value["numpy_scalar_dtype"])
            raw = bytes.fromhex(value["raw_hex"])
            if dtype.hasobject or dtype.fields is not None or len(raw) != dtype.itemsize:
                raise ValueError("Bounded numeric original scalar")
            return np.frombuffer(raw, dtype=dtype)[0]
        if keys == {"python_bytes", "length"}:
            raw = capture["byte_values"][value["python_bytes"]]
            if type(raw) is not bytes or len(raw) != value["length"]:
                raise ValueError("Original immutable payload words")
            return raw
        if keys == {"module", "source_file", "sha256"}:
            return dict(value)
        if keys == {"object_ref"}:
            token = value["object_ref"]
            if token in active or token not in seen:
                raise ValueError("No absent/cyclic retained model objects")
            return seen[token]
        token = value.get("object_id")
        if type(token) is not int or token in seen or token in active:
            raise ValueError("Unique expanded object identifier")
        active.add(token)
        if keys == {"object_id", "array"}:
            row = value["array"]
            raw = capture["array_bytes"][row["content"]]
            if len(raw) > 16 << 20:
                raise ValueError("Bounded retained numerical array")
            result = immutable_array(raw,row)
            if (type(result) is not np.ndarray or result.dtype.hasobject
                    or result.dtype.str != row["dtype"] or list(result.shape) != row["shape"]):
                raise ValueError("Array declaration differs")
            result.setflags(write=False)
        elif keys == {"object_id", "tuple"}:
            result = tuple(walk(v, depth + 1) for v in value["tuple"])
        elif keys == {"object_id", "list"}:
            result = [walk(v, depth + 1) for v in value["list"]]
        elif keys == {"object_id", "dict_items"}:
            result = {}
            for key, item in value["dict_items"]:
                key = walk(key, depth + 1)
                if key in result:
                    raise ValueError("Duplicate original mapping key")
                result[key] = walk(item, depth + 1)
        elif keys == {"object_id", "class", "fields"}:
            supplied = value["fields"]
            if len({name for name, _ in supplied}) != len(supplied):
                raise ValueError("Duplicate retained field")
            if actual_actor24_classes:
                cls = allowed.get(value["class"])
                if cls is None or tuple(name for name, _ in supplied) != tuple(f.name for f in fields(cls)):
                    raise ValueError("Only complete frozen actor24 dataclass fields")
                result = object.__new__(cls)
                for name, item in supplied:
                    object.__setattr__(result, name, walk(item, depth + 1))
            else:
                result = {INERT: value["class"]}
                for name, item in supplied:
                    if name == INERT:
                        raise ValueError("Reserved inert field")
                    result[name] = walk(item, depth + 1)
        else:
            raise ValueError("No opaque module/Path/loader or unsupported descriptor")
        active.remove(token); seen[token] = result
        return result
    return walk(capture["value"])
