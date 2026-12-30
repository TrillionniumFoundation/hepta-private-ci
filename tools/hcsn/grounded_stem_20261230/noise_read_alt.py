"""Non-identical build diagnostic, never a replacement for the exact old replay."""
from pathlib import Path
import argparse
import sys
import hashlib
import json
import subprocess
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import noise_read_eval as e


def alternate(basis):
    env,first,_=e.sources(basis)
    sys.path.insert(0,str(basis))
    import noise_read as r
    synth=hashlib.sha256()
    for w in r.base.WORDS:
        pcm=r.base._synthesize(w)
        synth.update(len(pcm).to_bytes(8,"big")+pcm)
    ref=synth.hexdigest()
    e.check(ref=="f2232800b66040cc384e4e866c39957310cea33d5d0b5b1269a0222adda8a12e",
            "different template library")
    inputs,matches,all_cells={},{},{}
    packets=["".join(p) for p in first["packets"]]
    emissions=[e.encode(p) for p in packets]
    for iv,v in enumerate(env["VOICES"]):
        signals=[env["speak"](w,v) for w in env["WORDS"]]
        digests=[e.sha(b) for b in signals]
        matches[v]=sum(x==y for x,y in zip(digests,first["audio"][v]["pcm_sha256"],strict=True))
        inputs[v]={}
        all_cells[v]={}
        for mode in env["MODES"]:
            shifted=[env["transform"](b,mode,iv*len(signals)+j) for j,b in enumerate(signals)]
            inputs[v][mode]=e.sha(b"".join(shifted))
            outputs=[r.attempts(b) for b in shifted]
            cells={}
            for k in r.BRANCHES:
                symbols="".join(s[k] for s in outputs)
                t=e.assess(symbols,len(packets))
                check=e.old_score(symbols,packets,emissions)
                e.check((check["correct"],check["reject"],check["wrong"])==
                        (t["packets_correct"],t["packets_rejected"],0),"code violation")
                cells[k]=t
            all_cells[v][mode]=cells
    report={}
    for k in r.BRANCHES:
        cases=[c[k] for g in all_cells.values() for c in g.values()]
        report[k]={f:sum(y[f] for y in cases) for f in cases[0] if f!="outputs"}
    return dict(exact_original_replay=False,development_only=True,inputs=inputs,
                matched_of_26=matches,template_sha256=ref,cells=all_cells,totals=report,
                targets=36,nontargets=432,numpy=np.__version__,
                ffmpeg=subprocess.check_output(["ffmpeg","-version"],text=True).splitlines()[0])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--basis",type=Path,default=HERE)
    print(json.dumps(alternate(parser.parse_args().basis.resolve()),sort_keys=True,separators=(",",":")))
