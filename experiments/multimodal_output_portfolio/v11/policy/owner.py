"""Check real shared encoder and completed-rollout owners. Needs only Python stdlib."""
from pathlib import Path
import json,sys,subprocess,hashlib,struct
from math import exp
HERE=Path(__file__).resolve().parent
Q=1<<24
U=1<<32

def sha(b):
    return hashlib.sha256(b).hexdigest()

def encode(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode("ascii")

def digest(x):
    return sha(encode(x))

def fixed(data,tag):
    return sha(("hepta.neuron.shared-encoder."+tag+".q24.v1").encode()+struct.pack(">Q",len(data))+
               b"".join(struct.pack(">q",x) for x in data))

def wire(archive,q,change=None):
    # The source here includes the actual packet and feature generation manifest.
    source=digest([archive["sources"],q["packet"],q["mask"]])
    pins=[digest(archive["objective"]),source,archive["weights"]]
    scope="\t".join(["scope",*pins,"scene:"+str(q["case"]),"1","15","9","120000000000",str(U),
                     digest(archive["metric"])])
    bind=sha(scope.encode())
    lines=["hepta.ndu.generation-rollout.v1",scope,
           f"candidate\tabstain\t0\tfeasible\t0\t0\t0\t0\t{sha(b'')}\t{bind}"]
    scores=[0]
    for a in q["policies"]:
        name="ask" if a["permit"] else "fixed"
        hit=int(q["target"] in a["scenes"])
        k=len(a["scenes"])
        assert 1<=k<=8 and k==len(a["outputs"])
        for idx,steps,samples,files in a["outputs"]:
            assert sorted(files)==["motion.mp4","speech.wav","still.png","text.txt"]
            assert steps>0 and samples>0 and all(len(v)==64 for v in files.values())
        paid=int(a["buy"]>=0)
        assert not paid or (a["permit"] and not (q["mask"]>>a["buy"])&1)
        utility=round(U*(100*hit-2*(k-1)-3*paid)/100)
        scores.append(utility)
        fields=["candidate",name,15,"feasible",utility,(1-hit)*U,k+paid,a["elapsed"],
                digest([q["target"],a]),bind]
        if name=="fixed" and change:
            fields[change[0]]=change[1]
        lines.append("\t".join(map(str,fields)))
    pick=["abstain","fixed","ask"][scores.index(max(scores))] if scores.count(max(scores))==1 else "-"
    return pins,("\n".join(lines)+"\n").encode(),pick

def run(binary):
    def call(mode,params,data,valid=True):
        r=subprocess.run([str(binary),mode,*params],input=data,capture_output=True,timeout=30)
        if valid:
            if r.returncode:
                raise RuntimeError(r.stderr.decode()[-550:])
            return r.stdout.decode().splitlines()
        assert r.returncode
    archive=json.loads((HERE/"completed.json").read_text())
    weights=(HERE/"weights.json").read_bytes()
    assert archive["weights"]==sha(weights)
    a=json.loads(weights)["calibration"]
    vectors=json.loads((HERE/"vectors.json").read_text())
    params=" ".join(str(x) for chunk in a for row in chunk for x in row)
    items=[]
    for sample in vectors:
        for mask in range(16):
            visible=[Q*((mask>>i)&1) for i in range(4)]
            data=[round(v*Q) if visible[i] else 0 for i,group in enumerate(sample) for v in group]+visible
            items.append(data)
    def send(items,ok=True):
        payload=(params+"\n"+"\n".join(" ".join(map(str,r)) for r in items)+"\n").encode()
        return call("encode",[],payload,ok)
    rows=send(items)
    assert len(rows)==len(items)
    max_err=0
    for item,row in zip(items,rows,strict=True):
        inp,out,*data=row.split()
        data=list(map(int,data))
        assert inp==fixed(item,"input") and out==fixed(data,"feature")
        for j in range(4):
            if item[16+j]:
                z=[a[j][4][k]+sum(a[j][i][k]*item[4*j+i]/Q for i in range(4)) for k in range(4)]
                w=[exp(x-max(z)) for x in z]
                expected=[round(x*Q/sum(w)) for x in w]
            else:
                expected=[Q//4]*4
            max_err=max(max_err,max(abs(x-y) for x,y in zip(expected,data[4*j:4*j+4])))
    assert max_err<=1
    send([[Q]+[0]*19],False)
    send([[9*Q]+[0]*15+[Q]*4],False)
    result=[]
    for q in archive["data"]:
        pins,text,expected=wire(archive,q)
        answer,=call("evaluate",pins,text)
        inp,out,choice,rejected=answer.split()
        assert inp==sha(text) and rejected=="0" and choice==expected,(choice,expected)
        result.append([q["case"],inp,out,choice])
    q=archive["data"][0]
    for col,val in [(2,3),(6,10),(7,120000000001)]:
        pins,b,_=wire(archive,q,(col,val))
        assert call("evaluate",pins,b)[0].split()[2:]==["ask","1"]
    pins,b,_=wire(archive,q)
    call("evaluate",[sha(b'wrong'),*pins[1:]],b,False)
    call("evaluate",pins,b.replace(b"scene:0",b"scene:9"),False)
    return dict(shared_requests=len(rows),cells=4,encoded_sha256=sha(("\n".join(rows)+"\n").encode()),
           max_q24_error=max_err,invalid_inputs=2,rejected_rollouts=3,invalid_scope=2,receipts=result)

if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]).resolve()),indent=2))
