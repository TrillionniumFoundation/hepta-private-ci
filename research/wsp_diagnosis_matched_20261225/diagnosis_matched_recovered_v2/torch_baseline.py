"""Only D is trained, common fixed quadratic, fixed sphere after each Adam step."""
import time
import numpy as np
from matched_core import project_sphere,final_radial_check

def projected_adam(stats,rows,R,progress=None,steps=1024):
    import torch
    start=time.process_time();wall=time.perf_counter();N=stats['N'][list(rows)]
    if not R:return np.zeros_like(N),{'actual_updates':0,'zero_radius':True,'CPU_seconds':time.process_time()-start,'wall_seconds':time.perf_counter()-wall}
    assert torch.get_num_threads()==1
    D=torch.nn.Parameter(torch.from_numpy(project_sphere(N,R).copy()))
    G=torch.from_numpy(stats['G'].copy());n=torch.from_numpy(N.copy());C=float(stats['C_exact'])
    assert D.dtype==G.dtype==n.dtype==torch.float64
    optimizer=torch.optim.Adam([D],lr=.01*R,betas=(.9,.999),eps=1e-8,weight_decay=0.,amsgrad=False,foreach=False,fused=False)
    updates=0;trace=[];callback_cpu=0.;callback_wall=0.
    def notify(event):
        nonlocal callback_cpu,callback_wall
        if progress is not None:
            c=time.process_time();w=time.perf_counter();progress(event)
            callback_cpu+=time.process_time()-c;callback_wall+=time.perf_counter()-w
    for step in range(1,steps+1):
        notify({'phase':'adam_update_intent','step':step,'actual_updates_completed':updates})
        optimizer.zero_grad(set_to_none=True)
        loss=.5*(D*(D@G)).sum()-(D*n).sum()+C
        assert bool(torch.isfinite(loss));loss.backward()
        assert G.grad is None and n.grad is None and bool(torch.isfinite(D.grad).all())
        previous=D.detach().numpy().copy();optimizer.step()
        with torch.no_grad():D.copy_(torch.from_numpy(project_sphere(D.detach().numpy(),R,fallback=previous)))
        updates+=1
        if step&(step-1)==0 or step==steps:
            q=D.detach().numpy();trace.append({'step':step,'loss':.5*float((q*(q@stats['G'])).sum())-float((q*N).sum())+C,'norm':float(np.linalg.norm(q))})
        notify({'phase':'adam_update_complete','step':step,'actual_updates_completed':updates})
    return final_radial_check(D.detach().numpy(),R),{'actual_updates':updates,'zero_radius':False,'lr':.01*R,
            'optimizer':'torch.optim.Adam','parameter_domain':'D only; encoder/bias fixed','objective':'same F64 fixed quadratic',
            'trace_not_selectable':trace,'momentum_preserved':True,'CPU_seconds':time.process_time()-start,
            'wall_seconds':time.perf_counter()-wall,'progress_callback_CPU_seconds_included':callback_cpu,
            'progress_callback_wall_seconds_included':callback_wall}
