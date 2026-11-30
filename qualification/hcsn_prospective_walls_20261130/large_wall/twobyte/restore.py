"""Measure actual first prediction in a clean process from each saved immutable native artifact."""
import argparse
from pathlib import Path
import gzip
import hashlib
import io
import json
import os
import subprocess
import sys
import time
ROOT=Path(__file__).resolve().parent
def child(args):
    import torch
    from codec import ordinary
    from study import Model,T
    import numpy as np
    torch.set_num_threads(1);os.sched_setaffinity(0,{max(os.sched_getaffinity(0))})
    sealed=json.loads((ROOT/'training-seal.json').read_text())['selections'][args.n]
    src=ROOT/'working'/args.n/(args.arm+'.pt.gz');encoded=src.read_bytes()
    assert hashlib.sha256(encoded).hexdigest()==sealed['compressed'][args.arm]['sha']
    native=gzip.decompress(encoded)
    assert hashlib.sha256(native).hexdigest()==sealed['models'][args.arm]['sha256']
    tables=ordinary(json.loads((ROOT.parent/'tables.json').read_text()))
    net=Model(args.arm,tables).eval();net.load_state_dict(torch.load(io.BytesIO(native),weights_only=True))
    prompt=b'The quick brown fox.\n'
    assert len(prompt)==T
    with torch.inference_mode():prob=net(torch.tensor([list(prompt)])).log_softmax(-1)
    dt=time.perf_counter()-args.clock
    assert torch.isfinite(prob).all()
    f=ROOT/'working'/args.n/f'{args.arm}.restore.json'
    f.write_text(json.dumps(dict(seedless_prompt_hex=prompt.hex(),arm=args.arm,targets=int(args.n),
                         cold_seconds_until_first_complete_window=dt,weighted_state_sha256=hashlib.sha256(native).hexdigest(),
                         output_sha256=hashlib.sha256(prob.numpy().tobytes()).hexdigest(),top_next_byte=int(prob[0,-1].argmax())),indent=2)+'\n')
def main(args):
    seal=json.loads((ROOT/'training-seal.json').read_text())['selections'];all_={}
    for n in seal:
        for k in ('full','off','ordinary'):
            subprocess.run([sys.executable,str(Path(__file__).resolve()),'child',n,k,'--clock',str(time.perf_counter())],check=True)
            all_[n+'/'+k]=json.loads((ROOT/'working'/n/f'{k}.restore.json').read_text())
    (ROOT/'cold-restore.json').write_text(json.dumps(all_,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('what',choices=('driver','child'));p.add_argument('n',nargs='?');p.add_argument('arm',nargs='?');p.add_argument('--clock',type=float)
    args=p.parse_args();child(args) if args.what=='child' else main(args)
