"""Compile and exhaustively verify joint mode and innovation selection."""
from pathlib import Path
import sys,json,ctypes
from tempfile import TemporaryDirectory
from hashlib import sha256
from fractions import Fraction
from bisect import bisect_right
from itertools import accumulate
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'v9'))


def counts(bits,law):
    if type(bits)!=int or not 5<=bits<=32:raise ValueError("unsupported bit width")
    n=1<<bits
    row=[0]*196
    for key,v in law['weights'].items():
        i=int(key)
        if not 0<=i<196 or v<0:raise ValueError("invalid atom")
        if i%49:
            row[i]=int(n*Fraction(v))
    for j in range(4):
        a=49*j
        row[a]=n//4-sum(row[a+1:a+49])
        if row[a]<0:raise ValueError("negative center")
        for i in range(16):
            if sum(row[a+1+i:a+49:16])>n//32:raise ValueError("excess donor weight")
    assert sum(row)==n
    return row


def decode(bits,law,ticket):
    if not isinstance(ticket,int) or not 0<=ticket<1<<bits:
        raise ValueError("invalid draw")
    return bisect_right(list(accumulate(counts(bits,law))),ticket)


def active():
    return json.loads((HERE/"cap_lock.json").read_text())['laws']['local_protect_ce']


def source(bits):
    name="drift_draw"+str(bits)
    lines=[f"hia-asm.v1 hepta.hia.program.v8 {name}_v1",f"exports({name})",
           f"fn {name}(ticket:i64) -> (i64) effects(trap) entry(entry)",
           "block entry(ticket:i64)",'  err:i64 = const() {"value":-1}',
           '  zero:i64 = const() {"value":0}',"  legal:bool = compare.ge(ticket,zero)"]
    upper=1<<bits
    result="err"
    for i,n in reversed(list(enumerate(counts(bits,active())))):
        if not n:
            continue
        lines.extend([f'  high{i}:i64 = const() {{"value":{upper}}}',
                      f'  code{i}:i64 = const() {{"value":{i}}}',
                      f"  le{i}:bool = compare.gt(high{i},ticket)",
                      f"  draw{i}:i64 = select(le{i},code{i},{result})"])
        result=f"draw{i}"
        upper-=n
    assert upper==0
    return ("\n".join(lines+[f"  out:i64 = select(legal,{result},err)","  ret(out)","end",""])).encode()


def run(backend):
    from check_hia_choice import build
    report={}
    with TemporaryDirectory() as d:
        root=Path(d)
        build(backend,root,{})
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program import execute_program
        from hepta.hia_program_native import build_program_machine
        for bits in (8,16):
            src=source(bits)
            name="drift_draw"+str(bits)
            assert src==(HERE/(name+".hia")).read_bytes()
            program=assemble_program(src)
            path=root/(name+".so")
            info=build_program_machine(program,path,linker="ld")
            claims=info["claims"]
            assert info["exports"]==[name] and claims["direct_machine_code"]
            assert claims["standalone_core_reverified"] and not claims["fallback_used"]
            assert sha256(path.read_bytes()).hexdigest()==info["artifact_sha256"]
            fn=getattr(ctypes.CDLL(str(path)),name)
            fn.argtypes=[ctypes.c_int64]
            fn.restype=ctypes.c_int64
            row=counts(bits,active())
            vm=0
            hist=[0]*len(row)
            for i in range(1<<bits):
                j=fn(i)
                assert 0<=j<len(row)
                hist[j]+=1
                if bits==8 or hist[j]==1 or hist[j]==row[j]:
                    assert j==decode(bits,active(),i)
                    assert execute_program(program,name,[i])["values"]==[j]
                    vm+=1
            assert hist==row
            for t in (-(1<<63),-1,1<<bits,(1<<63)-1):
                assert fn(t)==-1 and execute_program(program,name,[t])["values"]==[-1]
                vm+=1
            report[bits]=dict(machine=(1<<bits)+4,interpreter=vm,
               counts={j:c for j,c in enumerate(row) if c},
               source_sha256=sha256(src).hexdigest(),
               **{k:info[k] for k in ("artifact_sha256","target","machine_text_bytes",
                                         "core_sha256","implementation_sha256")})
    return report


if __name__=="__main__":
    if not __debug__:raise RuntimeError("enable checks")
    print(json.dumps(run(Path(sys.argv[1])),indent=2))

