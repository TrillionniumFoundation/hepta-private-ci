"""Exact bounded decimal expressions with HIA v9 digit arithmetic."""
import ctypes as C
from collections import Counter
import hashlib
import importlib.util
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading

HERE=Path(__file__).resolve().parent
if str(HERE) not in sys.path:sys.path.insert(0,str(HERE))
from field_program import compose, FRAME, HEADER, LIMBS, OUT
OPS=("add","diff","mul","div","rdiv")
FORM=re.compile(r"(0|[1-9][0-9]*)(?:\.([0-9]+))?")
DIGITS="0123456789"
_BUILD_LOCK=threading.RLock()
LIMIT=64
SCALE=LIMIT-1
MODEL="0be0ce6d4cfa0cfb6242db5cc5ed469f65275ec991c52a401752f198b542548d"
PHYSICAL="de90d0f5a7edd5b366a5abcec19084e83d7270b4a184617316d6a45301502e28"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def _load(deps,checkpoint,base,tmp):
    if checkpoint is None:
        folder=HERE.parent/"arithmetic_cell"
        if digest((folder/'arithmetic.js').read_bytes())!='9250511551c32d19f597a6f6f00dabbb566ec0cc1785b10ee0d29adc4678b153':
            raise ValueError("version")
        js="import {makeArithmetic} from './arithmetic.js';process.stdout.write(Buffer.from(makeArithmetic().weights().buffer))"
        packet=subprocess.check_output(["node","--input-type=module","-e",js],cwd=folder)
        if digest(packet)!=MODEL:raise ValueError("numerical checkpoint")
        return packet,{"kind":"cell"}
    # Reuse the physical archive extractor. No language examples or test answers are loaded.
    if not __debug__:raise RuntimeError("archive checks require assertions")
    tier=Path(checkpoint).resolve()
    if tier.name!="1B":raise ValueError("physical checkpoint must be a 1B directory")
    repo=Path(base).resolve() if base is not None else deps.parent/'base'
    old=sys.path[:]
    scoped=lambda key:key=="program_v2" or key.startswith("program_v2.") or key in ("archive","compose")
    previous={k:sys.modules.pop(k) for k in list(sys.modules) if scoped(k)}
    try:
        sys.path.insert(0,str(HERE.parent/"story_hia"))
        import archive
        if Path(archive.__file__).resolve()!=HERE.parent/"story_hia"/"archive.py":
            raise ValueError("unexpected archive module")
        prog,store=archive.sources(repo,tmp)
        info,packed=archive.archive(prog,store,tier.parent,'10')
        if digest(packed.tobytes())!=PHYSICAL or info['Q22']!=[386063,119570]:
            raise ValueError("physical profile")
        return packed[5:,:10,:].tobytes(),{"kind":"1B","manifest":info["manifest"],"full_plane":PHYSICAL}
    finally:
        for key in list(sys.modules):
            if scoped(key):sys.modules.pop(key)
        sys.modules.update(previous)
        sys.path[:]=old


def _image(deps,mode,tmp):
    spec=importlib.util.spec_from_file_location("_field_probe",HERE.parent/"action_native"/"probe.py")
    probe=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(probe)
    old=sys.path[:]
    try:
        _,native=probe.prepare(deps)
        from hepta import hia_agent_assembly
        text=compose(mode)
        core=hia_agent_assembly.assemble_program(text)
        obj=native.emit_program_machine(core,foreign_buffer_exports=(
            ('fieldcalc',1<<20),('quantize',1<<20)))
        first,second=tmp/"one.so",tmp/"two.so"
        for p in [first,second]:
            native.compile_program_machine(obj,program=core,output=p,linker='ld')
        if first.read_bytes()!=second.read_bytes():raise ValueError("native emission disagreement")
        image=C.CDLL(str(first))
        for fn in image.fieldcalc,image.quantize:
            fn.argtypes=[C.c_void_p,C.c_size_t,C.c_void_p,C.c_size_t]
            fn.restype=C.c_uint32
        return image,dict(asm=digest(text.encode('ascii')),core=core.sha256,
                          object=digest(obj.object_bytes),elf=digest(first.read_bytes()))
    finally:
        sys.path[:]=old


def split_decimal(value):
    if type(value) is not str or len(value)>LIMIT+1:return None
    match=FORM.fullmatch(value)
    if not match:return None
    whole=match[1];fraction=match[2] or ""
    if len(whole)+len(fraction)>LIMIT:return None
    fraction=fraction.rstrip("0")
    return (whole+fraction).lstrip("0") or "0",len(fraction)


def position(digits,scale):
    if not scale:return digits
    padded=digits.rjust(scale+1,"0")
    left,right=padded[:-scale],padded[-scale:].rstrip("0")
    return left+"."+right if right else left


