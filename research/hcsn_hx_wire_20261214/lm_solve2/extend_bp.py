"""The first search ended at its largest rate. Extend the validation grid."""
from strong import bp, mixer, json, train, Path, data
import sys

if __name__=="__main__":
    x,valid,_,_=train.read(Path(sys.argv[1]))
    rows=data.windows(x)
    op,_,reader=mixer("put")
    rec=json.loads(Path(sys.argv[2]).read_text())
    for mul in (6.,8.,12.):
        r=bp(op,reader,x,rows,valid,valid,13,False,mul)
        item=dict(multiplier=mul,valid=r["valid"],short=r["prefix"]["valid"],cpu_s=r["cpu_s"])
        rec["scores"].append(item)
        print(item,flush=True)
    rec["choice"]=min(rec["scores"],key=lambda s:s["valid"])["multiplier"]
    Path(sys.argv[3]).write_text(json.dumps(rec,allow_nan=False,indent=2)+"\n")
