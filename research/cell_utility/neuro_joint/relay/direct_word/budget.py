"""Static step count and independent replay of both largest v9 valid cases."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from ..direct_native.build import compile_c,entry
from ..direct_native.checks import core,good
from ..direct_native.operations import layout,invoke,vector
from ..model import check
from .word import assemble


HERE = Path(__file__).resolve().parent


def coefficients(program,inline):
    lengths = {f["name"]+"."+block["id"]:1+len(block["ops"])
               for f in program.as_dict()["functions"] for block in f["blocks"]}
    s = {k.removeprefix("sparse."):v for k,v in lengths.items() if k.startswith("sparse.")}
    overhead = 1+s["entry"]+s["check_last"]+s["inspect"]+s["success"]
    row = (s["scan"]+s["done_scan"]+s["row"]+s["store"]+s["loop"]
           +2*(1+lengths["read4.entry"]))
    entry = s["inspect"]+s["check_index"]+s["loop"]+s["multiply"]
    if not inline:
        check(lengths["carry.yes"]==lengths["carry.no"],"carry length")
        entry += 2+lengths["highword.entry"]+lengths["carry.entry"]+lengths["carry.yes"]
    check((overhead,row,entry)==(47,94,64 if inline else 69),"static coefficients")
    return overhead,row,entry


def run():
    from hepta.hia_agent_contract import installation_manifest
    locked = json.loads((HERE/"source.json").read_text())
    previous = locked["prior"]["prior"]["installed"]["images"]
    check(installation_manifest()==previous["hia"]["toolchain"],"installation")
    rows,x = list(good())[-1]
    ends,data,peak = layout(rows)
    check(peak*max(map(abs,x))<1<<127,"range")
    n,z = len(ends)//4,len(data)//10
    check((n,z,len(x))==(512,66048,512),"maximal")
    buffers = (ends,data,vector(x),bytes([165])*(16*n))
    expected = (0,vector([sum(x[j]*v for j,v in row) for row in rows]))
    audits = {}
    with TemporaryDirectory() as directory:
        local = Path(directory)
        info,_ = compile_c(local/"ref.so")
        check(info==previous["c"],"reference C")
        check(invoke(entry(local/"ref.so"),*buffers)==expected,"native C")
        for name in ("word","inline"):
            fn,program,image,_ = assemble(local/(name+".so"),name=="inline")
            check(image==locked["v9"][name]["image"],"bound v9 image")
            check(invoke(fn,*buffers)==expected,"native HIA")
            a,b,c = coefficients(program,name=="inline")
            steps = core(program,buffers,expected)
            check(steps==a+n*b+z*c,"interpreter count")
            audits[name] = dict(core=image["core"],constant=a,per_row=b,per_record=c,steps=steps)
    return dict(rows=n,entries=z,columns=len(x),lengths=list(map(len,buffers)),
                output=sha256(expected[1]).hexdigest(),audit=audits)


if __name__=="__main__":
    print(json.dumps(run(),indent=1,sort_keys=True))
