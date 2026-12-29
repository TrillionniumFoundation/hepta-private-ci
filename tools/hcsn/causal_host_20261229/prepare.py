"""CPU-only packet preparation and independent checks. No Rust binaries are run here."""
import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"

import argparse
from hashlib import sha1, sha256
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
import numpy as np

HERE = Path(__file__).resolve().parent
STEM = HERE.with_name("causal_stem_20261229")
RELEASE = "29a266de424cbe9aee465b47fb329a4e65d176c6bacbdad5d783f313c6fc26d2"
SIZES = ("compact","0.1B","0.5B","1B")
SOURCES = json.loads((HERE/"SOURCE.json").read_bytes())
Q = 1 << 24


def require(condition, why):
    if not condition:
        raise ValueError(why)


def hash32(b):
    return sha256(b).digest()


def check_source(root, section, *, partial=False):
    facts = SOURCES[section]
    checked = []
    for name,expected in facts["files"].items():
        if partial and not name.endswith(("/cell_head.rs","/shared_encoder.rs")):
            continue
        raw = (root/name).read_bytes()
        # The repository's Git blob identifier is a file-version check.
        git = sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()
        require(git == expected,"source mismatch "+name)
        checked.append(name)
    return checked


def dependencies(sizes):
    manifest = (STEM/"RELEASE.json").read_bytes()
    require(hash32(manifest).hex()==RELEASE,"release")
    ledger = json.loads(manifest)["files"]
    needs = ["stem.py","infer.py","program.py","protected.py","native.py","shadow.py","q24_renewal.hepta"]
    needs += [f"results/{s}/{n}" for s in sizes for n in
              ("weights.npz","ci_prior.npz","build.json","transfer.json")]
    for n in needs:
        b = (STEM/n).read_bytes()
        require(ledger[n]==[len(b),hash32(b).hex()],"bad dependency "+n)
    return ledger


def u(n):
    return struct.pack(">Q",n)


def vector(v):
    vals = np.asarray(v,dtype=">i8",order="C")
    return u(vals.size)+vals.tobytes()


def fp(v):
    return np.asarray(v,dtype=">f4",order="C").tobytes()


class PublicRuntime:
    def __init__(self):
        from hepta.hia_agent_assembly import assemble_program
        self.program = assemble_program((HERE/"finish.hepta").read_bytes())
        self.calls = self.steps = 0
        self.program_sha256 = None

    def run(self, name, args):
        from hepta.hia_core_api import execute_core
        result = execute_core(self.program,name,args,max_steps=16,max_heap_bytes=0)
        require(result["status"]=="returned" and result["resources"]["live_bytes"]==0,"scalar VM")
        self.calls += 1
        self.steps += result["steps"]
        self.program_sha256 = result["program_sha256"]
        return result["result"]


def packet(size, tmp, ledger, vm):
    from infer import verified_model
    from native import Native
    from shadow import events, Readout, quantize
    from stem import HEADS,digest
    base,edit = verified_model(size),verified_model(size,"ci")
    require(HEADS==("PERC","MEM","PRED","CTRL","VERIFY","ACT","LEARN"),"ordering")
    d = base.d
    prefix = f"results/{size}/"
    body = bytearray(b"HCSNCH01"+u(d)+bytes.fromhex(RELEASE))
    for filename in ("weights.npz","ci_prior.npz"):
        body.extend(bytes.fromhex(ledger[prefix+filename][1]))
    encoder = hash32(body[:80])
    x = events()
    op,readout = Native(tmp),Readout(tmp)
    keys,state = base.run(x,native=op)
    two = (base.head,edit.head)
    words = [quantize(head) for head in two]
    for head in two:
        body.extend(fp(head))
    y = np.concatenate([readout(keys[0,:2],two[0]),readout(keys[0,2:],two[1])])
    max_gap = 0.
    first = vm.calls
    negative_fraction = 0
    marker = []
    for tick in range(4):
        gen = tick//2+1
        k = keys[0,tick,:-1]
        z = quantize(k)
        matrix = words[gen-1]
        body.extend(fp(x[0,tick])+fp(k)+y[tick].astype(">i8").tobytes())
        raw = two[gen-1] @ keys[0,tick]
        max_gap = max(max_gap,float(np.max(np.abs(raw-y[tick].reshape(-1)/Q))))
        inp = hash32(b"hepta.neuron.shared-encoder.input.q24.v1"+vector(quantize(x[0,tick])))
        feat = hash32(b"hepta.neuron.shared-encoder.feature.q24.v1"+vector(z))
        body.extend(inp+feat)
        for j,name in enumerate(HEADS):
            ident = ("cell:"+name.lower()).encode()
            label = u(len(ident))+ident+u(gen)+encoder
            weights = np.zeros((6,d),np.int64)
            bias = np.zeros(6,np.int64)
            weights[:4] = matrix[j*4:j*4+4,:-1]
            bias[:4] = matrix[j*4:j*4+4,-1]
            bias[5] = Q
            head = hash32(b"hepta.neuron.cell-head.v1"+label+u(d)+u(4)+u(0)+
                          vector(weights)+vector(bias))
            logits = y[tick,j]
            outputs = []
            for w,b in zip(weights,bias,strict=True):
                total = int(b)*Q+sum(int(a)*int(v) for a,v in zip(w,z,strict=True))
                require(-2**63<=total<2**63,"scalar domain")
                result = vm.run("truncate",[total])
                negative_fraction += int(total<0 and total%Q!=0)
                outputs.append(result)
            require(outputs==logits.tolist()+[0,Q],"HIA scalar/native mismatch")
            require(vm.run("abstain",[outputs[5],0]) is True,"fixture policy")
            action = hash32(b"hepta.neuron.cell-head.action.v1"+label+head+inp+feat+
                            vector(logits)+u(0)+u(Q)+b"\x01")
            body.extend(head+action)
            if name=="PRED":
                marker.append(dict(ordinal=tick,generation=gen,head=head.hex(),
                                   action=action.hex(),logits=logits.tolist()))
    packet = bytes(body)
    require(len(packet)==112+2*28*(d+1)*4+4*((32+d)*4+224+512),"packet size")
    return packet,dict(width=d,bytes=len(packet),sha256=hash32(packet).hex(),encoder=encoder.hex(),
                       terminal_state=digest(state),native_recurrence=op.report,head=readout.report,
                       public_scalar_calls=vm.calls-first,negative_fractional_sums=negative_fraction,
                       predictions=marker,compared_scores=112,fixture_auxiliary_scores=56,
                       expected_digests=64,max_abs_f32_vs_q24=max_gap)


