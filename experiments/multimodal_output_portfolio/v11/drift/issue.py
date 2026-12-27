"""Compile the frozen historical mixture. Verify every legal 18-bit draw."""
import ctypes
import json
import sys
from bisect import bisect_right
from hashlib import sha256
from itertools import accumulate
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"v9"))
NAME = "history_draw"


def table():
    lock = json.loads((HERE/"mixture_lock.json").read_text())
    rows = lock["rules"]["original"]["counts"]
    if (len(rows) != 4 or any(len(r)!=9 or sum(r)!=4096 or
            any(type(n)!=int or n<0 for n in r) for r in rows)):
        raise ValueError("malformed policy")
    return [n for r in rows for n in r]


def source():
    lines = [f"hia-asm.v1 hepta.hia.program.v8 {NAME}_v1",f"exports({NAME})",
             f"fn {NAME}(ticket:i64) -> (i64) effects(trap) entry(entry)",
             "block entry(ticket:i64)",'  err:i64 = const() {"value":-1}',
             '  zero:i64 = const() {"value":0}','  mask:i64 = const() {"value":15}',
             "  legal:bool = compare.ge(ticket,zero)",
             "  innovation:i64 = bit.and(ticket,mask)"]
    high = 1<<18
    prev = "err"
    for j,n in reversed(list(enumerate(table()))):
        if n:
            lines += [f'  edge{j}:i64 = const() {{"value":{high}}}',
                      f'  leaf{j}:i64 = const() {{"value":{j*16}}}',
                      f"  left{j}:bool = compare.gt(edge{j},ticket)",
                      f"  step{j}:i64 = select(left{j},leaf{j},{prev})"]
            prev = f"step{j}"
            high -= n*16
    assert not high
    lines += [f"  atom:i64 = bit.or({prev},innovation)",
              "  out:i64 = select(legal,atom,err)", "  ret(out)", "end", ""]
    return "\n".join(lines).encode()


def run(backend):
    from check_hia_choice import build
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        build(backend,root,{})
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program import execute_program
        from hepta.hia_program_native import build_program_machine
        code = (HERE/(NAME+".hia")).read_bytes()
        assert code == source()
        program = assemble_program(code)
        path = root/(NAME+".so")
        info = build_program_machine(program,path,linker="ld")
        claims = info["claims"]
        assert info["exports"] == [NAME]
        assert claims["direct_machine_code"] and not claims["fallback_used"]
        assert claims["standalone_core_reverified"]
        assert info["artifact_sha256"] == sha256(path.read_bytes()).hexdigest()
        fn = getattr(ctypes.CDLL(str(path)),NAME)
        fn.argtypes = [ctypes.c_int64]
        fn.restype = ctypes.c_int64
        table_counts = table()
        cdf = list(accumulate(table_counts))
        counts = [0]*(16*len(cdf))
        vm = 0
        for i in range(1<<18):
            j = fn(i)
            assert j == 16*bisect_right(cdf,i//16) + i%16
            counts[j] += 1
            if counts[j] in (1,table_counts[j//16]):
                assert execute_program(program,NAME,[i])["values"] == [j]
                vm += 1
        assert counts == [n for n in table_counts for _ in range(16)]
        for i in (-(1<<63),-1,1<<18,(1<<63)-1):
            assert fn(i) == -1 and execute_program(program,NAME,[i])["values"] == [-1]
        return dict(machine=(1<<18)+4,interpreter=vm+4,active=sum(v>0 for v in counts),
                    source_sha256=sha256(code).hexdigest(),
                    **{k:info[k] for k in ("artifact_sha256","target","machine_text_bytes",
                                           "core_sha256","implementation_sha256")})


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable checks")
    if sys.argv[1] == "emit":
        sys.stdout.buffer.write(source())
    else:
        print(json.dumps(run(Path(sys.argv[1])),indent=2))
