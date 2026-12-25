"""Generate marginal-preserving HIA samplers and verify standalone machine code."""
import ctypes,json,sys
from pathlib import Path
from tempfile import TemporaryDirectory
from check_hia_choice import build,digest,require

ROOT=Path(__file__).resolve().parent


def table(bits):
    db=json.loads((ROOT/"swap_results.json").read_text())["tables"][str(bits)]
    counts=[db["counts"].get(str(i),0) for i in range(256)]
    require(all(type(k) is int and k>=0 for k in counts) and sum(counts)==1<<bits,"count")
    require(digest(b"".join(i.to_bytes(8,"little") for i in counts))==db["sha"],"table identity")
    for shift in (0,2,4,6):
        for r in range(4):
            require(sum(k for i,k in enumerate(counts) if (i>>shift)&3==r)==1<<(bits-2),"marginal")
    return counts


def source(bits):
    name="omni_draw"+str(bits)
    lines=[f"hia-asm.v1 hepta.hia.program.v8 {name}_v1",f"exports({name})",
           f"fn {name}(ticket:i64) -> (i64) effects(trap) entry(entry)",
           "block entry(ticket:i64)",'  err:i64 = const() {"value":-1}',
           '  zero:i64 = const() {"value":0}',"  legal:bool = compare.ge(ticket,zero)"]
    upper=1<<bits
    result="err"
    for i,n in reversed(list(enumerate(table(bits)))):
        if not n:
            continue
        lines.extend([f'  high{i}:i64 = const() {{"value":{upper}}}',
                      f'  code{i}:i64 = const() {{"value":{i}}}',
                      f"  le{i}:bool = compare.gt(high{i},ticket)",
                      f"  draw{i}:i64 = select(le{i},code{i},{result})"])
        result=f"draw{i}"
        upper-=n
    require(upper==0,"support")
    return ("\n".join(lines+[f"  out:i64 = select(legal,{result},err)","  ret(out)","end",""])).encode()


def run(backend):
    result={}
    with TemporaryDirectory() as root:
        directory=Path(root)
        # Validates the compiler's 65 pinned blobs and the existing pair selector first.
        pin={}
        build(backend,directory,pin)
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program import execute_program
        from hepta.hia_program_native import build_program_machine
        for bits in (8,12,16,24,32):
            counts=table(bits)
            raw=source(bits)
            name="omni_draw"+str(bits)
            if bits in (8,16):
                require((ROOT/(name+".hia")).read_bytes()==raw,"source identity")
            program=assemble_program(raw)
            path=directory/(name+".so")
            info=build_program_machine(program,path,linker="ld")
            tags=info["claims"]
            require(info["exports"]==[name] and tags["direct_machine_code"] and not tags["fallback_used"]
                    and tags["standalone_core_reverified"],"native build")
            require(digest(path.read_bytes())==info["artifact_sha256"],"binary identity")
            fn=getattr(ctypes.CDLL(str(path)),name)
            fn.argtypes=[ctypes.c_int64]
            fn.restype=ctypes.c_int64
            calls=vm=base=0
            def check(t,want,test_vm):
                nonlocal calls,vm
                require(fn(t)==want,"machine result")
                calls+=1
                if test_vm:
                    reply=execute_program(program,name,[t])
                    require(reply["status"]=="returned" and reply["values"]==[want],"interpreter")
                    vm+=1
            for code,n in enumerate(counts):
                if not n:
                    continue
                edge=base+n
                for t in (range(base,edge) if bits<=16 else sorted({base,edge-1})):
                    check(t,code,bits==8 or t==base or t==edge-1)
                base=edge
            for t in (-(1<<63),-1,base,(1<<63)-1):
                check(t,-1,True)
            result[bits]=dict(machine=calls,vm=vm,support=sum(x>0 for x in counts),
                        exhaustive=bits<=16,source_sha256=digest(raw),
                        **{k:info[k] for k in ("artifact_sha256","target","machine_text_bytes",
                                               "core_sha256","implementation_sha256")})
    return result


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2))
