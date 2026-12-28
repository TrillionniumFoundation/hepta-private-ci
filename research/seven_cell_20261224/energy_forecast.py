"""Freeze all streams before online feedback. Cross-check every original head."""
import json
from pathlib import Path
import subprocess
import sys

from room_data import check,digest,encode
from site_data import HERE,read,write
from site_native import Native,keep
from readout_model import ARMS,score,reference,columns
from energy_fit import view


def physical(native,model,rows,libs):
    batches = []
    probes = 0
    values = []
    max_error = 0
    original = model["models"][0]
    check(original["name"]=="original","physical domain")
    m = dict(name="cell:energy-original",theta=[4*v for v in original["weights"]])
    from linear_native import Linear,Q
    kernel = Linear(libs)

    for i in range(0,len(rows),256):
        inputs = rows[i:i+256]
        request = encode(dict(samples=inputs,models=[m],trials=True,
                              separate=False,dataset="Energy374"))
        keep(native.root/f"request-{i}.json",request)
        raw = subprocess.check_output([native.exe],input=request,timeout=100)
        keep(native.root/f"reply-{i}.json",raw)
        result = json.loads(raw)
        n = len(inputs)
        check(result["authority"]=="DENY_ALL" and result["forwards"]==n and
              result["macs"]==1152*n and result["rejections"]==5 and
              result["request"]==digest(request) and len(result["heads"])==1,"Reader")
        batches.append(dict(request=result["request"],result=digest(raw),n=n,
                            encoder=result["encoder"],head=result["heads"][0]))
        probes += result["rejections"]
        for j,(row,r) in enumerate(zip(inputs,result["records"],strict=True)):
            check(row["row"]==r["row"] and len(r["receipts"])==len(r["scores"])==1,"receipt")
            e = native.feature(row,m,result,j,0)
            check(columns(row,native.intref)[0]==e["phi"],"training eligibility invariant")
            p = kernel.score(original["weights"],e["phi"],Q)
            v = r["scores"][0]
            check(abs(4*p-v)*4<=75,"physical Q24 vs Q22")
            max_error = max(max_error,abs(4*p-v))
            values.append(v)
    check(len({(b["encoder"],b["head"]) for b in batches})==1,"physical identity")
    audit = native.finish()
    check(audit["counts"]=={"eligibility":len(rows)},"all native returns")
    return dict(batches=batches,rejected=probes,forwards=len(rows),macs=1152*len(rows),
                attention_pairs=136*len(rows),calls=audit["calls"],abi=audit["counts"],
                physical_prediction_hash=digest(encode(values)),max_error_q24=max_error,
                native=kernel.audit()),values


def forecast(folder,abi,libs,exe,pin,root):
    root.mkdir(exist_ok=False)
    oracle = reference(abi)
    train,valid,test = [view(folder,t+".json") for t in ("train","valid","test")]
    model = read(HERE/"energy_fit.json")
    selected = read(HERE/"energy_select.json")
    check(model["inputs"]==digest(encode(train)) and selected["inputs"]==digest(encode(valid))
          and selected["model"]==digest(encode(model)) and len(test)==392,"frozen selection")
    native = Native(root/"physical",Path(exe),Path(abi),pin)
    report,actual = physical(native,model,train+valid+test,libs)
    p,stats = score(libs,model["models"],test,oracle)
    check(max(abs(4*r[0]-q) for r,q in zip(p,actual[-392:],strict=True))<=18,"surrogate")
    streams = dict(arms=ARMS,p=p,physical_q24=actual[-392:])
    write(root/"energy_streams.json",streams)
    write(root/"energy_forecast.json",dict(fit=selected["model"],selection=digest(encode(selected)),
          winner=selected["winner"],features=digest(encode(test)),streams=digest(encode(streams)),
          physical=report,**stats))


if __name__=="__main__":
    forecast(*sys.argv[1:-1],Path(sys.argv[-1]))
