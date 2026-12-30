"""Explicit read-only optical inference from exact legacy key bytes. No silent fallback."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
ENGINE=HERE.parent
PIN="87e12fffe96a18e8939bf7b71502a9291ec44c432c7ba33798f082c8843fd4ce"
MAGIC=b"HPAK\x01\x00\x03\x00"
SPEC=(
    ((3823,384),"<f8","defe8303e096080ae86cb865413a13835c43e008c1cb71847f50efd9071c66cb"),
    ((1620,384),"<f8","a8b834ea011091d2760ad2454d6a6426084735269f00d403400ae704034d5b12"),
    ((1620,),"<i2","de7debfc80330b88e89c94131154413e1f44ff0dd9a955767cfbca181ec45ced"),
)
SIZE=16724200
PINS={
    "run_stem.py":"6ad4049a18a395644388ec165923013a9bc0ddd89ee2a072f5672e68a697bc3a",
    "digit_pipeline/pipeline.py":"5574996a1072d0eaffa319cd23612820a1421bfbcb83c8d03ec5455aa12b9f4d",
    "optical/RESULTS.json":"fcb27b2e8b0e8f6c151f525121d66ff9bb826596ae4e5daf380856c1b78cb9b6",
    "optical_balance/RESTORED.json":"00889f873475de9410d1d613dd6715d99398027687c3b7b9ee00b6d9f2d39f6a",
}


def require(value,message):
    if not value:
        raise ValueError(message)


def digest(blob):
    return sha256(blob).hexdigest()


def validate_sources():
    for path,expected in PINS.items():
        require(digest((ENGINE/path).read_bytes())==expected,"unexpected source "+path)


validate_sources()
sys.path.insert(0,str(ENGINE))
import run_stem as rs
opt=rs.opt


def validate():
    validate_sources()
    for name,expected in rs.p.PINS.items():
        require(digest((ENGINE/name).read_bytes())==expected,"unrecognized dependency "+name)
    require(opt.identity()==json.loads((ENGINE/"optical/LOCK.json").read_bytes()),"optical identity")
    meta=json.loads((ENGINE/"optical/RESULTS.json").read_bytes())
    require(meta["fields"]["inherited_clock"]["key_fingerprint"]==PIN,"unknown projection")
    return meta


def descriptor(shape,dtype):
    return str((shape,dtype)).encode("ascii")


def export(model,path):
    """Only a freshly verified upstream model is a supported export source."""
    metadata=validate()
    require(type(model) is rs.Offline,"expected original Offline instance")
    c,y,x,_=model.optical
    require(model.models["pen"]==metadata["reads"]["inherited"]["source"],"pen parent")
    require(opt.fingerprint(x,c,y)==PIN,"refuse rebuilt projection")
    chunks=[MAGIC]
    for a,(shape,dtype,identifier) in zip((x,c,y),SPEC,strict=True):
        require(a.shape==shape and a.dtype.str==dtype,"shape or dtype")
        raw=a.tobytes(order="C")
        require(digest(raw)==identifier,"unexpected component")
        chunks.extend((descriptor(shape,dtype),raw))
    data=b"".join(chunks)
    require(len(data)==SIZE and digest(memoryview(data)[len(MAGIC):])==PIN,"format")
    with Path(path).open("xb") as stream:
        stream.write(data)
    return digest(data)


def parse(data):
    """Fixed component layout. No arbitrary shapes, offsets, object codecs or dtype parsing."""
    require(type(data) is bytes and len(data)==SIZE,"immutable input and exact size required")
    require(data.startswith(MAGIC),"magic, version or count mismatch")
    pos=len(MAGIC)
    arrays=[]
    for shape,dtype,expected in SPEC:
        prefix=descriptor(shape,dtype)
        require(data.startswith(prefix,pos),"incorrect descriptor")
        pos+=len(prefix)
        size=int(np.prod(shape))*np.dtype(dtype).itemsize
        raw=data[pos:pos+size]
        require(digest(raw)==expected,"unexpected bytes in component")
        a=np.frombuffer(raw,dtype=dtype).reshape(shape)
        require(not a.flags.writeable and a.flags.c_contiguous and a.flags.aligned,"array backing")
        arrays.append(a)
        pos+=size
    require(pos==len(data) and digest(memoryview(data)[len(MAGIC):])==PIN,"payload")
    require(opt.fingerprint(*arrays)==PIN,"legacy byte fingerprint")
    return tuple(arrays)


def field(variant):
    meta=validate()
    require(variant in ("inherited","balanced"),"unknown optical variant")
    if variant=="inherited":
        path="optical/weights/inherited.f32"
        expected=meta["fields"]["inherited_clock"]["field_sha256"]
        model=expected
        bias=None
    else:
        path="optical_balance/weights/balanced.f32"
        raw=(ENGINE/"optical_balance/RESTORED.json").read_bytes()
        require(digest(raw)==rs.BIAS,"balanced offset")
        info=json.loads(raw)
        expected=info["field"]
        bias=np.frombuffer(np.array(info["bias"],"<f8").tobytes(),dtype="<f8")
        require(bias.shape==(10,) and np.isfinite(bias).all() and abs(bias.sum())<1e-11,"offset")
        model=digest(rs.p.encode([PIN,expected,rs.BIAS]))
    raw=(ENGINE/path).read_bytes()
    require(len(raw)==3823*10*4 and digest(raw)==expected,"field bytes")
    matrix=np.frombuffer(raw,dtype="<f4").reshape(3823,10)
    require(np.isfinite(matrix).all() and np.max(abs(matrix.sum(1)-1))<1e-6,"readout")
    return matrix,bias,model


@dataclass(frozen=True,init=False)
class ReadOnlyOptical:
    """An optical-only adapter. It does not instantiate or replace the upstream pipeline."""
    optical:tuple
    variant:str
    bias:object
    model_id:str

    def __init__(self,path,variant="inherited"):
        with Path(path).open("rb") as source:
            x,c,y=parse(source.read(SIZE+1))
        matrix,bias,identifier=field(variant)
        object.__setattr__(self,"optical",(c,y,x,matrix))
        object.__setattr__(self,"variant",variant)
        object.__setattr__(self,"bias",bias)
        object.__setattr__(self,"model_id",identifier)

    def scores(self,images):
        # The two original formulas and sensor validator are called without modification.
        return rs.Offline.scores(self,images)
