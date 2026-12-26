"""Exact ten-byte lookup words or a compact set of weights for local reconstruction."""
from pathlib import Path
import json
import subprocess
import sys
import zlib

from . import wire
from ..student_teacher_alphabet import fit as f

l,a,x,np,check,p=f.l,f.a,f.x,f.np,f.check,f.p
HERE=Path(__file__).parent
CELLS=19600
COUNT=96
FILES=("PLAN.md","__init__.py","wire.py","packet.py","test_packet.py",
       "../student_teacher_alphabet/fit.json","../student_teacher_alphabet/fit.py",
       "../student_teacher_alphabet/base.json","../student_teacher_alphabet/base.py",
       "../student_teacher_alphabet/correction.json","../student_teacher_alphabet/correct.py",
       "../student_teacher_alphabet/law.py","../student_teacher_alphabet/law.cc",
       "../student_teacher_alphabet/rank.hpp")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def source():
    fitted=json.loads((a.HERE/"fit.json").read_bytes())
    check(fitted["files"]==f.identity() and tuple(fitted["chosen"][2])==wire.CUTS)
    last=fitted["stages"][-1]
    best,=[entry["model"] for entry in last["candidates"].values() if tuple(entry["model"]["cuts"])==wire.CUTS]
    table=l.source()
    weights=np.asarray(a.letters(table["weights"],wire.CUTS),dtype=np.uint64)
    return weights,table["correction"],best,fitted["compiler"]


def encode(matrix):
    check(matrix.dtype==l.F and matrix.shape[1]==COUNT and np.isfinite(matrix).all())
    check((matrix.max(axis=1)==1).all() and matrix.min()>0 and np.finfo(l.F).nmant==63)
    frac,exp=np.frexp(matrix)
    check(exp.min()>=-32768 and exp.max()<=1)
    words=np.ldexp(frac,64).astype("<u8")
    return words.tobytes()+exp.astype("<i2").tobytes()


def decode(body,rows):
    n=rows*COUNT
    check(len(body)==n*10)
    words=np.frombuffer(body,dtype="<u8",count=n)
    exp=np.frombuffer(body,dtype="<i2",count=n,offset=8*n).astype(np.int32)
    check((words>=1<<63).all() and exp.min()>=-3000 and exp.max()<=1)
    result=np.ldexp(words.astype(l.F),exp-64).reshape(rows,COUNT)
    check((result.max(axis=1)==1).all() and result.min()>0)
    return result


def compact(weights,correction):
    check(weights.shape==(96,4) and weights.dtype==np.uint64)
    check((weights<=l.SIZE).all() and (weights.sum(axis=1)==l.SIZE).all())
    check((weights[:,1:]<l.SIZE).all() and correction.shape==(48,96))
    tails=b"".join(int(v).to_bytes(6,"little") for v in weights[:,1:].ravel())
    return wire.header(wire.PARAM)+tails+encode(correction)


def unpack(packet):
    check(len(packet)==wire.SIZE[wire.PARAM] and packet[:8]==wire.header(wire.PARAM))
    weights=np.zeros((96,4),dtype=np.uint64)
    weights[:,1:]=np.asarray([int.from_bytes(packet[i:i+6],"little") for i in range(8,8+1728,6)],
                             dtype=np.uint64).reshape(96,3)
    total=weights.sum(axis=1)
    check(total.max()<=l.SIZE)
    weights[:,0]=l.SIZE-total
    check(weights[0,0]==l.SIZE and weights[1:].min()>0)
    return weights,decode(packet[8+1728:],48)


def full(packet):
    check(len(packet)==wire.SIZE[wire.ARRAY] and packet[:8]==wire.header(wire.ARRAY))
    return decode(packet[8:],CELLS)


def materialize(high,shift,correction,groups):
    values=l.restore(high,shift)*correction[groups]
    check(values.min()>0 and np.isfinite(values).all())
    return values/values.max(axis=1,keepdims=True)


def check_matrix(info,high,shift,matrix):
    check(info["states"]==len(matrix)==CELLS and info["bytes"]==10*COUNT*CELLS)
    check(info["mantissa"]==x.digest(high.astype("<u8").tobytes()))
    check(info["exponent"]==x.digest(shift.astype("<u2").tobytes()))
    exact=encode(matrix)
    check(info["lookup"]==x.digest(exact))
    return wire.header(wire.ARRAY)+exact


def rebuild(fn,payload,info):
    start=x.source.timestamp()
    weights,correction=unpack(payload)
    groups=l.groups(4,3)
    times=dict(decode=p.interval(start))
    noted=x.source.timestamp()
    high,shift,_=l.evaluate(fn,weights,3)
    times["integrate"]=p.interval(noted)
    noted=x.source.timestamp()
    matrix=materialize(high,shift,correction,groups)
    times["restore"]=p.interval(noted)
    noted=x.source.timestamp()
    whole=check_matrix(info,high,shift,matrix)
    times["verify"]=p.interval(noted)
    times["all"]=p.interval(start)
    return whole,matrix,times


def transport(body,kind,compressed):
    noted=x.source.timestamp()
    raw=zlib.compress(body,9) if compressed else body
    timing=dict(pack=p.interval(noted))
    digest=x.digest(raw)
    args=[sys.executable,"-B",str(HERE/"wire.py"),kind.decode("ascii"),str(int(compressed)),digest]
    child=a.bit.tree.child_cpu()
    noted=x.source.timestamp()
    receipt=subprocess.run(args,input=raw,stdout=subprocess.PIPE,check=True).stdout
    timing["host"]=p.interval(noted)
    timing["child"]=a.bit.tree.child_cpu()-child
    check(receipt.hex()==x.digest(body) and len(receipt)==32)
    noted=x.source.timestamp()
    live=wire.read(raw,kind,compressed,bytes.fromhex(digest))
    timing["verify_and_open"]=p.interval(noted)
    check(live==body)
    return dict(bytes=len(raw),receipt=len(receipt),wire=digest,full=receipt.hex()),timing


def run(path):
    files=identity()
    start=x.source.timestamp()
    weights,corr,info,compiler=source()
    small=compact(weights,corr)
    imported=unpack(small)
    check(np.array_equal(imported[0],weights) and np.array_equal(imported[1],corr))
    times=dict(setup=p.interval(start))
    noted=x.source.timestamp()
    with l.compiled() as (fn,cxx):
        check(cxx==compiler)
        times["build"]=p.interval(noted)
        direct,matrix,times["receiver_rebuild"]=rebuild(fn,small,info)
    noted=x.source.timestamp()
    decoded=full(direct)
    times["receiver_decode"]=p.interval(noted)
    check(np.array_equal(decoded,matrix))
    transfers={}
    for kind,body in ((wire.PARAM,small),(wire.ARRAY,direct)):
        for compressed in (False,True):
            name=kind.decode("ascii")+("_zlib" if compressed else "")
            transfers[name],times[name]=transport(body,kind,compressed)
    with path.open("xb") as file:
        file.write(small)
    check(files==identity())
    times["all"]=p.interval(start)
    return dict(files=files,compiler=compiler,states=CELLS,entries=matrix.size,lookup=info["lookup"],
                live_bytes=matrix.nbytes,transfers=transfers,zlib=zlib.ZLIB_RUNTIME_VERSION),times


if __name__=="__main__":
    report,times=run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(times,indent=2,sort_keys=True),file=out)
    print(json.dumps(report,indent=2,sort_keys=True))
