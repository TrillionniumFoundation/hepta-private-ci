"""Single exact libtest in the pinned isolated P389 environment, with read-only input files."""
from pathlib import Path
from hashlib import sha256
import gzip
import json
import runpy
import sys

P = Path(__file__).resolve().parent
BASIC = P if (P/"upstream389.py").exists() else P.parent/"bundle415/typed_trace"
KEY = "positive432::compact_weights_and_exact_q61"
PLAN = "081956c3310686c1157b9132d084b04fd262582fb662e2ce4170b3a3478bcb4a"
APPEND = (b"\npub mod relaxation;\n\npub mod temporal_trace_anchored;\n"
          b"\npub mod rate_reader;\n\npub mod weight_reader;\n\n#[cfg(test)]\nmod positive432;\n")


def sha(data):
    return sha256(data).hexdigest()


def check(ok, label):
    if not ok:
        raise ValueError(label)


def fixed(path, expected):
    data = path.read_bytes()
    check(sha(data)==expected,"pinned "+path.name)
    return data


plan = json.loads(fixed(P/"plan432.json",PLAN))
numbers = plan["numbers"]
fixed(BASIC/"upstream389.py","676c31b3894fe6cb96aa8ca05f8958a01a216149a96f48a68918bfd81570be42")
u = runpy.run_path(str(BASIC/"upstream389.py"))
check(u["plan"]["compiled_source"] == plan["base"],"P389 source")
d,e,A,B=(u[k] for k in ("d","e","A","B"))


def modules():
    files = {k:fixed((P if k in ("positive432.rs","weight_reader.rs") else BASIC)/k,h) for k,h in plan["files"].items()}
    files["relaxation.rs"] = files["relaxation.rs"].partition(b"fn main() {")[0]
    check({k:sha(v) for k,v in files.items()} == plan["installed"],"kernel modules")
    return files


def inputs(path):
    packet = gzip.decompress(path.read_bytes())
    check(len(packet)==numbers["packet_bytes"]==449051 and sha(packet)==numbers["packet"],"fixture")
    data = {"rates.hrq":packet[:896], "table.hwq":packet[896:1067],
            "states.i128":packet[1067:-5856], "config.pin":bytes.fromhex(numbers["config"])}
    oracle = packet[-5856:]
    check(sha(oracle)==numbers["expected"] and sha(data["states.i128"])==numbers["states"],"integer oracle")
    check(sha(data["rates.hrq"])==numbers["new_hrq"] and
          sha(data["table.hwq"])==numbers["hwq"],"fresh binding")
    check(data["rates.hrq"][110:142]==data["config.pin"] and
          data["rates.hrq"][70:102].hex()==numbers["weights"],"pinned identity")
    return data,oracle


def compare(result,expected):
    check(len(result)==len(expected)==183*32,"two i128 words per row")
    acc = out = halves = 0
    for i in range(183):
        p = i*32
        acc += result[p:p+16] == expected[p:p+16]
        out += result[p+16:p+32] == expected[p+16:p+32]
        if i>=171 and result[p:p+32] == expected[p:p+32]:
            halves += 1
    check((acc,out,halves)==(183,183,12) and sha(result)==numbers["expected"],"all rows")
    return dict(accumulator_matches=acc,q61_matches=out,tie_matches=halves,result_sha256=sha(result))


def inner(state,params):
    files = modules()
    data,oracle = inputs(P/"vectors432.gz")
    ws,deps = u["setup"](state,params)
    root = ws/B
    src = root/"src"
    for name,b in files.items():
        with (src/name).open("xb") as f:
            f.write(b)
    lib = src/"lib.rs"
    with lib.open("ab") as f:
        f.write(APPEND)
    state.update(compiled_source=d["tree"](src),lib_blob=d["gitid"]("blob",lib.read_bytes()),
                 installed={k:sha((src/k).read_bytes()) for k in files},test_plan=PLAN,
                 fixture=numbers["packet"],config=numbers["config"])
    check((state["compiled_source"],state["lib_blob"])==(plan["tree"],plan["lib"]),"extended tree")
    image = d["build"](state,ws,B,deps)
    check(state[B]["inputs"]==119,"P389 plus five modules")
    raw = d["run"](state,"listing",[str(image),"--list","--format","terse"],12,root)
    keys = u["labels"](raw)
    state["listing"]["count"] = len(keys)
    check(len(keys)==351 and sha(raw)==plan["registration"],"test roster")
    u["check_names"](keys-set(plan["extra"]),u["plan"]["labels"]["current"])
    skip = d["run"](state,"ignored",[str(image),"--list","--ignored","--format","terse"],12,root)
    check(not skip,"ignored keys")
    scratch = Path("/tmp/positive432")
    scratch.mkdir()
    for name,raw in data.items():
        target=scratch/name
        target.write_bytes(raw)
        target.chmod(0o400)
    state["groups"]={}
    u["single"](state,root,image,"positive",[KEY],len(keys))
    check(state["groups"]["positive"]["complete"],"test")
    check({x.name for x in scratch.iterdir()}==set(data)|{"result"},"temporary output")
    check(all((scratch/k).read_bytes()==v for k,v in data.items()),"unchanged inputs")
    check(d["tree"](src)==plan["tree"],"unmodified source")
    state["agreement"]=compare((scratch/"result").read_bytes(),oracle)
    state["complete"]=True


def verify(path):
    modules()
    s=u["audit"](path,P/"drive432.py")
    check(s["test_plan"]==PLAN and s["installed"]==plan["installed"] and
          s["fixture"]==numbers["packet"] and s["config"]==numbers["config"],"fixture identity")
    check(s["compiled_source"]==plan["tree"] and s["lib_blob"]==plan["lib"],"test projection")
    check(s[B]["inputs"]==119 and not s["extra"],"inputs")
    roster=s["listing"]
    check(roster["count"]==351 and roster["stdout_sha"]==plan["registration"] and
          roster["stdout_bytes"]==plan["listing_bytes"],"tests")
    groups=u["recount"](s,{"positive":[KEY]},351)
    check(s["agreement"]==dict(accumulator_matches=183,q61_matches=183,tie_matches=12,
                                 result_sha256=numbers["expected"]),"numeric equality")
    return dict(commit=s["upstream"],tree=s["upstream_source"],experiment_tree=s["compiled_source"],
                inputs=[s[A]["inputs"],s[B]["inputs"]],image=s[B]["image"],registered=351,
                groups=groups,unselected=350,agreement=s["agreement"],config=s["config"],
                new_hrq=numbers["new_hrq"],weights=numbers["weights"],rates=numbers["rates"],
                hwq=numbers["hwq"],hwq_bytes=numbers["hwq_bytes"],baseline=plan["receipt428"],
                packet=numbers["packet"],receipt=sha(path.read_bytes()))


if __name__ == "__main__":
    if sys.argv[1:2]==["--verify"]:
        print(json.dumps(verify(Path(sys.argv[2])),indent=2,sort_keys=True))
    else:
        check(P==BASIC and (len(sys.argv)==3 or sys.argv[1:]==["inner"]),"staged run only")
        extras=["drive432.py","plan432.json","vectors432.gz"]+list(plan["files"])
        e["main"](inner,"drive432.py",u["SUPPORT"]+extras)
