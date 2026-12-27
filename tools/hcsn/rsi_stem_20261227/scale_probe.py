"""Materialized target-scale engineering qualification; not trained capability."""
from __future__ import annotations
import argparse, dataclasses, gc, json, pathlib, platform, time
import torch
from config import HCSNConfig, CORE_PRESETS, parameter_manifest
from model import HCSNStem

def sync():
    if torch.cuda.is_available(): torch.cuda.synchronize()

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--output', default='scale_probe.json')
    ap.add_argument('--scales', nargs='+', default=list(CORE_PRESETS))
    ap.add_argument('--dtype', choices=['float32','float16','bfloat16'], default='bfloat16')
    args=ap.parse_args()
    if not torch.cuda.is_available(): raise RuntimeError('An actual accelerator is required')
    torch.set_grad_enabled(False);torch.set_num_threads(4)
    dtype=getattr(torch,args.dtype)
    report={'schema':'hcsn.stem.scale-probe.v1','purpose':'engineering qualification only',
            'torch':torch.__version__,'hip':torch.version.hip,'cuda':torch.version.cuda,
            'device':torch.cuda.get_device_name(0),'dtype':args.dtype,
            'platform':platform.platform(),'rows':[],'training_updates':0}
    for label in args.scales:
        layers,width=CORE_PRESETS[label]
        cfg=HCSNConfig(width=width,layers=layers,input_dim=256,
            heads={'runtime_bridge':{'dim':256,'kind':'mse'}},scan_mode='parallel')
        torch.manual_seed(49878)
        torch.cuda.empty_cache();torch.cuda.reset_peak_memory_stats()
        sync();start=time.perf_counter()
        model=HCSNStem(cfg,device='cuda',dtype=dtype).eval()
        for p in model.parameters():p.requires_grad_(False)
        sync();allocated=time.perf_counter()
        actual=sum(p.numel() for p in model.parameters())
        assert actual==sum(x['parameters'] for x in parameter_manifest(cfg))
        nominal={'0.1B':100_000_000,'0.5B':500_000_000,'1B':1_000_000_000}[label]
        assert .95*nominal <= actual <= 1.05*nominal, 'target-scale count mismatch'
        x=torch.randn(1,8,256,device='cuda',dtype=dtype)*.1
        out=model(x,scan_mode='parallel');sync();forward=time.perf_counter()
        first=model(x[:,:4],scan_mode='sequential')
        last=model(x[:,4:],state=first['state'],scan_mode='sequential')
        streamed=torch.cat((first['hidden'],last['hidden']),dim=1)
        stream_max=float((out['hidden'].float()-streamed.float()).abs().max().item())
        states_ok=all(bool(torch.isfinite(a).all() and torch.isfinite(b).all()) for a,b in out['state'])
        range_ok=all(bool(((a>=-1e-6)&(a<=1+1e-6)).all() and ((b>=-1e-6)&(b<=1+1e-6)).all()) for a,b in out['state'])
        row={'scale':label,'config':dataclasses.asdict(cfg),'parameters':actual,
             'actual_tensor_bytes':sum(p.numel()*p.element_size() for p in model.parameters()),
             'parameter_tensors':len(list(model.parameters())),
             'initialization_seconds':allocated-start,'forward_8_events_seconds':forward-allocated,
             'hidden_finite':bool(torch.isfinite(out['hidden']).all()),'states_finite':states_ok,
             'states_in_unit_interval':range_ok,'state_dtype':str(out['state'][0][0].dtype),
             'streaming_max_abs_difference':stream_max,
             'peak_allocated_bytes':torch.cuda.max_memory_allocated(),
             'peak_reserved_bytes':torch.cuda.max_memory_reserved(),
             'allocated_device':str(next(model.parameters()).device),
             'checkpoint_saved':False,'training_updates':0}
        assert row['hidden_finite'] and states_ok and range_ok
        report['rows'].append(row)
        pathlib.Path(args.output).write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps(row),flush=True)
        del model,x,out,first,last,streamed
        gc.collect();torch.cuda.empty_cache()
    print(json.dumps({'done':True,'output':args.output,'scales':len(report['rows'])}),flush=True)

if __name__=='__main__':main()
