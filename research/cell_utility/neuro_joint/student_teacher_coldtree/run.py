"""Native tree DP with reconstruction checked against the independent Python compressor."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
import subprocess
import sys
from tempfile import TemporaryDirectory
import zlib

from ..student_teacher_robusttree import full as x
from prefix import root

t,b,d,w,o,check=x.t,x.b,x.d,x.w,x.o,x.check
clock=t.prior.clock
HERE=Path(__file__).parent
FILES=("PLAN.md","__init__.py","dp.cc","run.py","test_run.py","../student_teacher_robusttree/full.py",
       "../student_teacher_robusttree/bounds.json","../student_teacher_robusttree/selection.json",
       "../student_teacher_robusttree/optimum.py","../student_teacher_treeroute/bounds.py")
BUILD=["g++","-std=c++20","-O3","-Wall","-Wextra","-Werror"]


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def profile(order):
    d.valid(order)
    levels=b.profile(order)
    return tuple(levels[i] for i in d.ORIGINAL)


def sizes():
    # For type vectors occurring at several positions the state set is identical.
    totals={1:10+8,3:8*45+4*28,5:4*28*45,7:4*28*210,
            9:2*6*70*45,15:2*6*70*45,24:1}
    edges=(37800+totals[15]*2*6*70+totals[9]*2*6+totals[7]*2*6+
           totals[5]*2+totals[3]*2)
    return totals,edges


def derive(repo):
    (blocks,workers,slots),first,second,policies,public,timing=x.select(repo)
    report=json.loads((x.HERE/"bounds.json").read_bytes())
    batch=first+second
    front,proof=o.scan(batch)
    check(proof==report["proof"] and t.records(front)==report["front"])
    weights=Counter()
    for k,fee in batch:
        weights[k]+=fee
    options={d.ORIGINAL,b.shuffled(),b.by_weight(Counter(slots)),b.by_weight(weights),
             *policies.values(),*(v[4] for v in front)}
    choices=sorted(options)
    check([root(order) for order in choices]==[record["digest"] for record in report["placements"]])
    representatives=list({profile(order):None for order in choices})
    key=[next(order for order in choices if profile(order)==shape) for shape in representatives]
    check(key[0]==d.ORIGINAL and len(key)<=32)
    return blocks,workers,slots,batch,choices,key,public


def request(workers,orders):
    raw=b"".join(w.GRAM.pack(*workers[i].bases[src]) for i in d.ORIGINAL for src in range(3))
    return pack("<H",len(orders))+raw+b"".join(map(bytes,orders))


def compile_dp(binary):
    subprocess.run([*BUILD,str(HERE/"dp.cc"),"-lz","-o",str(binary)],check=True,timeout=120)
    return dict(compiler=subprocess.check_output([BUILD[0],"--version"]).decode().splitlines()[0],
                flags=BUILD[1:],backend=sha256(binary.read_bytes()).hexdigest(),
                compressor=zlib.ZLIB_RUNTIME_VERSION)


def parse(line,seed):
    nums=list(map(int,line.split()))
    charge,states,edges,fresh,cached,cpu,wall,rss=nums[:8]
    order=tuple(nums[33:])
    frequencies={k:v for k,v in enumerate(nums[8:33]) if v}
    check(len(nums)==57 and profile(order)==profile(seed))
    totals,total_edges=sizes()
    check(states==sum(totals.values()) and total_edges==edges and totals==frequencies)
    return order,dict(cold=charge,states=states,branches=edges,new_subsets=fresh,cached_subsets=cached,
                      selected=root(order)),dict(cpu=cpu,wall=wall,peak_kib=rss)


def native(raw,orders):
    with TemporaryDirectory() as directory:
        binary=Path(directory)/"solver"
        start=clock.now()
        build=compile_dp(binary)
        timing=dict(compile=clock.timing(start))
        start=clock.now()
        child=subprocess.run([str(binary)],input=raw,capture_output=True,check=True,timeout=3000)
        timing["solver"]=clock.timing(start)
        check(not child.stderr)
        outputs=[]
        timing["steps"]=[]
        cached=0
        for line,seed in zip(child.stdout.splitlines(),orders,strict=True):
            order,stats,steps=parse(line,seed)
            cached+=stats["new_subsets"]
            check(cached==stats["cached_subsets"])
            outputs.append((order,stats))
            timing["steps"].append(steps)
        return outputs,build,timing


def run(repo,scratch):
    files=identity()
    start=clock.now()
    _,workers,_,batch,choices,orders,public=derive(repo)
    payload=request(workers,orders)
    prep=clock.timing(start)
    solutions,build,stats=native(payload,orders)
    stamp=clock.now()
    current={}
    for i,(order,record) in enumerate(solutions):
        check(x.cold(workers,order,range(3))==record["cold"])
        matching=[v for v in choices if profile(v)==profile(order)]
        before=[x.cold(workers,v,range(3)) for v in matching]
        check(record["cold"]<=min(before))
        profile_ids=[choices.index(v) for v in matching]
        current[i]=dict(**record,matched=profile_ids,original=before,
                         edits=sum(o.values(batch,order))+public["paths"]["original"]["bytes"]["edits"])
    selected=b"".join(bytes(v) for v,info in solutions)
    check(identity()==files and len(selected)==24*len(orders))
    with scratch.open("xb") as file:
        file.write(selected)
    summary=dict(build=build,files=files,payload_bytes=len(payload),input=sha256(payload).hexdigest(),
                 selected=sha256(selected).hexdigest(),results=current)
    return summary,dict(prep=prep,native=stats,validate=clock.timing(stamp),total=clock.timing(start))


if __name__=="__main__":
    check(len(sys.argv)==4)
    t.s.m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
