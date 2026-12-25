"""Request-local HIA dispatch. The host keeps the ticket and validated message history."""
from budget import *
import hashlib,ctypes,math
from tempfile import TemporaryDirectory
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"v9"))
N=2**32
def pack(row):
    return sum(int(x)<<(2*j) for j,x in enumerate(row))

def record(path):
    a=START[path["start"]]
    row={-1:pack(a)}
    def visit(node):
        i=node[0]
        if len(node)==4:
            row[i]=node[1]
            visit(node[2])
            visit(node[3])
        else:
            # Local instructions for each block for either private bit.
            r=np.array(node[1:])
            x,y=r//3,r%3
            row[i]=4+pack(x+(x>=a))+(pack(y+(y>=a))<<8)
    visit(path["tree"])
    return row

def plans():
    prior,w=law()
    rows=[]
    for p,t in zip(prior,tables(w)[1]):
        best=envelope(stops(p,t,[.02]),2.)
        alpha=best["mix"][1][0] if len(best["mix"])==2 else 0.
        high=math.floor(alpha*N)
        counts=[N-high,high]
        realized=total=0.
        segments=[]
        for mass,(_,path) in zip(counts,best["mix"]):
            if not mass:
                continue
            val,m,_=replay(p,t,.02,path)
            total+=mass/N*val
            realized+=mass/N*(m@np.arange(5))
            segments.append([mass,path])
        assert realized<=2.+1.e-12
        assert abs(np.log(total)/ETA-best["ce"])<2.e-9
        rows.append(dict(segments=segments,rate=float(realized),ce=float(np.log(total)/ETA),
                         continuous_ce=best["ce"]))
    return rows

def source(rows):
    lines=["hia-asm.v1 hepta.hia.program.v8 paid_shared_feedback_v1","exports(reveal)",
           "fn reveal(ctx:i64,ticket:i64,history:i64) -> (i64) effects(trap) entry(entry)",
           "block entry(ctx:i64,ticket:i64,history:i64)"]
    def op(expr,typ="i64"):
        name="v"+str(len(lines))
        lines.append(f"  {name}:{typ} = {expr}")
        return name
    lut={}
    def const(x):
        if x not in lut:
            lut[x]=op('const() {"value":'+str(x)+'}')
        return lut[x]
    out=err=const(-1)
    ok=op(f"compare.ge(ticket,{const(0)})","bool")
    checks={}
    for c,row in enumerate(rows):
        current=err
        end=N
        for count,path in reversed(row["segments"]):
            act=err
            for h,code in record(path).items():
                if h not in checks:
                    checks[h]=op(f"compare.eq(history,{const(h)})","bool")
                act=op(f"select({checks[h]},{const(code)},{act})")
            valid=op(f"compare.lt(ticket,{const(end)})","bool")
            current=op(f"select({valid},{act},{current})")
            end-=count
        assert end==0
        match=op(f"compare.eq(ctx,{const(c)})","bool")
        out=op(f"select({match},{current},{out})")
    answer=op(f"select({ok},{out},{err})")
    return ("\n".join(lines+[f"  ret({answer})","end",""])).encode()

def dispatch(fn,context,ticket,publish):
    # The coordinator gets only the exact public bits it paid for. A stop returns
    # two local second-action alternatives to each block, not the private bits.
    if type(context)!=int or type(ticket)!=int or not (0<=context<6 and 0<=ticket<N):
        raise ValueError("context or draw")
    def unpack(x):
        if not 0<=x<256:
            raise ValueError("code")
        return [(x>>(2*k))&3 for k in range(4)]
    first=unpack(fn(context,ticket,-1))
    h=0
    for _ in range(5):
        n=fn(context,ticket,h)
        if n<0:
            raise ValueError("history")
        if n>=4:
            lo,hi=unpack((n-4)&255),unpack((n-4)>>8)
            if any(a in (x,y) for a,x,y in zip(first,lo,hi)):
                raise ValueError("repeated action")
            return first,h,list(zip(lo,hi))
        if H[h,n]:
            raise ValueError("repeated disclosure")
        bit=publish(n,first[n])
        if type(bit)!=int or bit not in (0,1):
            raise ValueError("invalid bit")
        h+=int(PLACE[n])*(1+bit)
    raise ValueError("unreachable")

def check(backend):
    from check_hia_choice import build
    rows=json.loads((HERE/"plans.json").read_text())
    assert rows==plans()
    raw=source(rows)
    assert raw==(HERE/"reveal.hia").read_bytes()
    report=dict(calls=0,vm=0,paths=0,invalid=0,unreachable=0)
    with TemporaryDirectory() as tmp:
        folder=Path(tmp)
        build(backend,folder,{})
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program import execute_program
        from hepta.hia_program_native import build_program_machine
        program=assemble_program(raw)
        path=folder/"reveal.so"
        detail=build_program_machine(program,path,linker="ld")
        t=detail["claims"]
        assert t["direct_machine_code"] and t["standalone_core_reverified"] and not t["fallback_used"]
        assert hashlib.sha256(path.read_bytes()).hexdigest()==detail["artifact_sha256"]
        report["compiler"]={k:detail[k] for k in ("target","machine_text_bytes","core_sha256","artifact_sha256")}
        report["source"]=hashlib.sha256(raw).hexdigest()
        fn=ctypes.CDLL(str(path)).reveal
        fn.argtypes=[ctypes.c_int64]*3
        fn.restype=ctypes.c_int64
        def call(c,t,h,vm=False):
            v=fn(c,t,h)
            report["calls"]+=1
            if vm:
                r=execute_program(program,"reveal",[c,t,h])
                assert r["status"]=="returned" and r["values"]==[v]
                report["vm"]+=1
            return v
        p,w=law()
        loss=tables(w)[1]
        for c,row in enumerate(rows):
            left=0
            for count,plan in row["segments"]:
                quotes=record(plan)
                truth=replay(p[c],loss[c],.02,plan)[2]
                for draw in {left,left+count//2,left+count-1}:
                    for h in range(-1,81):
                        assert call(c,draw,h,draw==left and h in quotes)==quotes.get(h,-1)
                        report["unreachable"]+=int(h not in quotes)
                    for bits,(state,expected) in zip(BITS.tolist(),truth):
                        seen=set()
                        def publish(b,i):
                            assert b not in seen and i==START[plan["start"],b]
                            seen.add(b)
                            return bits[b]
                        a,h,rules=dispatch(call,c,draw,publish)
                        assert a==START[plan["start"]].tolist() and h==state and len(seen)==LEVEL[h]
                        assert [r[z] for r,z in zip(rules,bits)]==expected
                        report["paths"]+=1
                left+=count
            assert left==N
            for x in (-2**63,-1,N,2**63-1):
                assert call(c,x,-1)==-1
                report["invalid"]+=1
            for h in (-2**63,-2,81,2**63-1):
                assert call(c,0,h)==-1
                report["invalid"]+=1
        for x in (-2**63,-1,6,2**63-1):
            assert call(x,0,0,True)==-1
            report["invalid"]+=1
    return report

if __name__=="__main__":
    if sys.argv[1]=="emit":
        data=plans()
        (HERE/"plans.json").write_text(json.dumps(data,indent=2)+"\n")
        (HERE/"reveal.hia").write_bytes(source(data))
    else:
        print(json.dumps(check(Path(sys.argv[1]).resolve()),indent=2))
