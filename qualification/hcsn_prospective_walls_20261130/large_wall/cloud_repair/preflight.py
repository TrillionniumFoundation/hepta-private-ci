"""Replay the 32 MiB individual-file limit on a CPU, with real four-arm state bytes."""
from pathlib import Path
import ast
import gc
import hashlib
import io
import json
import os
import resource
import tempfile
import torch

root=Path(__file__).resolve().parent
os.sched_setaffinity(0,{max(os.sched_getaffinity(0))});torch.set_num_threads(1)
text=(root/'cloud_gpu_repaired.py').read_text();code=ast.parse(text)
assert isinstance(code.body[-1],ast.Expr) and code.body[-1].value.func.id=='study'
code.body.pop();scope={'__file__':str(root/'cloud_gpu_repaired.py')};exec(compile(code,'checked-cloud-source','exec'),scope)
lim=32*1024*1024;resource.setrlimit(resource.RLIMIT_FSIZE,(lim,lim))
tables=json.loads((root.parent/'tables.json').read_text());rows={}
with tempfile.TemporaryDirectory(dir=root) as t:
    for arm in scope['ARMS']:
        torch.manual_seed(scope['SEED']);m=scope['Model'](arm,tables)
        x=torch.tensor([[97,32,46,101,63]]);z=m(x);z.square().mean().backward()
        assert all(v.grad is not None and torch.isfinite(v.grad).all() for v in m.parameters())
        if arm=='lif':
            with torch.no_grad():
                y=m.embed(x)+m.pos[:x.shape[1]];firing=[]
                for b in m.blocks:
                    ev=b.spikes(y);assert torch.all((ev==0)|(ev==1));firing.append(float(ev.mean()));y=b.receive(ev)
        else:firing=None
        valid=m(x).detach();y=x.clone();y[:,-2:]+=1;assert float((valid[:,:-2]-m(y).detach()[:,:-2]).abs().max())<1e-5
        p=Path(t,arm+'.pt');w={k:v.half() if v.is_floating_point() else v for k,v in m.state_dict().items()};torch.save(w,p);assert p.stat().st_size<lim
        params=sum(v.numel() for v in m.parameters());del m,w,z,valid;gc.collect()
        q=scope['Model'](arm,tables);q.load_state_dict(torch.load(p,weights_only=True));assert torch.isfinite(q(x)).all()
        rows[arm]=dict(weights=params,fp16_state_bytes=p.stat().st_size,single_file_limit=lim,all_gradients_present=True,binary_firing_rates=firing)
        del q;gc.collect()
report=dict(source=hashlib.sha256(text.encode()).hexdigest(),rows=rows,combined_fp16_bytes=sum(v['fp16_state_bytes'] for v in rows.values()))
assert report['combined_fp16_bytes']>lim;print(json.dumps(report,indent=2))
