"""Narrow typed readback for the fixed readout experiment; no model replay.

The actual recorder remains unchanged. This allowlist validates its snapshots
after capture. It never calls an owner/tape constructor or validate method:
the intentionally invalid R08 request must itself remain an exact original.
"""
from dataclasses import fields
from fractions import Fraction
import hashlib
import io
import json
import math
import struct
import numpy as np
import n4_fraction
import learned_mass_readout as learned
import natural400_readout as legacy

INTEGER_BITS=4096
MAX_OBJECTS=50000
MAX_VALUES=100000
MAX_ARRAY_WORDS=8192
REGISTRY={
    learned.Owner:("potentials","mix","identity"),
    learned.Tape:("owner","legacy_tape","masses","learned","output",
                  "exact_cell_mass_l1_units","identity"),
    legacy.StateWords:("boundary","active","age","escape","identity"),
    legacy.Tape:("state","output","mass_error","identity"),
}
CLASS_FIELDS={cls.__module__+"."+cls.__qualname__:names
              for cls,names in REGISTRY.items()}

def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def _stats():
    return {"values":0,"objects":0,"arrays":0,"array_word_bytes":0,
            "integers":0,"maximum_integer_bits":0,"fractions":0,
            "maximum_fraction_numerator_bits":0,"maximum_fraction_denominator_bits":0,
            "class_snapshots":{name:0 for name in CLASS_FIELDS}}

def _entered(stats,depth):
    stats["values"]+=1
    if depth>64 or stats["values"]>MAX_VALUES:
        raise ValueError("Fixed typed graph value/depth cap")

def _integer(value,stats):
    if type(value) is not int or abs(value).bit_length()>INTEGER_BITS:
        raise ValueError("Exact Python integer, at most 4096 bits")
    stats["integers"]+=1
    stats["maximum_integer_bits"]=max(stats["maximum_integer_bits"],abs(value).bit_length())
    return {"integer_decimal":str(value)}

def _fraction(value,stats):
    words=n4_fraction.encode(value)
    if n4_fraction.decode(words)!=value:raise ValueError("Canonical exact Fraction")
    stats["fractions"]+=1
    stats["maximum_fraction_numerator_bits"]=max(stats["maximum_fraction_numerator_bits"],abs(value.numerator).bit_length())
    stats["maximum_fraction_denominator_bits"]=max(stats["maximum_fraction_denominator_bits"],value.denominator.bit_length())
    return words

def _float(value):
    if type(value) is not float or not math.isfinite(value):
        raise ValueError("Finite exact Python F64 scalar")
    return {"python_float_hex":value.hex(),"ieee754_le_hex":struct.pack("<d",value).hex()}

def _array(value,stats):
    if (type(value) is not np.ndarray or value.dtype!=np.dtype("<f8")
        or value.dtype.metadata is not None or value.dtype.fields is not None
        or not 1<=value.ndim<=3 or not 1<=value.size<=MAX_ARRAY_WORDS
        or not np.isfinite(value).all()):
        raise ValueError("Small finite F64 arrays only, no object or structured dtype")
    raw=value.tobytes(order="C")
    stats["arrays"]+=1;stats["array_word_bytes"]+=len(raw)
    return {"dtype":"<f8","shape":list(value.shape),"word_bytes":len(raw),
            "word_sha256":hashlib.sha256(raw).hexdigest()}

def _done(graph,stats):
    raw=canonical(graph)
    return {"schema":"natural400.readout-typed-fingerprint.v1",
            "graph_bytes":len(raw),"graph_sha256":hashlib.sha256(raw).hexdigest(),
            "statistics":stats}

def snapshot(value):
    """Fingerprint current original words after the actual capture returned."""
    seen={};stats=_stats()
    def walk(x,depth=0):
        _entered(stats,depth)
        if x is None or type(x) in (str,bool):return x
        if type(x) is int:return _integer(x,stats)
        if type(x) is float:return _float(x)
        if type(x) is Fraction:return _fraction(x,stats)
        typ=type(x)
        if typ not in (np.ndarray,dict,tuple,list) and typ not in REGISTRY:
            raise TypeError("Type outside the four-class pure readout registry: "+str(typ))
        if id(x) in seen:return {"object_ref":seen[id(x)]}
        token=len(seen)
        if token>=MAX_OBJECTS:raise ValueError("Fixed typed object cap")
        seen[id(x)]=token;stats["objects"]+=1
        if typ is np.ndarray:return {"object_id":token,"array":_array(x,stats)}
        if typ is dict:
            if any(type(k) is not str for k in x):raise TypeError("String keys in this fixed profile")
            return {"object_id":token,"dict_items":[[walk(k,depth+1),walk(v,depth+1)] for k,v in x.items()]}
        if typ in (tuple,list):return {"object_id":token,typ.__name__:[walk(v,depth+1) for v in x]}
        names=REGISTRY[typ]
        if tuple(f.name for f in fields(x))!=names:raise TypeError("Exact frozen dataclass fields")
        name=typ.__module__+"."+typ.__qualname__;stats["class_snapshots"][name]+=1
        return {"object_id":token,"class":name,
                "fields":[[k,walk(getattr(x,k),depth+1)] for k in names]}
    return _done(walk(value),stats)

