"""One saved training feature block plus measured Linux/ROCm resource profile."""
import argparse
import json
from pathlib import Path
import resource
import sys
import time
from types import SimpleNamespace
import torch


def run(args):
    sys.path.insert(0,str(Path(args.phase_source).resolve()))
    from common import sha_file,validate_plan,write_json
    from collect import collect
    root=Path(args.output)
    plan=validate_plan(root)
    target=root/('pilot_'+args.arm+'.json')
    if target.exists():
        raise FileExistsError('pilot already recorded; resume normal bounded collection')
    folder=root/'features'/args.arm/'train'
    before={str(path) for path in folder.glob('*.json')}
    torch.set_num_threads(2)
    if not torch.cuda.is_available():
        raise RuntimeError('ROCm GPU required')
    torch.cuda.reset_peak_memory_stats()
    free_before,total=torch.cuda.mem_get_info()
    start=time.perf_counter()
    collect(SimpleNamespace(output=args.output,arm=args.arm,device='cuda',batch_size=8,
        chunk_windows=64,time_budget=1.,cpu_threads=2))
    torch.cuda.synchronize()
    receipts=[json.loads(path.read_text()) for path in folder.glob('*.json') if str(path) not in before]
    windows=sum(item['stop']-item['start'] for item in receipts)
    seconds=sum(item['seconds'] for item in receipts)
    if windows<64 or not receipts or any(item['partition']!='train' for item in receipts):
        raise AssertionError('pilot did not save a complete actual training chunk')
    report=dict(schema='hepta.hcsn.residual-scale-pilot.v1',arm=args.arm,
        parent_checkpoint=plan['bases'][args.arm],plan_sha256=sha_file(root/'plan.json'),
        wrapper_source_sha256=sha_file(__file__),new_training_windows=windows,new_training_transitions=windows*23,
        new_chunk_receipts=receipts,feature_and_storage_seconds=seconds,
        initialization_and_collection_wall_seconds=time.perf_counter()-start,
        peak_torch_gpu_allocated_bytes=int(torch.cuda.max_memory_allocated()),
        peak_torch_gpu_reserved_bytes=int(torch.cuda.max_memory_reserved()),
        linux_peak_process_rss_bytes=int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)*1024,
        gpu_free_before_bytes=free_before,gpu_total_bytes=total,
        extrapolated_single_arm_feature_seconds=seconds/windows*sum(v['windows'] for v in plan['partitions'].values()),
        extrapolation_is_not_completion_measurement=True,external_development_targets_used=False,external_test_used=False)
    write_json(target,report)
    print(json.dumps(report),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--phase-source',required=True)
    p.add_argument('--output',required=True)
    p.add_argument('--arm',choices=('all','initial_body'),default='all')
    run(p.parse_args())
