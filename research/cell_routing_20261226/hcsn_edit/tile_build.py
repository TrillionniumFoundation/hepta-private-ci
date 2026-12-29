"""Specialize only the 289-column elimination loop. All original checks remain."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from fp_bootstrap import pinned, check, digest, compile_bytes
from fp_compile import emit
from build_head import IMAGE,BOOT

HERE=Path(__file__).resolve().parent
INPUT="0094277940f7c63b525c62ec6deca6e0ceb524997c5bf6d46220e47f0517239a"
OPTIONS=(2,4,8,16)


def tiled(source,lanes):
    check(lanes in OPTIONS and 288%lanes==0,"width")
    check(sha256(source).hexdigest()==INPUT,"source")
    raw=source.decode()
    before,body=raw.split("  slim:u64 = const()",1)
    tail=body[body.index("block advance("):]
    lines=["  jump tile(sa,sr,sk,si,sw,snext)",
           "block tile(ta0:mutbuf,tr0:u64,tk0:u64,ti0:u64,tw0:u64,tj0:u64)",
           "  colstep:u64 = const() {\"value\":8}"]
    for i in range(lanes):
        lines.extend([
            f'  tilep{i}:u64 = int.add.wrap(tr0,tj{i})',
            f'  tileq{i}:u64 = int.add.wrap(ti0,tj{i})',
            f'  tilex{i}:usize = int.cast(tilep{i}) {{"mode":"wrap"}}',
            f'  tiley{i}:usize = int.cast(tileq{i}) {{"mode":"wrap"}}',
            f'  tilev{i}:u64 = buffer.load64(ta0,tilex{i})',
            f'  tileu{i}:u64 = buffer.load64(ta0,tiley{i})',
            f'  tilem{i}:u64 = fp64.mul(tw0,tilev{i})',
            f'  tiled{i}:u64 = fp64.sub(tileu{i},tilem{i})',
            f'  _ = buffer.store64(ta0,tiley{i},tiled{i})',
            f'  tj{i+1}:u64 = int.add.wrap(tj{i},colstep)'])
    lines.extend(['  slim:u64 = const() {"value":2312}',
                  f'  again:bool = compare.lt(tj{lanes},slim)',
                  f'  branch again tile(ta0,tr0,tk0,ti0,tw0,tj{lanes}) advance(ta0,tr0,tk0,ti0)'])
    return (before+"\n".join(lines)+"\n"+tail).encode()


def build(root,seed,folder,output):
    pinned(root,seed)
    sys.path.insert(0,str(root))
    exe=folder/"compiler2"
    check(digest(exe)==IMAGE and digest(folder/"word_receipt.json")==BOOT,"compiler")
    output.mkdir(mode=0o700)
    report={}
    for n in OPTIONS:
        src=tiled((HERE/"solve.hepta").read_bytes(),n)
        negative=compile_bytes(seed,src)
        check(negative.returncode and not negative.stdout,"stock")
        probe=compile_bytes(exe,src)
        if probe.returncode:
            report[n]=dict(exit=probe.returncode,bytes=len(probe.stdout),source=sha256(src).hexdigest())
            print("rejected",n,probe.returncode,flush=True)
            continue
        a,b=[emit(exe,src,output/f"w{n}x{i}") for i in (1,2)]
        check(a==b and a["instructions"]=={"divsd":1,"mulsd":n+1,"subsd":n+1},"repeat")
        report[n]=dict(exit=0,program=a,stock_exit=negative.returncode)
    pinned(root,seed)
    with (output/"tiles.json").open("x") as handle:
        print(json.dumps(dict(compiler=IMAGE,source=INPUT,results=report,builder=digest(Path(__file__))),
                         allow_nan=False,separators=(",",":"),sort_keys=True),file=handle)


if __name__=="__main__":
    build(*(Path(v).resolve() for v in sys.argv[1:]))
