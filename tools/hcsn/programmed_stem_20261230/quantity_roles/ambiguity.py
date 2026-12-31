"""Two pairs are indistinguishable to the downstream solver. One is a positive control."""
import json,sys
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from batch import image,Read,Bank,LinearCell,from_layers,RoleBind,freeze,sha

class Record:
    def __init__(self,h):
        self.h=h
        self.args=[]
    def solve(self,values,facts,output,dims):
        self.args.append(sha(freeze([values,facts,output,dims])))
        return self.h.solve(values,facts,output,dims)
    def __getattr__(self,k):return getattr(self.h,k)

def inspect(w):
    image10=image(w,"10")
    f=Read(image10,"primary",np.fromfile(w/"binding/relations.u8","u1"))
    bank=Bank(np.fromfile(w/"binding/roles.u8","u1"))
    examples={
        "device":[(f"Device J has 640 MB free. Device {x} saves 17 MB. How many MB are free on device J?",v)
                  for x,v in (("J","623"),("K","640"))],
        "inherited":[(f"Nora is the owner of 29 tickets and Quin is the owner of 7 tickets. How many tickets does {x} own?",v)
                  for x,v in (("Nora","29"),("Quin","7"))],
        "recognized":[(f"Nora owns 29 tickets and Quin owns 7 tickets. How many tickets does {x} own?",v)
                  for x,v in (("Nora","29"),("Quin","7"))],
    }
    results={}
    with LinearCell(w/"deps",*from_layers(image10)) as h:
        for label,pair in examples.items():
            records=[]
            for q,target in pair:
                r=Record(h)
                plan=RoleBind(f,bank)
                answer=plan.answer(q,r)
                assert r.args
                signature=sha(freeze([r.args,plan.lookups,plan.codes,plan.path,plan.status]))
                records.append(dict(signature=signature,target=target,answer=answer,
                    solver_calls=len(r.args),role_words=plan.lookups))
            collision=records[0]["signature"]==records[1]["signature"]
            assert collision==(label!="recognized")
            assert records[0]["target"]!=records[1]["target"]
            if not collision:assert all(v["target"]==v["answer"] for v in records)
            results[label]=dict(collision=collision,pair=records)
    return results

if __name__=="__main__":
    print(json.dumps(inspect(Path(sys.argv[1])),sort_keys=True,indent=1))
