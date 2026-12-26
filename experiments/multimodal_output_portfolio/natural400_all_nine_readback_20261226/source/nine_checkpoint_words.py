"""Read the six existing NPZ weight files without importing NumPy or a model."""
import ast
import hashlib
import io
import math
import struct
import zipfile

INPUT = (("stem_w",(4,4,768)),("stem_b",(4,4)),
         ("fusion_w",(5,20)),("fusion_b",(5,)))
DIMS = (16448,3072,16000,12288)
HEAD = tuple((name+str(m),shape) for m,d in enumerate(DIMS)
             for name,shape in (("head_w",(d,16)),("head_b",(d,))))
CONTROL = (("body",(76,)),("adapter",(8,6)),("driver_raw",(2,5)),
           ("actor_w",(15,3)),("actor_b",(3,)))
LAYOUT = INPUT+HEAD+CONTROL
KERNEL = (("kernel_weight",(15,2)),("kernel_bias",(2,)))
ALL = LAYOUT+KERNEL
WORDS = 825327
MAX_NPZ = 8 << 20

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def _npy(raw,shape,bound):
    if type(raw) is not bytes or len(raw)>MAX_NPZ or raw[:6]!=b"\x93NUMPY":
        raise ValueError("Bounded original NPY bytes required")
    version=raw[6:8]
    if version==b"\x01\x00" and len(raw)>=10:
        start=10;length=struct.unpack_from("<H",raw,8)[0]
    elif version in (b"\x02\x00",b"\x03\x00") and len(raw)>=12:
        start=12;length=struct.unpack_from("<I",raw,8)[0]
    else:raise ValueError("Unsupported original NPY header")
    if not 0<length<=65536 or start+length>len(raw):
        raise ValueError("NPY header extent")
    text=raw[start:start+length].decode("utf-8" if version==b"\x03\x00" else "latin1")
    syntax=ast.parse(text.strip(),mode="eval").body
    if type(syntax) is not ast.Dict:
        raise ValueError("NPY dictionary header")
    keys=[ast.literal_eval(k) for k in syntax.keys]
    if len(set(keys))!=len(keys):raise ValueError("Duplicate NPY fields")
    h=ast.literal_eval(syntax)
    if (set(h)!={"descr","fortran_order","shape"} or h["descr"]!="<f8"
        or h["fortran_order"] is not False or type(h["shape"]) is not tuple
        or any(type(n) is not int for n in h["shape"]) or h["shape"]!=shape):
        raise ValueError("Exact little-endian C-order F64 layout required")
    count=math.prod(shape);body=raw[start+length:]
    if len(body)!=8*count:raise ValueError("Exact NPY word count")
    for (x,) in struct.iter_unpack("<d",body):
        if not math.isfinite(x) or (bound is not None and abs(x)>bound):
            raise ValueError("Original finite parameter box or kernel domain")
    return body

def _seal(domain,items,arrays):
    h=hashlib.sha256(domain.encode("ascii")+b"\0")
    for name,shape,array_name in items:
        h.update(name.encode("ascii")+b"\0"+repr(shape).encode("ascii")+b"\0")
        h.update(arrays[array_name])
    return h.hexdigest()

def inspect_npz(raw):
    """Metadata/word validation only. Return a report and original C-order bytes."""
    if type(raw) is not bytes or not 0<len(raw)<=MAX_NPZ:
        raise ValueError("Original NPZ size bound")
    names={name+".npy" for name,_ in ALL};arrays={};rows={}
    with zipfile.ZipFile(io.BytesIO(raw),"r") as z:
        infos=z.infolist()
        if (len(infos)!=19 or len({i.filename for i in infos})!=19
            or {i.filename for i in infos}!=names or z.comment
            or any(i.is_dir() or i.flag_bits&1 or i.compress_type!=zipfile.ZIP_STORED
                   or not 0<i.file_size<=MAX_NPZ for i in infos)
            or sum(i.file_size for i in infos)>MAX_NPZ):
            raise ValueError("Original np.savez nineteen-member bounded archive")
        for name,shape in ALL:
            member=z.read(name+".npy")  # Complete CRC validation by stdlib ZipFile.
            bound=16 if name in dict(CONTROL) else (None if name.startswith("kernel_") else 4)
            body=_npy(member,shape,bound)
            arrays[name]=body
            rows[name]={"dtype":"<f8","shape":list(shape),"words":len(body)//8,
                "data_sha256":digest(body),"npy_bytes":len(member),"npy_sha256":digest(member)}
    if sum(len(arrays[n])//8 for n,_ in LAYOUT)!=WORDS:
        raise ValueError("Complete seventeen-block count")
    inp=_seal("natural400.input.weights.v1",((n,s,n) for n,s in INPUT),arrays)
    head_items=tuple((label+str(m),s,name+str(m)) for m,d in enumerate(DIMS)
        for label,name,s in (("weight","head_w",(d,16)),("bias","head_b",(d,))))
    head=_seal("natural400.head.owner.v1",head_items,arrays)
    owner=_seal("natural400.core.owner.v1:"+inp+":"+head,
                ((n,s,n) for n,s in CONTROL),arrays)
    parameter=_seal("natural400.training.parameters.v1",((n,s,n) for n,s in LAYOUT),arrays)
    kernel=digest(b"hepta.natural400.internal-innovation.v1"+
                  arrays["kernel_weight"]+arrays["kernel_bias"])
    return {"bytes":len(raw),"sha256":digest(raw),"arrays":rows,"input_identity":inp,
        "head_identity":head,"owner_identity":owner,"parameter_identity":parameter,
        "kernel_source_id":kernel,"parameter_words":WORDS,"frozen_kernel_words":32,
        "optimizer_state_words":0,"model_imports":0,"new_parameters":False},arrays

def identical(a,b):
    return set(a)==set(b)=={n for n,_ in ALL} and all(a[n]==b[n] for n,_ in ALL)

def changed_words(original,current):
    result={}
    for name,_ in LAYOUT:
        a,b=original[name],current[name]
        if len(a)!=len(b):raise ValueError("Changed checkpoint layout")
        result[name]=sum(a[i:i+8]!=b[i:i+8] for i in range(0,len(a),8))
    return result
