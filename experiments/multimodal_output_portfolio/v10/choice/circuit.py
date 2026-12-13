"""Compile a robust two-step policy. A request owns one immutable context and draw."""
import ctypes,sys,json,hashlib
from pathlib import Path
from fractions import Fraction
from dataclasses import dataclass
from tempfile import TemporaryDirectory
from sharing import START,NEXT,BITS,np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parents[1]/"v9"))
N=2**32


def pack(row):
    return sum(int(v)<<(2*i) for i,v in enumerate(row))


def decode(d):
    if not isinstance(d,int) or d<0 or d>=256:
        raise ValueError("code")
    return [(d>>(2*i))&3 for i in range(4)]


def action(entry):
    i,s,w=entry
    a=START[i]
    record=[pack(a)]
    for q in bytes.fromhex(s):
        u=NEXT[q]
        record.append(pack(u+(u>=a)))
    return record


def archive():
    return json.loads((ROOT/"continuum_results.json").read_text())


def paths(row):
    items=row["active"]["support"]
    target=[Fraction(r[2]) for r in items]
    norm=sum(target)
    masses=[N*t/norm for t in target]
    n=[int(x) for x in masses]
    ranking=sorted(range(len(n)),key=lambda j:n[j]-masses[j])
    for j in ranking[:N-sum(n)]:
        n[j]+=1
    assert min(n)>0 and sum(n)==N
    return [(count,action(item)) for count,item in zip(n,items,strict=True)]


def source(rows):
    lines=["hia-asm.v1 hepta.hia.program.v8 portfolio_circuit_v1","exports(portfolio)",
           "fn portfolio(ctx:i64,ticket:i64,signal:i64) -> (i64) effects(trap) entry(entry)",
           "block entry(ctx:i64,ticket:i64,signal:i64)"]
    counter=0
    def op(expr,typ="i64"):
        nonlocal counter
        counter+=1
        name="v"+str(counter)
        lines.append(f"  {name}:{typ} = {expr}")
        return name
    consts={}
    def const(x):
        if x not in consts:
            consts[x]=op('const() {"value":'+str(x)+'}')
        return consts[x]
    err=const(-1)
    tests=[op(f"compare.eq(signal,{const(k)})","bool") for k in range(-1,16)]
    allowed=op(f"compare.ge(ticket,{const(0)})","bool")
    out=err
    for ctx,row in enumerate(rows):
        last=N
        current=err
        for count,table in reversed(paths(row)):
            ok=op(f"compare.lt(ticket,{const(last)})","bool")
            val=err
            for check,a in zip(tests,table,strict=True):
                val=op(f"select({check},{const(a)},{val})")
            current=op(f"select({ok},{val},{current})")
            last-=count
        assert last==0
        valid=op(f"compare.eq(ctx,{const(ctx)})","bool")
        out=op(f"select({valid},{current},{out})")
    result=op(f"select({allowed},{out},{err})")
    return ("\n".join(lines+[f"  ret({result})","end",""])).encode()


@dataclass(frozen=True)
class Request:
    context:int
    ticket:int

    def __post_init__(self):
        if type(self.context)!=int or type(self.ticket)!=int or not 0<=self.context<6 or not 0<=self.ticket<N:
            raise ValueError("invalid draw")

    def first(self,fn):
        return decode(fn(self.context,self.ticket,-1))

    def second(self,fn,signals):
        if len(signals)!=4 or any(type(v)!=int or v not in (0,1) for v in signals):
            raise ValueError("four distinct block positions must return bits")
        j=sum((1<<(3-i))*v for i,v in enumerate(signals))
        a=self.first(fn)
        b=decode(fn(self.context,self.ticket,j))
        if any(q==t for q,t in zip(a,b)):
            raise ValueError("already repaired")
        return b


def verify(backend):
    from check_hia_choice import build
    rows=archive()
    report={"calls":0,"vm":0,"invalid":0,"segments":0,"masses":[]}
    with TemporaryDirectory() as temp:
        base=Path(temp)
        build(backend,base,{})
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program import execute_program
        from hepta.hia_program_native import build_program_machine
        src=source(rows)
        assert src==(ROOT/"portfolio.hia").read_bytes()
        program=assemble_program(src)
        so=base/"portfolio.so"
        info=build_program_machine(program,so,linker="ld")
        claims=info["claims"]
        assert claims["direct_machine_code"] and claims["standalone_core_reverified"] and not claims["fallback_used"]
        assert hashlib.sha256(so.read_bytes()).hexdigest()==info["artifact_sha256"]
        f=ctypes.CDLL(str(so)).portfolio
        f.argtypes=[ctypes.c_int64]*3
        f.restype=ctypes.c_int64
        report["artifact"]={k:info[k] for k in ("target","machine_text_bytes","artifact_sha256","core_sha256")}
        report["artifact"]["source_sha256"]=hashlib.sha256(src).hexdigest()
        def call(c,t,h,vm=False):
            result=f(c,t,h)
            report["calls"]+=1
            if vm:
                got=execute_program(program,"portfolio",[c,t,h])
                assert got["status"]=="returned" and got["values"]==[result]
                report["vm"]+=1
            return result
        for c,r in enumerate(rows):
            start=0
            report["masses"].append([m for m,_ in paths(r)])
            for mass,table in paths(r):
                report["segments"]+=1
                for t in (start,start+mass//2,start+mass-1):
                    req=Request(c,t)
                    assert pack(req.first(call))==table[0]
                    for signal,bits in enumerate(BITS):
                        value=pack(req.second(call,bits.tolist()))
                        assert table[signal+1]==value
                        if t==start:
                            assert call(c,t,signal,True)==value
                start+=mass
            for x in (-2**63,-2,-1,N,2**63-1):
                assert call(c,x,-1)==-1
                report["invalid"]+=1
            for x in (-2**63,-2,16,2**63-1):
                assert call(c,0,x)==-1
                report["invalid"]+=1
        for c in (-2**63,-1,6,2**63-1):
            assert call(c,0,-1,True)==-1
            report["invalid"]+=1
    return report


if __name__=="__main__":
    if sys.argv[1]=="emit":
        sys.stdout.buffer.write(source(archive()))
    else:
        print(json.dumps(verify(Path(sys.argv[1])),indent=2))
