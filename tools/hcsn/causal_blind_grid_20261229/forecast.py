"""Freeze all observations before any retrieval. Integer side heads are executed through HIA."""
from physical import HERE,WIDTH,DESIGN,PREV,RELEASE,pin,require,binary,output
import argparse
import json
import tempfile
import numpy as np
from supplement import native,policy
import compare_heads as c
import verify_hia

Q=2**24
REFERENCES=("parent","guard","four","jeffreys","sma4","laplace","ewma","constant90")
TREATMENTS=("four_half","jeffreys_half")
DIAGNOSTICS=("four_full","jeffreys_full","raw_four_half","raw_jeffreys_half")


def score_table(side,parent,key,cost,renewal,guard):
    p=c.encode(parent,key)
    result=dict((k,c.encode(v,key)) for k,v in side.items())
    experts={k:side[k] for k in ("four","jeffreys")}
    for name,value,_ in c.cases(p,experts,key,cost):
        if name in REFERENCES+TREATMENTS+DIAGNOSTICS:
            result[name]=value
    require(set(result)==set(REFERENCES+TREATMENTS+DIAGNOSTICS),"method identity")
    if key=="q24":
        actual=guard.run(cost,p.astype("<u4"))
        require(np.array_equal(actual,result["guard"]),"native guard")
        for who in experts:
            for full in (False,True):
                words=renewal.pair(p,result[who],cost,full)
                raw=who if full else "raw_"+who+"_half"
                out=who+("_full" if full else "_half")
                require(np.array_equal(words[:,0],result[raw]) and
                        np.array_equal(words[:,1],result[out]),"native half or full")
    stats={}
    alarms=lambda x:c.hist.alerts(c.decode(x,key),cost)
    for k in TREATMENTS+("guard","four_full","jeffreys_full"):
        require(np.array_equal(alarms(result[k]),alarms(p)),"decision")
    for candidate in TREATMENTS:
        raw=result["raw_"+candidate]
        changed=result[candidate]!=raw
        require(np.array_equal(changed,alarms(raw)!=alarms(p)),"projection minimality")
        stats[candidate]=dict(projected=int(changed.sum()),moves=int((result[candidate]!=p).sum()),
              unchanged_alarms=256,changed_vs_fp32_parent=int((alarms(result[candidate])!=
              c.hist.alerts(parent.astype(float),cost)).sum()))
    return result,stats


def table(body):
    require(body["design"]==DESIGN and body["release"]==RELEASE and body["source"]==PREV,"release")
    bits=binary()
    bank=[]
    def intern(values,tag):
        raw=values.astype("<f4" if tag=="fp32" else "<u4").tobytes()
        require(len(raw)==1024,"columns")
        if raw not in bank:
            bank.append(raw)
        return bank.index(raw)
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        op=native.Native(tmp)
        heads=verify_hia.Kernel(tmp)
        guard=c.old_guard.Native(tmp)
        risk,_,_ =policy.native_filter(1-bits,op)
        require(op.report["pairs"]==256*8*4,"filter count")
        controls=policy.controls(1-bits)
        side=dict(four=1-risk[:,-1],jeffreys=1-controls["jeffreys_transition"][:,-1],
                  sma4=bits[:,-4:].mean(1),laplace=(1+bits.sum(1))/10,
                  ewma=1-controls["ewma"][:,-1],constant90=np.full(256,.9))
        cells=[]
        for size in WIDTH:
            identity=body["models"][size]
            raw=bytes.fromhex(identity["raw_pred_f32le"])
            require(pin(raw)==identity["raw_pred_sha256"],"body vector")
            p=np.clip(np.frombuffer(raw,dtype="<f4"),0,1)
            for cost in (5,1):
                for key in ("fp32","q24"):
                    result,counts=score_table(side,p,key,cost,heads,guard)
                    cols={k:intern(result[k],key) for k in REFERENCES+TREATMENTS+DIAGNOSTICS}
                    cells.append(dict(size=size,cost=cost,encoding=key,columns=cols,counts=counts))
        payload=dict(schema="HCSN-blind-e8-1",design=DESIGN,body=pin((HERE/"BODY.json").read_bytes()),
            conditioning="8 visible success bits, oldest is MSB, cold start",prefixes=256,
            authority="DENY_ALL",candidate_project_records=0,references=REFERENCES,treatments=TREATMENTS,
            diagnostics=DIAGNOSTICS,decision_only=["always","never"],column_count=len(bank),
            column_format="4 bytes little-endian per row. fp32 IEEE binary32, q24 u32 divided by 2**24",
            bank_sha256=pin(b"".join(bank)),cells=cells,
            native=dict(four_filter=op.report,blend=dict(compiler=heads.info,calls=heads.calls,
            pairs=heads.lanes//2),guard=dict(compiler=guard.info,calls=guard.calls,words=guard.lanes)))
        require(heads.lanes//2==6144 and guard.lanes==1536,"execution count")
        return bank,payload


def run(create):
    bank,grid=table(json.loads((HERE/"BODY.json").read_bytes()))
    parts=[]
    for start in range(0,len(bank),20):
        piece=bank[start:start+20]
        path=HERE/("BANK_%02d.hex"%(start//20))
        raw="".join(v.hex()+"\n" for v in piece).encode()
        if create:
            with path.open("xb") as f:
                f.write(raw)
        require(raw==path.read_bytes(),"packed columns")
        parts.append(dict(first=start,count=len(piece),path=path.name,sha256=pin(raw)))
    output("GRID.json",{**grid,"parts":parts},create)
    print("columns",len(bank),"sha256",grid["bank_sha256"],"parts",len(parts))
    print("prefixes",len(grid["cells"])*len(TREATMENTS)*256,"protected alarm changes",0)
    print("cross-encoding decision changes",sum(
        z["changed_vs_fp32_parent"] for row in grid["cells"] for z in row["counts"].values()))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--create",action="store_true")
    args=p.parse_args()
    run(args.create)
