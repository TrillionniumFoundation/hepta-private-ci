"""Reconstruct observations outside the Rust process. No fault tags cross the 13-byte ABI."""
from collections import Counter
import json
from pathlib import Path
import struct
import subprocess
import physical as ph

PAIR = struct.Struct("<Biii")
# Includes tiny values, primary and tap conflicts, ambiguous and inconsistent triples.
ROWS = [
    (0,64,64,64),(0,-64,-64,-64),(2,0,0,0),(3,257,256,256),
    (0,64,64,-64),(1,1,2,3),(4,256,256,-256),(6,257,257,256),
    (0,64,64,64),(0,64,64,64),(0,64,64,64),(0,64,64,64)
]


def encode(row):
    return PAIR.pack(*row)


def values(case, role=None):
    selected,kind,a,d,e=case
    j=selected if role is None else role
    n=1<<j
    y=a+(n-1)*d if j%2==0 else n*(2*a+(n-1)*d)//2
    t=(-64 if kind=="upstream" else 64)*y
    if j!=selected:
        return (j,t,t,t)
    return (j,t+e,t+(e if kind=="both" else 0),-t if kind=="tap" else t)


def invoke(exe,folder,mode,pages,rows):
    b=pages+b"".join(map(encode,rows))
    raw=subprocess.check_output([exe,mode],cwd=folder,input=b,timeout=600)
    return json.loads(raw)


