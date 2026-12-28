"""Replay oracle frames through the six unmodified joint Rust wrapper features."""
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import struct
import subprocess
import sys

from joint_build import MODULES
from joint_seed import JOINT,blob,check,digest,wire
import joint_math as ref


HERE=Path(__file__).resolve().parent
FEATURES=("memory-cell-q12","neuron-plasticity","neuron-temporal-credit","neuron-calibration",
          "ndu-recursive","intuition-calibrated")


def emit(f,number):
    f.write(struct.pack("<I",number))


class Frames(ref.Check):
    def call(self,name,src,out,work=b"",expected=None,workspace=None):
        got,writes=super().call(name,src,out,work,expected,workspace)
        if type(out)==int:
            out=bytes([165])*out
        if type(work)==int:
            work=bytes(work)
        emit(self.file,MODULES.index(name))
        for value in (src,out,work,got,writes):
            emit(self.file,len(value))
            self.file.write(value)
        return got,writes


def compile_it(repo,libs,directory,rustc):
    version=subprocess.check_output([rustc,"-Vv"]).decode()
    check(version.startswith("rustc 1.96.0 ") and "host: x86_64-unknown-linux-gnu" in version)
    directory.mkdir()
    root="codex-rs/utils/hia-native/"
    gate=blob(repo,JOINT,"codex-rs/rust-toolchain.toml")
    check(b'channel = "1.96.0"' in gate)
    cargo=blob(repo,JOINT,root+"Cargo.toml")
    data={"rust-toolchain.toml":digest(gate),"Cargo.toml":digest(cargo)}
    source=directory/"src"
    source.mkdir()
    modules=["lib","borrowed","intuition_admission"]+[f.replace("-","_") for f in FEATURES]
    for module in modules:
        path=module+".rs"
        item=blob(repo,JOINT,root+"src/"+path)
        data[path]=digest(item)
        (source/path).write_bytes(item)
    for f in FEATURES:
        check((f+' = ["hia-native"]') in cargo.decode().splitlines())
    common=[rustc,"--edition=2024","-Copt-level=2","-Cpanic=abort"]
    flags=[item for f in ("hia-native",*FEATURES) for item in ["--cfg",'feature="'+f+'"']]
    rlib=directory/"libcodex_utils_hia_native.rlib"
    subprocess.run([*common,*flags,"--crate-name","codex_utils_hia_native","--crate-type","rlib",
                    source/"lib.rs","-o",rlib],check=True)
    exe=directory/"reader"
    driver=HERE/"joint_reader.rs"
    subprocess.run([*common,driver,"--extern","codex_utils_hia_native="+str(rlib),
                    "-Clink-arg="+str(libs/"joint.a"),"-o",exe],check=True)
    symbols={s.split()[-1] for s in subprocess.check_output(["nm","--defined-only",exe]).decode().splitlines()
             if s.split()[-1].startswith("codex_hia_")}
    check(symbols=={"codex_hia_"+n for n in MODULES})
    return exe,dict(version=version,features=FEATURES,source=data,reader=digest(driver.read_bytes()),
                    symbols=sorted(symbols),script=digest(Path(__file__).read_bytes()))


def run(repo,libs,out,rustc):
    receipt=(HERE/"joint_build.json").read_bytes()
    check(digest(receipt)=="38ed7e158ffa6044bc3cdc855633d060bf890c6a95fa3cf316435d482d2249d0")
    spec=json.loads(receipt)
    check(spec["archive"]==digest((libs/"joint.a").read_bytes()))
    prior=(HERE/"joint_math.json").read_bytes()
    check(digest(prior)=="f32060e5d7c42424f78fc16a226ad2cd441fe0904a210512a7a0410fe6ea13a8")
    check(digest(Path(ref.__file__).read_bytes())==json.loads(prior)["program"])
    exe,metadata=compile_it(repo,libs,out,rustc)
    frames=Frames(libs,spec)
    raw=out/"frames.bin"
    with raw.open("xb") as f:
        frames.file=f
        rng=Random(33718)
        for method in (ref.memory,ref.calibration,ref.recursive,ref.plasticity,ref.temporal,ref.intuition):
            check(method(frames,rng)==json.loads(prior)["results"][method.__name__])
        emit(f,len(MODULES))
    check(frames.rolling.hexdigest()==json.loads(prior)["sha"])
    check(dict(frames.stats)==json.loads(prior)["calls"])
    with raw.open("rb") as f:
        counts=json.loads(subprocess.check_output([exe],stdin=f,timeout=90))
    check(counts==[frames.stats[n] for n in MODULES])
    with raw.open("rb") as f:
        h=sha256()
        for chunk in iter(lambda:f.read(65536),b""):
            h.update(chunk)
    return dict(metadata=metadata,archive=spec["archive"],joint=JOINT,counts=dict(frames.stats),
                total=sum(counts),lengths_rejected=3,frame_bytes=raw.stat().st_size,frames=h.hexdigest())


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*(Path(p).absolute() for p in sys.argv[1:]))))
