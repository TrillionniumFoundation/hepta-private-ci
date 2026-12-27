"""Exact information staircase. Use no LP point until checked in rational arithmetic."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from time import process_time_ns, perf_counter_ns
import json
import sys
import numpy as np

from .assemble import PREVIOUS,HERE,SCALES,cases,aggregate,require,digest,PAIRED,amended
from ..student_teacher_crossreach.solve import pack,fmt,FIELDS
from ..student_teacher_crossreach.optimal import weighted,certificate


def study(repo,ledger,witness):
    trials,edges=cases(repo,ledger)
    known=json.loads(PREVIOUS.read_bytes())["tables"]
    results={m:{} for m in known}
    kinds=Counter()
    with witness.open("xb") as out:
        for mode,intent,mappings,v,sizes,labels in trials:
            for i,teacher in enumerate((*amended.src.TEACHERS,"shared")):
                group = f"{teacher}/{intent}"
                n = sizes[i] if i<3 else sizes.ravel()
                a = v[i] if i<3 else v.reshape(-1,v.shape[-1])
                hist = labels[i] if i<3 else labels.sum(axis=0)
                tests,accessible={},{}
                for scale,ids in mappings.items():
                    m,y=aggregate(ids,a,hist)
                    width=m.shape[1]
                    data=m,n,y
                    score,proof=certificate(data,weighted(data),np.full(width,468,dtype=np.int64))
                    kinds[score[5]]+=1
                    out.write(pack([mode,group,scale,score,proof])+b"\n")
                    tests[scale]=(score[1],score[3],score[4])
                    accessible[scale]=[width,*map(fmt,score)]
                for x,z in edges:
                    require(tests[x][0]<=tests[z][0] and tests[x][1]<=tests[z][2])
                for stage in ("3","5"):
                    control=known[mode][group+"/"+stage]["unrestricted"]
                    require(accessible["R"][1:6]==control[:5])
                earliest=next((s for s in SCALES[:-1] if tests[s][1]>0),None)
                maybe=next((s for s in SCALES[:-1] if tests[s][2]>0),None)
                results[mode][group]=dict(first=earliest,possible=maybe,tests=accessible)
    return dict(fields=("keys",*FIELDS), files={k:digest(HERE/k) for k in
                ("PLAN.md","assemble.py","solve.py","test_assemble.py")}, exact=digest(witness),
                optimizer=digest(PREVIOUS.parent/"optimal.py"), baseline=digest(PREVIOUS),
                pairing=digest(PAIRED), monotone=edges,methods=kinds,results=results)


if __name__=="__main__":
    require(len(sys.argv)==5)
    cpu,wall=process_time_ns(),perf_counter_ns()
    result=study(*map(Path,sys.argv[2:]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(dict(total=[process_time_ns()-cpu,perf_counter_ns()-wall])),file=out)
    print(json.dumps(result,indent=2,sort_keys=True))