def panel(exe,folder,pages,choose):
    old,grid=ph.reports()
    d=ph.module("design",ph.E/"joint_adopt/design.py")
    rounds=old["rounds"]
    tables=[d.draw(bytes.fromhex(r["seed"])) for r in rounds+[grid]]
    assert all(d.sha(d.encoded(t))==p for t,p in zip(tables,[r["cases"] for r in rounds]+[grid["sample"]],strict=True))
    selectors=[(0,1),(1,2),(2,3),(2,1),(2,4)]
    modes=[(0,)*8,(1,)+(0,)*7,(1,)*8,(1,)+(2,)*7,(1,)*8]
    records=[]
    for t,(panel,(u,v)) in enumerate(zip(tables,selectors,strict=True),1):
        if t==5:
            rows=[values(c,j) for c in panel for j in range(7)]
            idx=[7*k+c[0] for k,c in enumerate(panel)]
        else:
            rows=list(map(values,panel))
            idx=list(range(len(rows)))
        results=invoke(exe,folder,"score",pages,rows)
        cols=[[int(col[i]) for i in idx] for col in results["modes"]]
        assert len(cols)==5
        base=d.paired(modes[u],modes[v],panel,cols[u],cols[v])
        if t<5:
            assert base==rounds[t-1]["metrics"]
            rule=d.result(t,base["total"])
            assert rule==rounds[t-1]["rules"]
            admit=rule["promote"]
            z=base["total"]
            assert choose(z["old"],z["new"],rule["allowance"],z["loss"],rule["cap"],0,1)==int(admit)
        else:
            assert base==grid["summary"]
            receipts=[]
            for k in [2,4]:
                col=results["modes"][k]
                trace=bytes(i for ch,(_,a,b,w) in zip(col,rows,strict=True) for i in (int(ch),int(a!=w or b!=w)))
                receipts.append(dict(n=len(panel),trace=ph.sha(trace),selected=ph.sha(bytes(cols[k]))))
            assert receipts==grid["receipts"]
            z=base["total"]
            parent=z["old"]+4*d.N
            net=z["new"]-parent
            penalty=d.isqrt_up(d.N*8*200**2//2)
            limit=penalty+(d.N*1070+99)//100
            admit=net>limit and z["loss"]==0
            assert choose(parent,z["new"],limit,z["loss"],0,0,1)==int(admit)
            decision=dict(parent=parent,candidate=z["new"],net=net,penalty=penalty,
                          threshold=limit,loss=z["loss"],admit=admit,denominator=d.N*1070,
                          lower_numerator=net-penalty,alpha_denominator=1200)
            assert decision==grid["result"] and admit
        compare=d.paired(modes[2],modes[4],panel,cols[2],cols[4])["total"]
        assert compare["loss"]==0 and compare["old_wrong"]==compare["new_wrong"]
        classes=Counter(results["addresses"][i] for i in idx)
        cause={}
        for c,x,y,k,z in zip(panel,cols[2],cols[3],cols[4],idx,strict=True):
            j,kind,a,b,_=c
            target=d.answer(d.target(j,a,b))
            q=cause.setdefault(kind,Counter())
            q.update(n=1,source_pass=int(x==2),tap_changes=int(x!=y),
                tap_gain=int(x!=y and y==target),tap_error=int(x!=y and y!=target),
                grid_changes=int(x!=k),grid_gain=int(x!=k and k==target),grid_error=int(x!=k and k!=target),
                grid_wrong=int(k!=target and k!=2),grid_pass=int(k==2 and k!=target))
        records.append(dict(round=t,admit=admit,evaluated_triples=len(rows),total=base["total"],
            grid_over_source=compare,grid_net_after_cost=compare["new"]-compare["old"]-4*d.N,
            causes=cause,addresses=classes))
    assert [v["admit"] for v in records]==[True,True,False,False,True]
    same=grid["controls"]["ambiguous"]
    far=grid["controls"]["wrong_outside"]
    ambiguous=list(map(values,same))
    assert len(ambiguous)==10 and all(ambiguous[k]==ambiguous[k+1] and
             d.target(*[same[k][i] for i in (0,2,3)])*d.target(*[same[k+1][i] for i in (0,2,3)])<0 for k in range(0,10,2))
    far=list(map(values,far))
    extra=[(j,1,2,3) for j in range(7)]+[(j,1,1,1) for j in range(7)]
    z=invoke(exe,folder,"score",pages,ambiguous+far+extra)
    assert z["addresses"]=="3"*10+"2"*7+"0"*7+"4"*7
    assert z["modes"][4]=="2"*10+"0"*7+"2"*7+"0"*7
    assert z["modes"][2]=="2"*24+"0"*7
    return dict(rounds=records,receipts=receipts,reference_cases=sum(len(t) for t in tables),
        ambiguous_abstain=10,far_false_accepted=7,neither_abstain=7,off_grid_consensus_accepted=7,
        source_false_on_far=0,all_heads=5,expanded_addresses=sum(a["evaluated_triples"] for a in records))

def hia(work,folder,pages):
    import ctypes as ct
    from physical import check,sha,module,E
    check(E/"action_native/DEPENDENCIES.json","d6ecf468c04549bd84317aa3c4704c6e490c1145746e41d26b6f6460e59ad7ad")
    probe=E/"action_native/probe.py"
    check(probe,"368e7154d0f027e7a6f65e5b1a042e5633f3322041801e33ac588ef3777a3c1a")
    _,native=module("probe",probe).prepare((work/"deps").resolve())
    from hepta import hia_agent_assembly as asm
    old,grid=ph.reports()
    tables=[("route","joint_grid",2,grid["freeze"]["files"]["route.hepta"],
             "e668acfb054e3bede1c743f13b82126b9226209e4efa368f36d0cef347668813"),
            ("choose","joint_adopt",7,
             "3e222c36312bf2129ccce034d775eddd6bca3f1dfc6baf083930568097c1fef9",
             "ab85af0f721cba0997509298c0c722e74eaf0577797edb8d6a316bc39a7afaf8")]
    functions={}
    for name,part,n,key,target in tables:
        ir=asm.assemble_program(check(E/part/(name+'.hepta'),key).decode())
        obj=native.emit_program_machine(ir)
        assert sha(obj.object_bytes)==target
        path=Path(folder)/(name+".so")
        native.compile_program_machine(obj,program=ir,output=path,linker="ld")
        fn=getattr(ct.CDLL(str(path)),name)
        fn.argtypes=[ct.c_uint64]*n
        fn.restype=ct.c_uint64
        functions[name]=fn
    route=functions["route"]
    gates=[route(i&1,i>>1) for i in range(4)]
    field=pages[4*71680+70976:4*71680+71008]
    assert gates==[sum(v<<j for j,v in enumerate(field[i:i+8])) for i in range(0,32,8)]
    assert all(route(x,y)==0 for x,y in [(2,1),(1,2),(2,0),(0,2)])
    return gates,functions["choose"]
