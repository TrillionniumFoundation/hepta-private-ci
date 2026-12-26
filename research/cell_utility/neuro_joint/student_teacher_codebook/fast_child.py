"""Independent receiver for two verified integer kernels. No repository imports."""
from hashlib import sha256
from pathlib import Path
import json
import runpy
import sys

c=runpy.run_path("child.py")
check,interval,clock=c["check"],c["interval"],c["clock"]


def restore(body,method,fixed,reference):
    formula=runpy.run_path("formula.py")
    decoder=runpy.run_path("bounds.py")
    if body[:4]==b"PXA1":
        check(fixed=="none" and len(body)==7496)
        flags=[int.from_bytes(body[k:k+60],"little") for k in range(8,5768,60)]
        tails=[tuple(int.from_bytes(body[k+j:k+j+6],"little") for j in (0,6,12))
               for k in range(5768,7496,18)]
    else:
        known=body[:4]==b"PXL1"
        check((known and len(body)==8) or body[:4]==b"PXT1")
        teachers=Path("teachers.bin").read_bytes() if known else body[8:]
        states=formula["expand"](teachers)
        code=runpy.run_path("native.py")
        kernel=code["library"](Path("fixed.so").resolve(),fixed)
        counts=code["histograms"](kernel,states)
        flags,tails=code["features"](counts,formula["four"])
    return decoder["decode"](flags,tails,formula,reference,method)


def main():
    check(sys.flags.isolated)
    kind,mode,packed,digest,kernel,reference,method,head=sys.argv[1:]
    check(mode in ("table","point") and packed in ("0","1") and method in ("direct","bounded"))
    check(kind in ("PXA1","PXT1","PXL1"))
    probe=runpy.run_path("peak_probe.py")
    worker=probe["receiver"]
    rss=probe["rss"]
    log=dict(initial=rss())
    start=clock()
    body=c["decode"](kind,sys.stdin.buffer.read(7497),bool(int(packed)),digest)
    log["decoded"]=interval(start)
    mark=clock()
    model,history,path=restore(body,method,head,reference)
    check(sha256(model).hexdigest()==reference and model[:8]==b"PKS1"+bytes([1,2,6,0]))
    log["parameters"]=interval(mark)
    mark=clock()
    library=Path("kernel.so").resolve()
    if mode=="point":
        values=c["query"](probe,model[8:],library,kernel)
    else:
        values=worker["recover"](model[8:],library,kernel)
    del model
    log["integrate"]=interval(mark)
    log["ready"]=interval(start)
    log["memory"]=rss()
    output=sha256(worker["encode"](values)).digest()
    log["checked"]=interval(start)
    log["verified_memory"]=rss()
    print(json.dumps(dict(clock=log,levels=history,route=path),sort_keys=True),file=sys.stderr)
    sys.stdout.buffer.write(output)


if __name__=="__main__":
    main()
