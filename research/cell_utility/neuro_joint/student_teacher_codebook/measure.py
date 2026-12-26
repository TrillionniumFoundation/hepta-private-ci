"""Cross-check every integer mass before timing the end-to-end receiver."""
from contextlib import contextmanager
from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory
import json
import subprocess
import sys
import zlib

from . import envelope as e,native

x,s,p,d,HERE,check=e.x,e.s,e.p,e.d,e.HERE,e.check
FILES=("FIXED.md","codecs.json","formula.py","source.py","fixed.cc","native.py","bounds.py",
       "measure.py","test_fixed.py","../student_teacher_bit/law.py")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


@contextmanager
def compiled():
    flags=["-std=c++17","-O3","-Wall","-Wextra","-Werror","-fPIC","-shared"]
    compiler=Path(which("g++"))
    with TemporaryDirectory() as directory:
        path=Path(directory)/"fixed.so"
        subprocess.run([compiler,*flags,"fixed.cc","-o",path],cwd=HERE,check=True)
        data=path.read_bytes()
        result=dict(compiler=x.digest(compiler.read_bytes()),version=subprocess.check_output(
            [compiler,"-dumpfullversion"]).decode().strip(),flags=flags,binary=x.digest(data),
            bytes=len(data),zlib=len(zlib.compress(data,9)))
        kernel=native.library(path,result["binary"])
        yield kernel,result,data


def run():
    files=identity()
    posted=json.loads((HERE/"codecs.json").read_bytes())
    check(s.identity()==posted["files"])
    profiles,indices,runs=s.inputs()
    check(x.digest(bytes(indices))==posted["meta"]["projected"])
    states=d.expand(runs)
    mark=x.source.timestamp()
    expected=[s.b.histogram(row,d.UNIT,d.ROUNDS) for row in profiles]
    costs=dict(reference=p.interval(mark))
    mark=x.source.timestamp()
    with compiled() as (kernel,version,_):
        costs["compile"]=p.interval(mark)
        check(version["compiler"]==json.loads((s.a.HERE/"shipping.json").read_bytes())["compiler"]["compiler"])
        mark=x.source.timestamp()
        results=native.histograms(kernel,states)
        costs["native"]=p.interval(mark)
        check(expected==results)
        mark=x.source.timestamp()
        reverse=[native.histograms(kernel,states,j,1)[0] for j in range(95,-1,-1)]
        costs["reversed"]=p.interval(mark)
        check(reverse[::-1]==expected)
        mark=x.source.timestamp()
        flags,tails=native.features(results,d.four)
        costs["features"]=p.interval(mark)
        mark=x.source.timestamp()
        packet,history,status=e.b.decode(flags,tails,vars(d),posted["meta"]["digest"])
        costs["decode"]=p.interval(mark)
        weights,corr,_,_=s.a.source()
        check(packet==s.a.compact(weights,corr))
    digest=x.digest(json.dumps(results,separators=(",",":")).encode())
    check(digest==json.loads((s.a.a.HERE/"base.json").read_bytes())["summary"]["histogram"])
    check(files==identity())
    return dict(files=files,compiler=version,integers=96*33,histogram=digest,model=x.digest(packet),
                route=status,levels=history,max_bits=max(v.bit_length() for row in results for v in row),
                total_bits=d.DEN.bit_length()),costs


if __name__=="__main__":
    result,clock=run()
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,sort_keys=True,indent=2),file=out)
    print(json.dumps(result,sort_keys=True,indent=2))
