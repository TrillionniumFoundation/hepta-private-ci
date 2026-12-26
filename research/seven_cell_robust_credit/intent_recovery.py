"""Functional recovery checks over disposable copies of the recorded panel. No model or ledger writes."""
from pathlib import Path
import json
import tempfile
import sys
from intent_host import verify,step
from sense_prepare import HERE,digest,check,put,dump


def run(stack,panel):
    spec=HERE/"intent_live.json"
    expected=json.loads(spec.read_bytes())["result"]
    witness=expected["witness"]
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)/"local"
        v=verify(stack,panel,root)
        check(v["result"]==expected and not v["live_agentd"],"signed reference")
        originals={k:(root/k).read_bytes() for k in ("validation","selected","used")}
        def replay(key):
            return step("cold",stack,panel,root,key)
        total={}
        for item,atom in [("validation",26),("used",26),("selected",1)]:
            path=root/item
            raw=originals[item]
            cases={"truncated":raw[:-1],"absent_payload":b"","extra":raw+raw[:atom]}
            if atom==26:
                cases["reordered"]=raw[atom:2*atom]+raw[:atom]+raw[2*atom:]
                cases["duplicate"]=raw[:atom]*2+raw[2*atom:]
            indices=[0,len(raw)//2,len(raw)-1] if atom==1 else [4,10,14,18,22,len(raw)-1]
            for index in indices:
                cases["changed_"+str(index)]=raw[:index]+bytes([raw[index]^1])+raw[index+1:]
            for name,content in cases.items():
                path.write_bytes(content)
                try:
                    replay(witness)
                except ValueError as exc:
                    total[item+"_"+name]=str(exc)
                else:
                    raise ValueError("accepted altered replay")
                check(path.read_bytes()==content,"unexpected writes")
            path.write_bytes(raw)
        try:
            replay("0"*64)
        except ValueError as exc:
            total["witness"]=str(exc)
        else:
            raise ValueError("accepted unrelated selection witness")
        check(replay(witness)==expected,"clean restart")
        check(all((root/k).read_bytes()==v for k,v in originals.items()),"read only")
    return dict(refusals=total,count=len(total),reopened=True,live_replay=False,reference=digest(spec),
                code=digest(Path(__file__)))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
