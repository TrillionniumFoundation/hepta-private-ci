"""Count all attainable histograms and stopping times without enumerating their Cartesian product."""
import json
from math import comb
from pathlib import Path
from shutil import which
from string import Template
import subprocess
import sys
from tempfile import TemporaryDirectory

from ..student_teacher_compact import native as old
from ..student_teacher_evidence import rust as clock

c,check = old.c,old.check
HERE = Path(__file__).parent
FILES = ("PLAN.md","count.rs.in","count.py","test_count.py",
         "../student_teacher_compact/lower.json","../student_teacher_compact/precision.py",
         "../student_teacher_compact/intervals.py","../student_teacher_compact/codec.py")


def identity():
    return {name:old.digest((HERE/name).read_bytes()) for name in FILES}


def real():
    return tuple((*m.weights[:4],-m.weights[4],m.layer.threshold) for m in c.models())


def compile_and_run(cap,params):
    compiler = Path(which("rustc"))
    check(0<cap<=512 and len(params)==2)
    for a,b,d,f,q,t in params:
        check(q>a>b>d>f>0 and t>=0 and (cap+2)*(q+a)+t<2**63)
    version = subprocess.check_output([compiler,"--version"]).decode().strip()
    check(version=="rustc 1.96.0 (ac68faa20 2026-05-25)")
    text = Template((HERE/"count.rs.in").read_text()).substitute(cap=cap,pre=list(params[0]),post=list(params[1])).encode()
    with TemporaryDirectory() as folder:
        work = Path(folder)
        src = work/"count.rs"
        src.write_bytes(text)
        flags = ["--edition=2021","-Copt-level=3","-Coverflow-checks=yes","-Cstrip=symbols","-Cpanic=abort"]
        start = clock.now()
        subprocess.run([compiler,*flags,src.name,"-o","count"],cwd=folder,check=True)
        build = clock.timing(start)
        binary = work/"count"
        artifact = dict(compiler=old.digest(compiler.read_bytes()),version=version,flags=flags,source=old.digest(text),
                        executable=old.digest(binary.read_bytes()),bytes=binary.stat().st_size)
        start = clock.now()
        out = subprocess.check_output([binary],cwd=folder)
        elapsed = clock.timing(start)
    readings = [[],[]]
    for line in out.splitlines():
        mode,n,zero,positive,scanned,doubles = map(int,line.split())
        check(mode in (0,1) and n==len(readings[mode]) and 0<=doubles<=scanned)
        check(0<=zero<=comb(n+2,2)*comb(cap-n+2,2))
        check(0<=positive<=comb(n+2,2)*comb(cap-n+2,2)*cap)
        readings[mode].append([zero,positive,scanned,doubles])
    check(all(len(rows)==cap+1 for rows in readings))
    return readings,artifact,dict(build=build,count=elapsed)


def basis(cap,params):
    rows,build,record = compile_and_run(cap,params)
    reports = []
    for bins in rows:
        zero,positive,scanned,doubles = map(sum,zip(*bins,strict=True))
        n = zero+positive
        reports.append(dict(uncrossed=zero,crossed=positive,states=n,bits=(n-1).bit_length(),
                            slices=bins,scanned=scanned,doubles=doubles))
    return reports,build,record


def run():
    files = identity()
    params = real()
    original = json.loads((c.p.HERE/"lower.json").read_bytes())
    reports,build,record = basis(c.N,params)
    result = {}
    for model,report in zip(c.models(),reports,strict=True):
        name = c.MODES[model.id]
        prior = original["modes"][name]
        check(prior["archive_lower"][-1]["at_least"]<=report["states"]<=prior["archive_upper"])
        result[name] = report
    mixed = sum(report["states"] for report in reports)
    check(original["mixed"]["lower"]<=mixed<=original["mixed"]["upper"] and identity()==files)
    return dict(files=files,compiler=build,modes=result,params=params,mixed=mixed,
                mixed_bits=(mixed-1).bit_length(),cap=c.N),record


if __name__=="__main__":
    output,times = run()
    with Path(sys.argv[1]).open("x") as h:
        print(json.dumps(times,indent=2,sort_keys=True),file=h)
    print(json.dumps(output,indent=2,sort_keys=True))
