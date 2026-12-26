"""Check direct row conversion, full bit placement, and atomic refusal of invalid frames."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

from flex_data import Environment, split, routes
from loop_active import NATIVE
from loop_compile import HERE, checked
from planes_active import session
from planes_fixture import fixture
from planes_read import parse, check
from planes_rows import rows
from planes_validate import cases, compile_model


def direct(native,array):
    status, out = native.call(array.tobytes(),len(array))
    check(status == 0,"raw observations")
    return list(out)


def refuse(kernel,source,n,status):
    rc,out = kernel.call(source,n)
    check(rc == status and out == bytes([165])*n,"atomic refusal")


def qualify(kernel,expected):
    data = cases().reshape(-1,64,6)
    trace = sha256()
    count = 0
    for shift in range(64):
        shifted = np.roll(data,shift,axis=1)
        target = np.roll(np.frombuffer(expected,np.uint8).reshape(-1,64),shift,axis=1)
        for x,y in zip(shifted,target,strict=True):
            out = bytes(direct(kernel,x))
            check(out==y.tobytes(),"decoded rows")
            trace.update(out)
            count += len(out)
    wrong_lengths = invalid = valid = 0
    for size in range(66):
        for n in range(391):
            if 1<=size<=64 and n==6*size:
                check(bytes(direct(kernel,data[-1,:size]))==expected[-64:][:size],"tail")
                valid += 1
            else:
                refuse(kernel,bytes(n),size,100)
                wrong_lengths += 1
    for size in range(1,65):
        frame = bytearray(data[-1,:size].tobytes())
        for pos in range(len(frame)):
            old = frame[pos]
            for value in (4,255):
                frame[pos] = value
                refuse(kernel,bytes(frame),size,101)
                invalid += 1
            frame[pos] = old
    for c in range(4,256):
        refuse(kernel,bytes(383)+bytes([c]),64,101)
        invalid += 1
    return dict(placements=count, valid_lengths=valid, output=trace.hexdigest(),
                invalid_field_checks=invalid, invalid_length_checks=wrong_lengths)


def run(hia,compiler,folder=None):
    result = {}
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        controls = fixture(root)
        for name,reference in zip(("original","alternate"),controls,strict=True):
            kernel, meta = compile_model(root,name,hia,compiler,rows)
            result[name] = dict(meta,**qualify(kernel,reference))
            if name=="original" and folder is not None:
                nodes = parse(root/"original.json",root/"original.npz")
                _, exposed = routes(folder)
                _, held = split(Environment(folder).airports,exposed)
                prior = json.loads(checked(HERE/"pool_native.json",NATIVE))
                replay = {p:session(folder,held,p=="shifted",kernel,nodes,prior[p],direct)
                          for p in ("old","shifted")}
                check(json.loads(json.dumps(replay))==json.loads((HERE/"planes_active.json").read_bytes()),
                      "same batching and sequence")
                result["active"] = replay
    return result


if __name__ == "__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
