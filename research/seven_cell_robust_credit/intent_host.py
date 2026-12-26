"""Reproduce selection from signed Agentd readbacks before any C task.
The controlled model is a replay transport. All model proposals are already frozen.
Only the batch service handles the Rust journal and qualification identities.
"""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import zlib

from sense_prepare import HERE,pin,put,dump,digest,check
from stack_live import Stack

PANEL="2aaefda22953e6682326b22da6cb50b4bee98cee9d997d64aa73ac4d71cdc5cd"
LOCK="855fb60605ddc1eadf4f21317ed9bbf940f4d649ffe35d67ff5f01247601d53e"
SOURCE="855137cba572d276db36afbaaace659a979b4a34ae68ede2a9435c33ed876598"
SYSTEMS=("MixATIS","MixSNIPS")
ROW=struct.Struct("<BBBBHIII")
SCORE=struct.Struct("<q")
MAX_BATCH=24


def inventory():
    check(digest(HERE/"intent_pack.json")==PANEL,"frozen masks")
    return json.loads((HERE/"intent_pack.json").read_bytes())


def masks(root,d,phase):
    k="mixed_"+SYSTEMS[d]+"_"+phase
    rule=inventory()["tables"][k]
    data=zlib.decompress((root/(k+".z")).read_bytes())
    check(pin(data)==rule["mask"] and len(data)==rule["bytes"],"rows")
    rows=list(struct.iter_unpack("<IIII",data))
    check(len(rows)==rule["count"] and sum(len(set(x[:3]))>1 for x in rows)==rule["distinct"],"population")
    return rows


def cases(root,phase,selected=None):
    for domain in range(2):
        for i,values in enumerate(masks(root,domain,phase)):
            if phase=="b":
                if len(set(values[:3]))==1:
                    continue
                arms=(0,1,2)
            else:
                arms=(selected[domain],)
            for k in arms:
                yield ROW.pack(domain,int(phase=="c"),k,1,i,values[0],values[k],values[3])


