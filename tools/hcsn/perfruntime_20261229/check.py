"""Verify the generated overlay, exercise the metering parser and review a component."""
import ast
from base64 import b64decode
import json
import lzma
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from generate import check, sha, OWNER, SAMPLE, OUTSIDE
import nanos
import component


def digest(path):
    return sha(path.read_bytes())


def data(path):
    return json.loads(path.read_bytes())


def parser(readings,stages):
    # Reformat the independent Linux clock probe for parser coverage only.
    # No service command, counters, signature, receipt or checked file is made.
    check(not readings["agentd"] and not readings["qualification"],"test context")
    line = []
    for name,record in zip(stages,readings["calls"],strict=True):
        lo,hi,u,s,cu,cs = record
        line += [f"ACCOUNT {name} {u} {s} {cu} {cs}",f"CPUPOINT {name} {lo}"]
    buf = ("\n".join(line)+"\n").encode()
    times = {k:[[x],0] for k,x in zip(("B","B2","C"),readings["live_ns"],strict=True)}
    def call(which,body,values):
        return nanos.summarize(which,[body],stages,dict(phases=values),0,"")
    for arm,mode in nanos.ARMS.items():
        raw = f"EXECUTOR {mode}\n".encode()+buf
        v = call(arm,raw,times)
        check(sum(v["segment_ns"])==readings["calls"][-1][0],"CPU")
    refused = []
    for tag,body,live in [
        ("wrong_runtime",b"EXECUTOR two\n"+buf,times),
        ("duplicate_runtime",b"EXECUTOR current\n"+raw,times),
        ("no_runtime",buf,times),
        ("missing_marker",raw.replace(b"CPUPOINT prepared ",b"missing ",1),times),
        ("changed_label",raw.replace(b"CPUPOINT fixture ",b"CPUPOINT bad ",1),times),
        ("reversed_clock",raw.replace(line[-1].encode(),b"CPUPOINT recovered 1",1),times),
        ("missing_pair",raw.replace(b"ACCOUNT closed ",b"NONE closed ",1),times),
        ("early_sample",raw,dict(times,B=[[0],0])),
        ("late_sample",raw,dict(times,C=[[10**15],0])),
        ("length",raw,dict(times,B2=[[],0])),
    ]:
        try:
            call("T",body,live)
        except ValueError:
            refused.append(tag)
        else:
            raise ValueError("accepted "+tag)
    return refused


def verify(generated,records,probe):
    info = data(records/"assembly.json")
    for name,pin in info["files"].items():
        check(digest(generated/name)==pin,"generated "+name)
    code = (generated/"restore.py").read_text()
    const = {node.targets[0].id:node.value.value for node in ast.parse(code).body
             if isinstance(node,ast.Assign) and isinstance(node.value,ast.Constant)}
    check(const["CANDIDATE"]==info["trial"],"candidate")
    files = json.loads(lzma.decompress(b64decode(const["PAYLOAD"],validate=True)))
    patch = {k:b64decode(v,validate=True) for k,v in files["patch"].items()}
    check({k:sha(v) for k,v in patch.items()}==info["rust"],"Rust")
    check(component.RUNTIME.encode() in patch[OWNER] and component.NANO.encode() in patch[SAMPLE],
          "source reuse")
    check(patch[SAMPLE].count(b'println!("CPUPOINT ')==1 and
          patch[OWNER].count(b'println!("EXECUTOR ')==1, "markers")
    for name,pin in OUTSIDE.items():
        check(sha(b64decode(files["extra"][name][1],validate=True))==pin,"dependency")
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        for name,(_,encoded) in files["extra"].items():
            if name.startswith("protocol/"):
                check(name=="protocol/"+Path(name).name,"path")
                (work/Path(name).name).write_bytes(b64decode(encoded,validate=True))
        check(digest(work/"nanos.py")==digest(Path(__file__).with_name("nanos.py")),"meter")
        src = '''import json,peer130,review130,prepare130,relay130,controller130
from reg96_tickcheck import ORDER
assert not hasattr(controller130,"launch")
assert not hasattr(review130,"audit")
try:
 relay130.route(None,"actor")
except RuntimeError: pass
else: raise AssertionError("route")
print(json.dumps(prepare130.scripts(),sort_keys=True,separators=(",",":")))
print(json.dumps(ORDER))'''
        out = subprocess.check_output([sys.executable,"-BS","-c",src],cwd=work)
        scripts,marks = out.splitlines(keepends=True)
        check(sha(scripts)==info["scripts_sha"] and len(json.loads(scripts))==29, "compiled protocol")
        p = (work/"peer130.py").read_text()
        check(p.count('prepare("T", self.program, usage)')==1 and
              p.index('prepare("T",') < p.index('os.environ["HEPTA_OWNER_SCHEDULER"]'),"same builder")
        rejected = parser(data(probe),json.loads(marks))
    return dict(source_clocks_identical=True, protocol_items=29, import_ok=True,
                rejected_parser_changes=rejected, production_transport=False,
                agentd_batches=0, qualification=False)


def read_component(obj):
    check(not obj["agentd"] and not obj["qualification"] and obj["cpus"]==1
          and obj["rejected"]==3,"scope")
    check(sha(component.SOURCE.encode())==obj["source"] and
          sha(component.CARGO.encode())==obj["manifest"],"inputs")
    check(set(obj["versions"])=={"tokio","rustix"} and
          all(re.fullmatch("[a-f0-9]{64}",obj[k]) for k in ("lock","binary")), "compile")
    rows = obj["pilots"]+obj["pairs"]
    check(len(obj["pilots"])==2 and "".join(r["arm"] for r in rows)=="RTRTTRTRRT","arms")
    for i,row in enumerate(rows):
        check(row["lanes"]==(2 if i<2 else 16) and len(row["sum_cuts_ns"])==3
              and all(type(row[k]) is int and row[k]>0 for k in
                      ("elapsed_ns","worker_us","driver_ns","sum_last_ns")),"values")
        check(0<=row["inconsistent_cut_count"]<=row["lanes"]*3, "barriers")
        if row["inconsistent_cut_count"]==0:
            seq = [*row["sum_cuts_ns"],row["sum_last_ns"]]
            check(all(type(v) is int and v>0 for v in seq) and seq==sorted(seq),"CPU")
    pairs = {}
    for field in ("worker_us","driver_ns","elapsed_ns","sum_last_ns"):
        a = [r[field] for r in obj["pairs"] if r["arm"]=="R"]
        b = [r[field] for r in obj["pairs"] if r["arm"]=="T"]
        pairs[field] = dict(R_mean=sum(a)/4,T_mean=sum(b)/4,
                            differences=[t-r for r,t in zip(a,b,strict=True)])
    return dict(pairs=pairs, mismatches=sum(r["inconsistent_cut_count"] for r in rows),
                barriers=sum(3*r["lanes"] for r in rows),agentd_batches=0,qualification=False)


if __name__=="__main__":
    if sys.argv[1]=="check":
        result=verify(*(Path(p) for p in sys.argv[2:]))
    elif sys.argv[1]=="component":
        result=read_component(data(Path(sys.argv[2])))
    else:
        raise SystemExit("check FILES REPORT PROBE or component RESULT")
    print(json.dumps(result,sort_keys=True,indent=2))
