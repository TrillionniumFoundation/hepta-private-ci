"""Complete fixed-window RGB metrics and free-running batched predictions."""
import math

import torch


def metrics(predicted,target,capture_ids,captures):
    if predicted.shape!=target.shape or list(target.shape[1:])!=[4,3,32,32]:
        raise ValueError('four predicted and true RGB frames required')
    a,b=predicted.detach().double(),target.detach().double()
    if not torch.isfinite(a).all() or bool((a<0).any()) or bool((a>1).any()):
        raise ValueError('decoder produced invalid RGB range')
    error=a-b;window_mse=error.square().mean(dim=(1,2,3,4));mse=float(window_mse.mean())
    per_capture={name:dict(windows=int((capture_ids==index).sum()),mse=float(window_mse[capture_ids==index].mean()))
        for index,name in enumerate(captures)}
    horizons=[]
    for horizon in range(4):
        value=float(error[:,horizon].square().mean())
        horizons.append(dict(horizon=horizon+1,mse=value,psnr_from_mse_db=-10*math.log10(max(value,1e-30))))
    delta_a,delta_b=a[:,1:]-a[:,:-1],b[:,1:]-b[:,:-1]
    return dict(windows=len(a),frames=len(a)*4,pixels=a.numel(),mse=mse,mae=float(error.abs().mean()),
        psnr_from_global_mse_db=-10*math.log10(max(mse,1e-30)),per_window_p90_mse=float(torch.quantile(window_mse,.9)),
        per_horizon=horizons,per_capture=per_capture,temporal_delta_mse=float((delta_a-delta_b).square().mean()),
        target_temporal_mean_absolute_delta=float(delta_b.abs().mean()),predicted_temporal_mean_absolute_delta=float(delta_a.abs().mean()))


@torch.no_grad()
def predictions(model,context,batch=8):
    predicted=[];states=None
    for start in range(0,len(context),batch):
        output=model(context[start:start+batch])
        predicted.append(output['prediction'])
        if states is None:states=[[] for _ in output['states']]
        for target,value in zip(states,output['states']):target.append(value)
    return torch.cat(predicted),[torch.cat(values) for values in states]


@torch.no_grad()
def from_states(model,states,batch=8):
    return torch.cat([model.rollout([value[start:start+batch] for value in states])['prediction']
        for start in range(0,len(states[0]),batch)])
