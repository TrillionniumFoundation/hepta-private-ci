"""Run every codeword at every bit position. Includes one valid weight-only change."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import numpy as np

from native_head import compile_head
from planes_fixture import fixture
from planes_hia import program, check, dispatch, pack, unpack
from planes_read import parse, choose


def cases():
    return np.array(list(product(range(4),repeat=6)),dtype=np.uint8)


def compile_model(folder, name, hia, compiler, generate=program, suffix=''):
    code, gates = generate(folder/(name+".json"),folder/(name+".npz"))
    folder = folder/(name+suffix)
    folder.mkdir()
    kernel, log = compile_head(hia,compiler,folder,64,generator=lambda _:code)
    return kernel,dict(log,gates=gates,assembly_bytes=len(code))


def test_all(kernel, expected):
    rows = cases().reshape(-1,64,6)
    outputs = np.frombuffer(expected,dtype=np.uint8).reshape(-1,64)
    full = packed = 0
    sequence = sha256()
    for shift in range(64):
        for x,y in zip(np.roll(rows,shift,axis=1),np.roll(outputs,shift,axis=1),strict=True):
            frame = pack(x)
            raw = dispatch(kernel,frame)
            actual = unpack(raw,64)
            check(np.array_equal(actual,y),"lane permutation")
            sequence.update(raw)
            full += len(y)
            packed += 1
    for size in range(1,65):
        frame = pack(rows[-1,:size])
        raw = dispatch(kernel,frame)
        check(np.array_equal(unpack(raw,size),outputs[-1,:size]),"prefix output")
        check((unpack(raw,64)[size:]==expected[0]).all(),"unknown padding")
    invalid = [(n,24) for n in range(193) if n!=96]+[(96,k) for k in range(49) if k!=24]
    for n,k in invalid:
        status, result = kernel.call(bytes(n),k)
        check(status==100 and result==bytes([165])*k,"refused shape")
    return dict(rows=full, batches=packed, prefixes=64, wrong_lengths=len(invalid),
                packed_output=sequence.hexdigest(),actions=sha256(expected).hexdigest())


def run(hia,compiler):
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        pair = fixture(folder)
        records = {}
        for name,reference in zip(("original","alternate"),pair,strict=True):
            nodes = parse(folder/(name+".json"),folder/(name+".npz"))
            check(bytes(choose(nodes,s) for s in cases())==reference,"readback")
            kernel,info = compile_model(folder,name,hia,compiler)
            records[name] = dict(info,**test_all(kernel,reference))
        records["changed"] = sum(x!=y for x,y in zip(*pair))
        return records


if __name__ == "__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
