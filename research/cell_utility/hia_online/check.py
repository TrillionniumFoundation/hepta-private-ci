"""Compile and actually run the HIA editor, with an independent rational oracle."""
from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import random
import statistics
import struct
import subprocess
import sys
import tempfile
import time

from moments import native
from prefix import Q, encoded, root

HERE = Path(__file__).resolve().parent
MAX = 2**32-1


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def rational(c,p,r,actions):
    result = []
    for i in range(0,len(c),actions):
        den = sum(c[i:i+actions])+r
        for k in range(i,i+actions):
            result.append(round(Fraction(Q*c[k]+r*p[k],den)))
    return result


def wire(counts,prior,ridge,arms):
    n = len(counts)
    require(n==len(prior) and n%arms==0,"matrix")
    return struct.pack("<4sIII"+"I"*(2*n),b"HDU1",n//arms,arms,ridge,*counts,*prior)


def cases(records):
    tests = []
    def add(name,c,p,r,a):
        expected = rational(c,p,r,a)
        tests.append((name,wire(c,p,r,a),4*len(c)+7,0,struct.pack("<"+"I"*len(c),*expected)))
    cold = [0]*152
    c = cold.copy()
    add("cold",c,cold,4,8)
    for i,(s,a) in enumerate(records):
        c[8*s+a] += 1
        add(f"update-{i+1}",c,cold,4,8)
    for i,(s,a) in enumerate(records):
        minus = c.copy()
        minus[8*s+a] -= 1
        add(f"withdraw-{i+1}",minus,cold,4,8)
    add("ties",[0,0,0,0,1],[1,3,5,7,0],1,5)
    add("conflicts",[5,6,2,8],[Q,0,10,2],7,2)
    add("maxima",[MAX]*1024,[Q]*1024,MAX,16)
    add("single-max",[0,MAX],[Q,0],MAX,2)
    rng = random.Random(24122607)
    for i in range(96):
        a = 2+i%15
        length = a*rng.randint(1,64)
        add(f"random-{i}",[rng.getrandbits(32 if i%2 else 4) for _ in range(length)],
            [rng.randint(0,Q) for _ in range(length)],rng.choice((1,4,MAX,rng.randint(1,MAX))),a)
    good = wire(c,cold,4,8)
    failures = [("empty",b"",100),("partial-header",good[:15],100),
                ("unrecognized",b"XXXX"+good[4:],100),("incomplete",good[:-1],102),
                ("excess",good+b"x",102),("late-invalid",good[:-4]+struct.pack("<I",Q+1),101)]
    for k,off,value in [("zero",4,0),("large",4,65),("empty-arm",8,1),("arms",8,17),
                        ("no-ridge",12,0)]:
        failures.append((k,good[:off]+struct.pack("<I",value)+good[off+4:],100))
    tests.extend((k,b,615,status,b"") for k,b,status in failures)
    tests.append(("short-output",good,607,102,b""))
    return tests


def rust(binary,data,model):
    logits = list(struct.iter_unpack("<8I",data))
    weights = [list(v)+[0]*46 for v in zip(*logits,strict=True)]
    require(model==[weights],"published B model")
    x = [[Q*int(i==j) for i in range(64)] for j in range(19)]
    output = native(binary,dict(encoder=root("diagonal-v1-19"),rows=weights,features=x))
    require(output["logits"]==[list(r) for r in logits],"transfer")
    return output["head"]


def run(chain,toolchain,compiler,work,binary):
    libdir = chain/"qualification/trajectory-useful-learning"
    sys.path.insert(0,str(libdir))
    import hia_residual_probe as loader
    import hia_full_residual_probe as probe
    source = (HERE/"diagonal.hepta").read_bytes()
    data = json.loads((work/"basis.json").read_bytes())
    meta = json.loads((HERE.parent/"student/freeze_B.json").read_bytes())
    require(root(data)==meta["records_root"] and len(data["memory"])==19,"B identity")
    panel = cases(data["memory"])
    require(len({c[0] for c in panel})==len(panel),"case aliases")
    _,cc,info = loader.pinned_source(chain,toolchain.resolve(),compiler)
    with tempfile.TemporaryDirectory() as d:
        start = time.perf_counter_ns()
        lib,build = loader.build_kernel(source,cc,Path(d))
        elapsed = time.perf_counter_ns()-start
        req = dict(library=str(lib),artifact_sha256=build["artifact_sha256"],cases=[
            dict(name=name,wire_hex=b.hex(),output_capacity=n,scratch_capacity=19,coordinate_count=0)
            for name,b,n,_,_ in panel])
        begin = time.perf_counter_ns()
        process = subprocess.run([sys.executable,"-I","-S","-B",str(Path(probe.__file__)),
             "--native-worker"],input=encoded(req),capture_output=True,check=True,timeout=45)
        reply = json.loads(process.stdout)
        host = time.perf_counter_ns()-begin
        require(not process.stderr and not reply["hepta_modules_loaded"] and
                reply["artifact_sha256"]==build["artifact_sha256"],"artifact mismatch")
    changes = []
    times = []
    num = 0
    for test,out in zip(panel,reply["cases"],strict=True):
        name,b,n,status,expected = test
        require(out["name"]==name and out["abi_status"]==0 and out["status"]==status,"status "+name)
        actual = bytes.fromhex(out["output_hex"])
        require(actual==expected.ljust(n,b"\xa5"),"wrong coefficient or mutation "+name)
        require(out["input_and_guards_unchanged"] and out["scratch_suffix_unchanged"],"buffer "+name)
        if name.startswith(("update-","withdraw-")):
            times.append(out["native_call_wall_ns"])
        if name=="update-19":
            native_digest = rust(binary,actual[:608],data["weights"]["coverage"])
        num += len(expected)//4
        changes.append([name,status,hashlib.sha256(b).hexdigest(),hashlib.sha256(actual).hexdigest()])
    return dict(source=probe.digest(source),compiler=info["compiler_sha256"],build=build,
                records=meta["records_root"],head=native_digest,cases=len(panel),scores=num,
                statuses=dict(Counter(str(c[3]) for c in panel)),panel=root(changes),
                wall_ns=dict(build=elapsed,whole_worker=host,update_calls=times,
                             update_median=statistics.median(times)))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
