"""Measure only grouping and direct indexing on the exact selected version."""
from pathlib import Path
import torch
import sys
import time
import json
import hashlib
root=Path(sys.argv[1])
sys.path.insert(0,str(root))
import consumer as impl
torch.set_num_threads(2)
source=root.parent/'portable'/'payload'
rows=[]
for state in ['initial','selected']:
    nets=[impl.restore(i,(source/state/('seed%d.npz'%i)).read_bytes())for i in range(3)]
    for k in range(12):
        for use in ([True,False]if k%2==0 else[False,True]):
            start=time.perf_counter_ns()
            begin=time.process_time_ns()
            repeat=128
            for t in range(repeat):
                p=impl.group_models(nets,use)
            duration=time.process_time_ns()-begin
            wall=time.perf_counter_ns()-start
            target=[0,0,0]if use and state=='initial'else[0,1,2]
            if p!=target:
                raise ValueError('grouping')
            rows.append(dict(state=state,pair=k,use=use,index=p,iterations=repeat,wall=wall,cpu=duration))
print(json.dumps(dict(consumer=hashlib.sha256((root/'consumer.py').read_bytes()).hexdigest(),rows=rows),
                 indent=1,sort_keys=True))
