"""Rerun the direct and BP+ridge arms in fresh interpreters; verify all held scores."""
import argparse
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import time

TIMED = """
import train as t
import numpy as np
import torch
from pathlib import Path
import os
seed=int(os.environ['PAIR_SEED'])
name=os.environ['PAIR_ARM']
x,y,target,truth,_=t.study.read_inputs(t.args.data)
with np.load(t.args.out/str(seed)/'split.npz') as data:
    ids=data['ids']; val=data['validation']
x=x[:,:t.STEPS].contiguous(); target=target[:,:t.STEPS].contiguous()
torch.manual_seed(seed)
model=t.Physical()
if name=='direct':
    model,_=t.direct(model,x[ids],y[ids].numpy(),seed,'direct')
else:
    model,_=t.adam(model,2,x[ids],y[ids].numpy(),seed,ridge=True)
model.eval()
torch.save(model.state_dict(),os.path.join(os.environ['PAIR_TMP'],'model.pt'))
valmetric,_=t.evaluate(model,x[val],y[val])
metric,logits=t.evaluate(model,target,truth)
np.savez_compressed(os.path.join(os.environ['PAIR_TMP'],'pred.npz'), logits=logits, targets=truth.numpy())
with np.load(t.args.out/str(seed)/(name+'.npz')) as saved:
    err=np.max(np.abs(logits-saved['logits']))
if err>1e-5: raise ValueError('Replay differs')
print(t.json.dumps({'accuracy':metric['accuracy'],'nll':metric['nll'],'max_replay_abs_error':float(err)}))
"""


def main():
    import os
    parser=argparse.ArgumentParser()
    for k in ("stage","data","out"):
        parser.add_argument("--"+k,type=Path,required=True)
    args=parser.parse_args()
    cmd=[sys.executable,"-c",TIMED,"--stage",str(args.stage.resolve()),"--data",str(args.data.resolve()),
         "--out",str(args.out.resolve())]
    arms=[(seed,arm) for seed in (71,137,263) for arm in ("direct","bp_ridge")]
    random.Random(1021).shuffle(arms)
    records=[]
    for seed,arm in arms:
        with tempfile.TemporaryDirectory() as tmp:
            env={**os.environ,"PAIR_ARM":arm,"PAIR_SEED":str(seed),"PAIR_TMP":tmp}
            start=time.perf_counter()
            p=subprocess.run(cmd,cwd=Path(__file__).parent,env=env,capture_output=True,text=True,check=True)
            elapsed=time.perf_counter()-start
        row=dict(seed=seed,arm=arm,process_elapsed_s=elapsed,**json.loads(p.stdout))
        records.append(row)
        print(row,flush=True)
        (args.out/"COLD.json").write_text(json.dumps(records,indent=2)+"\n")


if __name__=='__main__':main()
