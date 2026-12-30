"""Pinned Linux x86-64 HIA primitives for proposed weight joins and consistency votes."""
import base64
from copy import deepcopy
import ctypes
from hashlib import sha256
import json
from pathlib import Path
import platform
import tempfile

HERE=Path(__file__).resolve().parent
BIAS=1<<31
PINS={
    "pair_join16":(
        "306894b475967ee386f3b35c012d62f5c6a68486be79b7d38d6c73492ff920cc",
        "e4da1bc680ab4fa0bbff041a85cc4f6b9f404acbeb6416d973145392b4a2fbc8",
        "fa03268f64e77574e92bc6f1ce676fc495e3c188d33c4987edc380f6c3dad6aa"),
    "pair_pass3":(
        "d22d2db4c2ec921972609455c1261c8c80e5710db4c46eced6b24138454b5528",
        "6af63cf0e8e794c606741630dd9692f5efe24efb316a2d57acda6770f061059c",
        "8df8d0e1b36f24a53272cc0eae5ccf959ef3f07c2123db62207ded365369886e")
}


def _read(name):
    source=(HERE/(name+".core.json")).read_bytes()
    core=json.dumps(json.loads(source),sort_keys=True,separators=(",",":")).encode()
    image=base64.b64decode((HERE/(name+".so.base64")).read_text("ascii").strip(),validate=True)
    if tuple(sha256(data).hexdigest() for data in (source,core,image))!=PINS[name]:
        raise ValueError("HIA input mismatch")
    return image


def _load(name,arity,tempdir):
    image=_read(name)
    with tempfile.TemporaryDirectory(prefix="hia-pair-",dir=tempdir) as folder:
        target=Path(folder)/(name+".so")
        target.write_bytes(image)
        fn=getattr(ctypes.CDLL(str(target.resolve())),name)
        fn.argtypes=[ctypes.c_uint64]*arity
        fn.restype=ctypes.c_uint64
    return fn


def _word(v,low,high):
    if type(v) is not int or not low<=v<=high:
        raise ValueError("integer outside input profile")


class Native:
    """Native.accept is only a weak paired consistency filter, never authority."""
    def __init__(self,tempdir=None):
        if platform.system()!="Linux" or platform.machine() not in ("x86_64","AMD64"):
            raise OSError("Linux x86-64 required")
        self._join=_load("pair_join16",2,tempdir)
        self._accept=_load("pair_pass3",3,tempdir)
        self.calls={"join":0,"accept":0}

    def join(self,old,proposed):
        _word(old,0,16)
        _word(proposed,0,16)
        self.calls["join"]+=1
        return self._join(old,proposed)

    def accept(self,dev_delta,confirm_delta,protected_regressions):
        _word(dev_delta,-BIAS,BIAS-1)
        _word(confirm_delta,-BIAS,BIAS-1)
        _word(protected_regressions,0,2*BIAS-1)
        self.calls["accept"]+=1
        return self._accept(dev_delta+BIAS,confirm_delta+BIAS,protected_regressions)==1

    def field(self,base,patches,which):
        """Join selected sparse seven-entry rows in a new copy of base.lex.zh."""
        names=tuple(which)
        if len(set(names))!=len(names) or any(k not in patches for k in names):
            raise ValueError("duplicate or unknown generation")
        child=deepcopy(base)
        target=child["lex"]["zh"]
        for key in names:
            for address,row in patches[key].items():
                old=target.get(address,[0]*7)
                if len(old)!=7 or len(row)!=7:
                    raise ValueError("expected seven entries")
                target[address]=[self.join(a,b) for a,b in zip(old,row,strict=True)]
        return child