def decoded(capture):
    """Expand every retained word; permit only the explicitly frozen registry."""
    if set(capture)!={"manifest","value","array_bytes","byte_values"}:
        raise ValueError("Complete original reader result")
    if capture["byte_values"]:raise TypeError("No Python bytes values in the fixed pure8 graphs")
    seen=set();stats=_stats();used_arrays=set()
    def walk(x,depth=0):
        _entered(stats,depth)
        if x is None or type(x) in (str,bool):return x
        if type(x) is int:return _integer(x,stats)
        if type(x) is not dict:raise TypeError("Unexpected reader representation")
        keys=set(x)
        if keys==n4_fraction.FIELDS:return _fraction(n4_fraction.decode(x),stats)
        if keys=={"python_float_hex","ieee754_le_hex"}:
            raw=bytes.fromhex(x["ieee754_le_hex"])
            if len(raw)!=8:raise ValueError("One original F64 scalar")
            answer=_float(struct.unpack("<d",raw)[0])
            if answer!=x:raise ValueError("Original scalar words/display")
            return answer
        if keys=={"object_ref"}:
            if type(x["object_ref"]) is not int or x["object_ref"] not in seen:
                raise ValueError("Already expanded object alias required")
            return x
        token=x.get("object_id")
        if type(token) is not int or token!=len(seen) or token>=MAX_OBJECTS:
            raise ValueError("Ordered unique typed object token")
        seen.add(token);stats["objects"]+=1
        if keys=={"object_id","array"}:
            row=x["array"];key=row["content"]
            if set(row)!={"content","dtype","shape","bytes"} or key not in capture["array_bytes"]:
                raise ValueError("Complete NPY array descriptor")
            raw=capture["array_bytes"][key]
            if len(raw)!=row["bytes"]:raise ValueError("Full original NPY length")
            stream=io.BytesIO(raw)
            array=np.load(stream,allow_pickle=False)
            if stream.tell()!=len(raw) or array.dtype.str!=row["dtype"] or list(array.shape)!=row["shape"]:
                raise ValueError("Complete NPY EOF/type/shape")
            used_arrays.add(key)
            return {"object_id":token,"array":_array(array,stats)}
        if keys=={"object_id","dict_items"}:
            items=x["dict_items"]
            if (type(items) is not list or any(type(p) is not list or len(p)!=2 or type(p[0]) is not str for p in items)
                or len({p[0] for p in items})!=len(items)):
                raise TypeError("Original ordered unique string-key dictionary")
            return {"object_id":token,"dict_items":[[walk(k,depth+1),walk(v,depth+1)] for k,v in items]}
        for kind in ("tuple","list"):
            if keys=={"object_id",kind}:
                if type(x[kind]) is not list:raise TypeError("Typed container items")
                return {"object_id":token,kind:[walk(v,depth+1) for v in x[kind]]}
        if keys=={"object_id","class","fields"}:
            name=x["class"];items=x["fields"]
            if (name not in CLASS_FIELDS or type(items) is not list
                or any(type(p) is not list or len(p)!=2 for p in items)
                or tuple(p[0] for p in items)!=CLASS_FIELDS[name]):
                raise TypeError("Frozen four-class field registry")
            stats["class_snapshots"][name]+=1
            return {"object_id":token,"class":name,
                    "fields":[[k,walk(v,depth+1)] for k,v in items]}
        raise TypeError("Unregistered typed reader object")
    graph=walk(capture["value"])
    if used_arrays!=set(capture["array_bytes"]):raise ValueError("Every returned NPY must be consumed")
    return _done(graph,stats)

def json_projection(value):
    """Explicit reporting projection; the actual typed original is in frames.

    Tuples become JSON lists only in this named projection. Fractions and large
    integers stay tagged exact decimal scalars; no float/string substitution.
    """
    if value is None or type(value) in (str,bool):return value
    if type(value) is int:
        if abs(value).bit_length()>INTEGER_BITS:raise ValueError("Reporting integer cap")
        return value if abs(value)<2**53 else {"integer_decimal":str(value)}
    if type(value) is float:
        if not math.isfinite(value):raise ValueError("Finite reporting float")
        return value
    if type(value) is Fraction:return n4_fraction.encode(value)
    if type(value) in (tuple,list):return [json_projection(v) for v in value]
    if type(value) is dict:
        if any(type(k) is not str for k in value):raise TypeError("String report keys")
        return {k:json_projection(v) for k,v in value.items()}
    raise TypeError("Only the explicit scalar/container result projection")