def crosscheck(exe, data, width):
    def exercise(raw, expected, reason=None):
        run = subprocess.run([str(exe),expected],input=raw,capture_output=True,timeout=20)
        if reason:
            require(run.returncode==1 and run.stderr.decode().strip()==reason,
                    "unexpected control "+repr((run.returncode,run.stderr,reason)))
        else:
            require(run.returncode==0 and run.stdout.decode()==f"verified {width} 4 28 112 64\n",
                    "unexpected result "+repr((run.returncode,run.stderr)))
    exercise(data,hash32(data).hex())
    exercise(data,"0"*64,"pin")
    # Recompute the outside digest for these malformed packets to exercise inner checks.
    frame = 112+2*28*(width+1)*4
    scores = frame+(width+32)*4
    controls = {"magic":(0,b"Z"),"width":(8,u(4097)),"release":(16,bytes(32)),
                "identity":(48,bytes(32)),"domain":(112,struct.pack(">f",float("nan"))),
                "edit":(112,struct.pack(">f",7.0)),
                "score":(scores,u(8*Q+1)),"features":(scores+224,bytes(32)),
                "head":(scores+224+64,bytes(32)),"action":(scores+224+96,bytes(32))}
    for reason,(offset,patch) in controls.items():
        bad = data[:offset]+patch+data[offset+len(patch):]
        exercise(bad,hash32(bad).hex(),reason)
    for bad,reason in ((data[:-1],"short"),(data+b"\x00","trailing")):
        exercise(bad,hash32(bad).hex(),reason)
    return ["pin",*controls,"short","trailing"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes",choices=SIZES,nargs="+",default=SIZES)
    ap.add_argument("--emit",type=Path,help="create a new directory of uncompressed .hch packets")
    choice = ap.add_mutually_exclusive_group()
    choice.add_argument("--host-tree",type=Path,help="check all Rust host source pins")
    choice.add_argument("--fixture-tree",type=Path,help="check just the two archived Rust interfaces")
    args = ap.parse_args()
    require(len(set(args.sizes))==len(args.sizes),"duplicate preset")
    import hepta
    public = check_source(Path(hepta.__file__).resolve().parent.parent,"Hepta")
    host = []
    if args.host_tree or args.fixture_tree:
        host = check_source(args.host_tree or args.fixture_tree,"host",partial=bool(args.fixture_tree))
    ledger = dependencies(args.sizes)
    sys.path.insert(0,str(STEM))
    vm = PublicRuntime()
    for v,expected in ((-Q-1,-1),(-Q+1,0),(Q-1,0),(Q+1,1)):
        require(vm.run("truncate",[v])==expected,"signed truncation")
    for t in (Q-1,Q,Q+1):
        require(vm.run("abstain",[Q,t])==(Q>t),"strict threshold")
    if args.emit:
        args.emit.mkdir()
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp)/"verify"
        compiler = ["g++","-std=c++20","-O2","-Wall","-Wextra","-Werror"]
        subprocess.run([*compiler,str(HERE/"verify.cpp"),"-lcrypto","-o",str(exe)],
                       check=True,timeout=45)
        for size in args.sizes:
            work = Path(tmp)/size
            work.mkdir()
            data,report = packet(size,work,ledger,vm)
            report["cpp_rejections"] = crosscheck(exe,data,report["width"])
            if args.emit:
                with (args.emit/f"{size}.hch").open("xb") as f:
                    require(f.write(data)==len(data),"short write")
            out[size] = report
    print(json.dumps(dict(release=RELEASE,authority="DENY_ALL",host_actions=0,
                     rust_built=False,rust_executed=False,source_blobs_verified=public+host,
                     calls=vm.calls,steps=vm.steps,program_sha256=vm.program_sha256,
                     numpy=np.__version__,python=sys.version.split()[0],
                     files={n:hash32((HERE/n).read_bytes()).hex() for n in
                            ("SOURCE.json","prepare.py","causal_host.rs","finish.hepta","verify.cpp")},
                     compiler=compiler,packet_checks=out),indent=2,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
