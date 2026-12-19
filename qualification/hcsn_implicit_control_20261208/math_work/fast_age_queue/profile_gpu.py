"""Synthetic, same-parameter eager forward/backward profile; no speed gate."""
import gc
import hashlib
import json
from pathlib import Path
import statistics
import time
import numpy as np
import torch
import neuron_fast

base=neuron_fast.base
HERE=Path(__file__).resolve().parent


def synchronize(device):
    if device=='cuda':torch.cuda.synchronize()


def measure(cls,spec,device,seed,warmups,repeats):
    gc.collect()
    if device=='cuda':torch.cuda.empty_cache()
    ambient = torch.cuda.memory_allocated() if device=='cuda' else None
    net=cls('qvi',seed=seed,dtype=torch.float32,device=device,
            spacing=spec['spacing'],age_cells=spec['ages'])
    rng=np.random.default_rng(seed+1)
    data=torch.tensor(rng.normal(0,.7,(spec['batch'],spec['steps'],5)),dtype=torch.float32,device=device)
    labels=torch.arange(spec['batch'],device=device)%base.CLASSES
    def training_pass():
        net.zero_grad(set_to_none=True)
        loss=torch.nn.functional.cross_entropy(net(data),labels)
        loss.backward()
        return loss
    for _ in range(warmups):training_pass()
    synchronize(device)
    durations=[];peaks=[]
    for _ in range(repeats):
        net.zero_grad(set_to_none=True)
        if device=='cuda':torch.cuda.reset_peak_memory_stats()
        synchronize(device);start=time.perf_counter()
        loss=training_pass()
        synchronize(device);durations.append(time.perf_counter()-start)
        peaks.append(torch.cuda.max_memory_allocated() if device=='cuda' else None)
    finite=all(p.grad is not None and bool(torch.isfinite(p.grad).all()) for p in net.parameters())
    # Separate untimed pass: logical saved payload can count shared storage
    # repeatedly, so also record actual unique storage bytes.
    saved={'calls':0,'payload_elements':0,'payload_bytes':0}
    unique={}
    def pack(tensor):
        saved['calls']+=1
        saved['payload_elements']+=tensor.numel()
        saved['payload_bytes']+=tensor.numel()*tensor.element_size()
        storage=tensor.untyped_storage()
        key=(str(tensor.device),storage.data_ptr())
        unique[key]=storage.nbytes()
        return tensor
    with torch.autograd.graph.saved_tensors_hooks(pack,lambda tensor:tensor):
        training_pass()
    saved['unique_saved_storage_bytes']=sum(unique.values())
    report={'spec':spec,'implementation':'original' if cls is base.Network else 'fast_age_queue',
            'parameters':net.parameter_count,'forward_backward_wall_seconds':durations,
            'median_forward_backward_seconds':statistics.median(durations),
            'peak_cuda_allocated_bytes':max(peaks) if device=='cuda' else None,
            'ambient_cuda_allocated_bytes':ambient,
            'peak_minus_ambient_cuda_bytes':max(peaks)-ambient if device=='cuda' else None,
            'all_parameter_gradients_finite':finite,'saved_tensor_accounting_untimed':saved,
            'loss':float(loss.detach().cpu())}
    del net,data,labels,loss
    gc.collect()
    if device=='cuda':torch.cuda.empty_cache()
    return report


def profile(device='cuda',protocol=None):
    protocol=protocol or json.loads((HERE/'PROTOCOL.json').read_text())
    settings=protocol['profile']
    cases=[dict(x,batch=settings['batch']) for x in settings['cases']]
    cases.insert(0,settings['samebatch_case'])
    records=[]
    for index,spec in enumerate(cases):
        pair=[]
        for cls in (base.Network,neuron_fast.Network):
            row=measure(cls,spec,device,202612081510+index,
                        settings['warmup_passes'],settings['timed_repeats'])
            records.append(row);pair.append(row)
            print(json.dumps({'profile_completed':row}),flush=True)
        print(json.dumps({'profile_ratio_original_over_fast':pair[0]['median_forward_backward_seconds']/pair[1]['median_forward_backward_seconds'],
                          'spec':spec}),flush=True)
    finite=all(x['all_parameter_gradients_finite'] for x in records)
    result={'status':'MEASURED' if finite else 'FAILED_NUMERICS','scope':'Eager synthetic forward/backward cost; no task training or speed acceptance gate.',
        'device':device,'device_name':torch.cuda.get_device_name(0) if device=='cuda' else 'CPU',
        'torch':torch.__version__,'records':records,
        'source_sha256':{name:hashlib.sha256((HERE/name).read_bytes()).hexdigest()
                        for name in ('profile_gpu.py','neuron_fast.py','PROTOCOL.json')},
        'limits':['Payload bytes count repeated saved references; unique storage and CUDA peak are separate metrics.',
                  'Synthetic profiling is not a model-quality comparison or a measured end-to-end training speedup.',
                  'Original and fast are measured sequentially in the same runtime with the same data and parameters.']}
    output=HERE/'cloud_results';output.mkdir(exist_ok=True)
    path=output/'PROFILE.json'
    if path.exists():raise RuntimeError('Refusing to overwrite '+str(path))
    path.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    if not finite:raise ArithmeticError('A profile case produced nonfinite parameter gradients')
    return result


if __name__=='__main__':
    profile(device='cuda' if torch.cuda.is_available() else 'cpu')