def prepare(op,x,y):
    if type(op) is not str or op not in OPS:return None
    u,v=split_decimal(x),split_decimal(y)
    if u is None or v is None:return None
    left,a=u;right,b=v
    if op=="mul":
        places=a+b
    else:
        places=max(a,b)
        left=(left+"0"*(places-a)).lstrip("0") or "0"
        right=(right+"0"*(places-b)).lstrip("0") or "0"
        if op in ("div","rdiv"):
            places=SCALE
            if op=="div":left+="0"*SCALE
            else:right+="0"*SCALE
    if max(len(left),len(right))>190:raise ValueError("limb bound violated")
    limbs=b"".join(bytes(DIGITS.index(d) for d in reversed(s)).ljust(LIMBS,b'\0')
                  for s in (left,right))
    header=HEADER+bytes((OPS.index(op),len(left),len(right),0))
    return header+limbs,places


def summarize(c):
    return dict(calls=c["calls"],native_calls=c["native_calls"],answers=c["ok"],
                rejected=c["calls"]-c["ok"],digit_calls={k:c[k] for k in ("add","sub","mul")},
                by_reason={k:c[k] for k in ("invalid","zero","remainder","capacity","fault","upstream")})


class DecimalCell:
    """One reusable native image. The context manager releases its private references."""
    def __init__(self,deps,checkpoint=None,*,base=None):
        if sys.byteorder!="little":raise RuntimeError("little endian only")
        path=Path(deps).resolve()
        self._lock=threading.RLock()
        with _BUILD_LOCK,tempfile.TemporaryDirectory() as td:
            tmp=Path(td)
            packet,info=_load(path,checkpoint,base,tmp)
            self._image,program=_image(path,checkpoint is not None,tmp)
            data=C.create_string_buffer(92160)
            if self._image.quantize(packet,len(packet),data,len(data)):
                raise ValueError("quantization rejected")
            self.identity={**info,**program,"source":digest(packet),"model":digest(data.raw)}
            self._src=C.create_string_buffer(bytes(12+2*LIMBS)+data.raw+bytes(4),FRAME)
            self._dst=(C.c_ubyte*OUT)()
        self._counts=Counter()
        self._batch=None
        self.last_status=None

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.close()

    def close(self):
        with self._lock:
            self._image=self._src=self._dst=None

    def stats(self):
        with self._lock:
            return {**summarize(self._counts),"last_status":self.last_status,
                    "last_batch":summarize(self._batch) if self._batch is not None else None}

    def _end(self,code,value=None):
        self._counts["calls"]+=1
        self._counts[code]+=1
        self.last_status=code
        return value

    def run(self,op,x,y):
        with self._lock:
            if self._image is None:raise RuntimeError("closed")
            pre=prepare(op,x,y)
            if pre is None:return self._end("invalid")
            packed,places=pre
            C.memmove(self._src,packed,len(packed))
            self._counts["native_calls"]+=1
            if self._image.fieldcalc(self._src,FRAME,self._dst,OUT):
                return self._end("fault")
            out=self._dst
            for i,k in enumerate(("add","sub","mul")):
                self._counts[k]+=int.from_bytes(bytes(out[388+8*i:396+8*i]),"little")
            if out[195]:
                return self._end({1:"remainder",2:"zero"}.get(out[195],"fault"))
            n=out[193]
            if not 1<=n<=LIMBS or out[192] or any(x>9 for x in out[:n]):
                return self._end("fault")
            value=position("".join(DIGITS[v] for v in reversed(out[:n])),places)
            if split_decimal(value) is None:return self._end("capacity")
            return self._end("ok",value)

    def batch(self,rows):
        with self._lock:
            start=self._counts.copy()
            results=[self.run(*r) if type(r) in (tuple,list) and len(r)==3 else self._end("invalid")
                     for r in rows]
            self._batch=self._counts-start
            return results

    def evaluate(self,tree):
        """Nested (op,left,right) tuples. No expression strings or implicit coercion."""
        with self._lock:
            budget=63
            def visit(t,depth):
                nonlocal budget
                if type(t) is str:
                    z=split_decimal(t)
                    return position(*z) if z is not None else self._end("invalid")
                if (depth>=12 or budget<=0 or type(t) not in (tuple,list) or len(t)!=3 or
                    type(t[0]) is not str or t[0] not in OPS):
                    return self._end("invalid")
                budget-=1
                x=visit(t[1],depth+1)
                if x is None:return self._end("upstream")
                y=visit(t[2],depth+1)
                if y is None:return self._end("upstream")
                return self.run(t[0],x,y)
            return visit(tree,0)
