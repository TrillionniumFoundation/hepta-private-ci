"""Lossless data-only decoding of already authenticated aggregate snapshots.

No dynamic imports, constructors, pickle, targets, initializer or model calls.
Class labels remain inert data until a separate explicit factory admits them.
"""
from dataclasses import dataclass
import io
import struct
import numpy as np
import n4_fraction

@dataclass(frozen=True)
class ClassWords:
    name:str
    fields:dict

@dataclass(frozen=True)
class ModuleWords:
    name:str
    source_file:object
    sha256:object

def class_fields(value,name,keys=None):
    if type(value) is not ClassWords or value.name!=name:
        raise ValueError("Wrong retained class: "+name)
    if keys is not None and set(value.fields)!=set(keys):
        raise ValueError("Retained class fields differ: "+name)
    return value.fields

def unpack(capture):
    if type(capture) is not dict or set(capture)!={"manifest","value","array_bytes","byte_values"}:
        raise ValueError("Complete original typed-reader return required")
    definitions={};memo={};active=set()
    def collect(value,depth=0):
        if depth>256:raise ValueError("Retained object depth bound")
        if type(value) is dict:
            if "object_id" in value:
                token=value["object_id"]
                if type(token) is not int or token<0 or token in definitions:
                    raise ValueError("Unique nonnegative retained object ID")
                definitions[token]=value
            for child in value.values():collect(child,depth+1)
        elif type(value) is list:
            for child in value:collect(child,depth+1)
    collect(capture["value"])
    def build(value,depth=0):
        if depth>256:raise ValueError("Decoded object depth bound")
        if value is None or type(value) in (str,bool,int):return value
        if type(value) is not dict:raise ValueError("Explicit typed scalar or object")
        keys=set(value)
        if keys==n4_fraction.FIELDS:return n4_fraction.decode(value)
        if keys=={"python_bytes","length"}:
            raw=capture["byte_values"][value["python_bytes"]]
            if type(raw) is not bytes or len(raw)!=value["length"]:raise ValueError("Byte extent differs")
            return raw
        if keys=={"python_float_hex","ieee754_le_hex"}:
            raw=bytes.fromhex(value["ieee754_le_hex"])
            if len(raw)!=8:raise ValueError("F64 scalar extent")
            result=struct.unpack("<d",raw)[0]
            if result.hex()!=value["python_float_hex"]:raise ValueError("F64 scalar display differs")
            return result
        if keys=={"numpy_scalar_dtype","raw_hex"}:
            dtype=np.dtype(value["numpy_scalar_dtype"]);raw=bytes.fromhex(value["raw_hex"])
            if dtype.hasobject or dtype.fields or len(raw)!=dtype.itemsize:raise ValueError("Unsafe scalar")
            return np.frombuffer(raw,dtype=dtype)[0]
        if keys=={"module","source_file","sha256"}:
            return ModuleWords(value["module"],value["source_file"],value["sha256"])
        if keys=={"object_ref"}:return object_value(value["object_ref"],depth+1)
        if "object_id" in value:return object_value(value["object_id"],depth+1)
        raise ValueError("Unknown retained scalar form")
    def object_value(token,depth):
        if type(token) is not int or token not in definitions:raise ValueError("Unknown object reference")
        if token in memo:return memo[token]
        if token in active:raise ValueError("Cycles outside frozen static baseline data contract")
        active.add(token);value=definitions[token];keys=set(value)
        if keys=={"object_id","array"}:
            info=value["array"];raw=capture["array_bytes"][info["content"]]
            if len(raw)!=info["bytes"] or len(raw)>64<<20:raise ValueError("Bounded original NPY extent")
            result=np.load(io.BytesIO(raw),allow_pickle=False)
            if (type(result) is not np.ndarray or result.dtype.hasobject or
                result.dtype.str!=info["dtype"] or list(result.shape)!=info["shape"]):
                raise ValueError("Original NPY type/shape differs")
            result.flags.writeable=False
        elif keys in ({"object_id","tuple"},{"object_id","list"}):
            kind="tuple" if "tuple" in value else "list"
            rows=[build(x,depth+1) for x in value[kind]]
            result=tuple(rows) if kind=="tuple" else rows
        elif keys=={"object_id","dict_items"}:
            result={}
            for key,child in value["dict_items"]:
                k=build(key,depth+1)
                if k in result:raise ValueError("Duplicate recovered dictionary key")
                result[k]=build(child,depth+1)
        elif keys=={"object_id","class","fields"}:
            fields={}
            for name,child in value["fields"]:
                if type(name) is not str or name in fields:raise ValueError("Duplicate class field")
                fields[name]=build(child,depth+1)
            result=ClassWords(value["class"],fields)
        else:raise ValueError("Unknown retained object form")
        active.remove(token);memo[token]=result;return result
    return build(capture["value"])
