"""Count via all positive histograms, then independently compare the previously committed bins."""
from math import comb
import json
from pathlib import Path
from shutil import which
from string import Template
import subprocess
import sys
from tempfile import TemporaryDirectory

from . import count as first

HERE,check,digest = first.HERE,first.check,first.old.digest
FILES = ("VERIFY.md","results.json","direct.rs.in","direct.py","test_direct.py","FAILURE.md","test_repair.py")


def identity():
    return {name:digest((HERE/name).read_bytes()) for name in FILES}


def audit(n,j,zero,crossed,hists,visits):
    check(0<=j<=n and hists==comb(j+2,2)*(n-j+1))
    total = comb(j+2,2)*comb(n-j+2,2)
    check(0<=zero<=total and zero+visits==total)
    # A prefix can cross even when trailing negative events leave a nonpositive terminal decision.
    check(visits<=crossed<=n*total)


def verify(n,params,checkpoint=None):
    check(0<n<=512 and len(params)==2)
    for a,b,c,d,q,t in params:
        check(q>a>b>c>d>0 and t>=0 and (n+1)*(q+a)+t<2**63)
    text = Template((HERE/"direct.rs.in").read_text()).substitute(cap=n,pre=list(params[0]),post=list(params[1])).encode()
    compiler = Path(which("rustc"))
    version = subprocess.check_output([compiler,"--version"]).decode().strip()
    check(version=="rustc 1.96.0 (ac68faa20 2026-05-25)")
    with TemporaryDirectory() as folder:
        source = Path(folder)/"direct.rs"
        binary = source.with_suffix("")
        source.write_bytes(text)
        flags = ["--edition=2021","-Copt-level=3","-Coverflow-checks=yes","-Cstrip=symbols","-Cpanic=abort"]
        start = first.clock.now()
        subprocess.run([compiler,*flags,source.name],cwd=folder,check=True)
        built = first.clock.timing(start)
        info = dict(compiler=digest(compiler.read_bytes()),version=version,source=digest(text),flags=flags,
                    executable=digest(binary.read_bytes()),size=binary.stat().st_size)
        start = first.clock.now()
        output = subprocess.check_output([binary],cwd=folder)
        measured = first.clock.timing(start)
    if checkpoint is not None:
        with checkpoint.open("xb") as h:
            h.write(output)
    info["output"] = digest(output)
    bins = [[],[]]
    for row in output.splitlines():
        mode,j,zero,crossed,hists,visits = map(int,row.split())
        check(mode in (0,1) and len(bins[mode])==j)
        audit(n,j,zero,crossed,hists,visits)
        bins[mode].append((zero,crossed,hists,visits))
    check(all(len(items)==n+1 for items in bins))
    return bins,info,dict(build=built,loop=measured)


def run(checkpoint=None):
    files = identity()
    expected = json.loads((HERE/"results.json").read_bytes())
    check(first.identity()==expected["files"])
    params = first.real()
    check(expected["params"]==list(map(list,params)))
    n = expected["cap"]
    bins,info,clock = verify(n,params,checkpoint)
    output = {}
    for name,rows in zip(first.c.MODES,bins,strict=True):
        prior = expected["modes"][name]["slices"]
        for j,(new,old) in enumerate(zip(rows,prior,strict=True)):
            if list(new[:2])!=old[:2]:
                raise ArithmeticError((name,j,new,old))
        zero,positive,histograms,visits = map(sum,zip(*rows,strict=True))
        check(zero+positive==expected["modes"][name]["states"] and histograms==comb(n+4,4))
        output[name] = dict(zero=zero,positive=positive,four_counts=histograms,visits=visits,matched=len(rows))
    total = sum(row["zero"]+row["positive"] for row in output.values())
    check(total==expected["mixed"] and files==identity())
    return dict(files=files,compiler=info,counts=output,total=total,bits=(total-1).bit_length(),
                above_power_of_two=total-(1<<((total-1).bit_length()-1))),clock


if __name__=="__main__":
    out,clock = run(Path(sys.argv[2]) if len(sys.argv)>2 else None)
    with Path(sys.argv[1]).open("x") as h:
        print(json.dumps(clock,indent=2,sort_keys=True),file=h)
    print(json.dumps(out,indent=2,sort_keys=True))