def acknowledged(raw,receipts):
    width=ROW.size+SCORE.size
    check(len(raw)%ROW.size==0 and len(receipts)==len(raw)//ROW.size*width,"panel coverage")
    for i,x in enumerate(ROW.iter_unpack(raw)):
        start=i*width
        check(receipts[start:start+ROW.size]==ROW.pack(*x),"unaligned receipt")
        value=SCORE.unpack_from(receipts,start+ROW.size)[0]
        d,p,k,_,index,base,chosen,truth=x
        check(value==int(chosen==truth)<<32,"Q32 score")
        yield d,k,index,value>>32,base,chosen,truth


def decide(api,raw,receipts):
    totals=[[0,0,0] for _ in SYSTEMS]
    sizes=[0,0]
    for d,k,_,r,_,_,_ in acknowledged(raw,receipts):
        totals[d][k]+=r
        sizes[d]+=1
    choices=[]
    comparisons=[]
    for d,scores in enumerate(totals):
        current=0
        for challenger in (1,2):
            outcome=api.f["verify"](current,scores[current],challenger,scores[challenger])
            check(outcome==(challenger if scores[challenger]>scores[current] else current),"strict adoption")
            comparisons.append(dict(domain=d,old=current,candidate=challenger,chosen=outcome,
                                    margin=scores[challenger]-scores[current]))
            current=outcome
        choices.append(current)
    return dict(panel=PANEL,manifest=api.lock,orders=pin(raw),receipt=pin(receipts),scores=totals,
                selected=choices,count=sizes,comparisons=comparisons)


def summary(rows,book):
    out=[dict(n=0,hits=0,corrections=0,errors=0,reads=0,booking=0,previous=0) for _ in SYSTEMS]
    for d,k,i,r,old,a,y in rows:
        check(k==book["selected"][d] and i==out[d]["n"],"actual issued version")
        z=out[d]
        z["n"]+=1
        z["hits"]+=r
        z["reads"]+=int(old!=a)
        z["previous"]+=int(y==old)
        z["corrections"]+=int(y!=old and r==1)
        z["errors"]+=int(y==old and r==0)
        z["booking"]+=int(d==1 and a&2 and not y&2)
    return out


def dispatch(items,root,executable):
    # Each process owns a fresh daemon, observed request stream and journal.
    def one(i):
        batch=b"".join(items[i:i+MAX_BATCH])
        if executable is None:
            return b"".join(ROW.pack(*r)+SCORE.pack(int(r[-2]==r[-1])<<32) for r in ROW.iter_unpack(batch))
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            path=Path(tmp)
            put(path/"cases",batch)
            env=dict(os.environ,HEPTA_TEST_INTENT_FOLDER=str(path))
            cmd=[executable,"--exact","signed_set_outcome","--test-threads=1"]
            proc=subprocess.run(cmd,env=env,capture_output=True,timeout=180)
            if proc.returncode:
                put(root/("failure_"+str(i)),proc.stdout+proc.stderr)
                raise ValueError("Agentd batch failed at "+str(i))
            check(b"1 passed" in proc.stdout,"test selection")
            result=(path/"receipt").read_bytes()
            list(acknowledged(batch,result))
            return result
    with ThreadPoolExecutor(max_workers=2) as pool:
        chunks=list(pool.map(one,range(0,len(items),MAX_BATCH)))
    return b"".join(chunks),len(chunks)


def persist(folder,name,data):
    with (folder/name).open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    fd=os.open(folder,os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def step(phase,stack,path,root,expected,executable=None):
    api=Stack(stack)
    try:
        check(api.lock==LOCK,"32 HIA libraries")
        planned=list(cases(path,"b"))
        initial=b"".join(planned)
        if phase=="b":
            ledger,number=dispatch(planned,root,executable)
            persist(root,"validation",ledger)
            recorded=decide(api,initial,ledger)
            recorded["batches"]=number
            persist(root,"selected",dump(recorded))
            return dict(witness=pin(dump(recorded)))
        saved=(root/"selected").read_bytes()
        check(pin(saved)==expected,"selection witness")
        ledger=(root/"validation").read_bytes()
        recorded=decide(api,initial,ledger)
        recorded["batches"]=(len(planned)+MAX_BATCH-1)//MAX_BATCH
        check(dump(recorded)==saved,"reconstructed validation")
        # No C output is requested until both scores and choices have been reconstructed.
        live=list(cases(path,"c",recorded["selected"]))
        if phase=="c":
            observed,n=dispatch(live,root,executable)
            persist(root,"used",observed)
        else:
            check(phase=="cold","step")
            observed=(root/"used").read_bytes()
            n=(len(live)+MAX_BATCH-1)//MAX_BATCH
        return dict(validation=recorded,final=summary(acknowledged(b"".join(live),observed),recorded),
                    test_orders=pin(b"".join(live)),test_ledger=pin(observed),test_batches=n,code=digest(Path(__file__)),
                    fixture=SOURCE,witness=expected)
    finally:
        api.close()


def verify(stack,path,root,*fixture):
    root.mkdir(mode=0o700)
    def execute(mode,expected):
        cmd=[sys.executable,"-B","-E","-s","-S",Path(__file__).resolve(),mode,stack,path,root,expected]
        if fixture and mode!="cold":
            cmd.append(fixture[0])
        return json.loads(subprocess.check_output(cmd))
    if fixture:
        binary,code=fixture
        check(binary.is_file() and digest(code)==SOURCE,"frozen Rust host")
    prior=execute("b","")
    outcome=execute("c",prior["witness"])
    final=execute("cold",prior["witness"])
    check(outcome==final,"cold replay")
    return dict(result=outcome,live_agentd=bool(fixture),controlled_model=True,production=False,independent_confirmation=False)


if __name__=="__main__":
    phase=sys.argv[1]
    stack,panel,directory=(Path(k).resolve() for k in sys.argv[2:5])
    if phase=="verify":
        answer=verify(stack,panel,directory,*(Path(k).resolve() for k in sys.argv[5:]))
    else:
        answer=step(phase,stack,panel,directory,*sys.argv[5:])
    print(json.dumps(answer,sort_keys=True,indent=2))
