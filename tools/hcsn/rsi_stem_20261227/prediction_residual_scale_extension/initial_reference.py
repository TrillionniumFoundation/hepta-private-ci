"""Reconstruct an exact seed-initialized reference, never a fictitious trained arm."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import torch


def build(args):
    sys.path.insert(0,str(Path(args.phase_source).resolve()))
    from common import json_digest,pinned_checkpoint,sha_file,tensor_hash,write_json
    started=time.perf_counter()
    parent,binding=pinned_checkpoint(args.checkpoint,args.checkpoint_sha256)
    source=Path(args.frozen_source).resolve()
    for name,expected in parent['contract']['source_hashes'].items():
        if sha_file(source/name)!=expected:
            raise ValueError('frozen source mismatch: '+name)
    if str(torch.__version__)!=parent['device']['torch_version']:
        raise ValueError('reference reconstruction requires the original PyTorch version')
    if parent['trainer']['steps']!=args.expected_parent_step:
        raise ValueError('wrong selected parent step')
    fields={key:copy.deepcopy(parent[key]) for key in ('config','contract','normalization','initial_hashes')}
    exposure=dict(seed=parent['contract']['seed'],batch_size=parent['contract']['batch_size'],
        terminal_fraction=parent['contract']['terminal_fraction'],steps=int(parent['trainer']['steps']),
        presentations=parent['presentations'],guard_indices=sorted(parent.get('guard_indices',[])))
    parent_cpu_threads=int(parent['device']['cpu_threads'])
    del parent
    comparison,comparison_binding=pinned_checkpoint(args.comparison_checkpoint,args.comparison_sha256)
    for key in ('seed','batch_size','terminal_fraction','dataset_sha256','normalization_digest','dtype','source_hashes'):
        if fields['contract'][key]!=comparison['contract'][key]:
            raise ValueError('scale comparison input/sampler mismatch: '+key)
    comparison_exposure=dict(seed=comparison['contract']['seed'],batch_size=comparison['contract']['batch_size'],
        terminal_fraction=comparison['contract']['terminal_fraction'],steps=int(comparison['trainer']['steps']),
        presentations=comparison['presentations'],guard_indices=sorted(comparison.get('guard_indices',[])))
    if json_digest(exposure)!=json_digest(comparison_exposure):
        raise ValueError('scale comparison parent replay/presentation exposure differs; unmatched validation cohort')
    comparison_edit=copy.deepcopy(comparison['contract']['edit_config'])
    del comparison
    sys.path.insert(0,str(source))
    from config import HCSNConfig
    from model import HCSNStem
    torch.set_num_threads(parent_cpu_threads)
    torch.manual_seed(fields['contract']['seed'])
    model=HCSNStem(HCSNConfig(**fields['config']),device='cpu',dtype=getattr(torch,fields['contract']['dtype']))
    state=model.state_dict()
    actual={name:dict(shape=list(value.shape),dtype=str(value.dtype),elements=value.numel(),sha256=tensor_hash(value))
        for name,value in state.items()}
    expected=fields['initial_hashes']
    if actual!=expected['tensors'] or json_digest(actual)!=expected['model_tensor_sha256']:
        raise ValueError('seed reconstruction differs from the original recorded initialization')
    if json_digest(fields['normalization'])!=fields['contract']['normalization_digest']:
        raise ValueError('normalization changed')
    provenance=dict(schema='hepta.hcsn.stem.exact-initial-reference.v1',parent_checkpoint=binding,
        source_sha256=sha_file(__file__),initial_tensor_sha256=expected['model_tensor_sha256'],
        verified_tensors=len(actual),actual_parameters=sum(row['elements'] for row in actual.values()),
        parent_exposure_signature=json_digest(exposure),parent_steps=args.expected_parent_step,
        reference_training_steps=0,reference_has_no_readout_training=True,
        comparison_parent=comparison_binding,exposure_matches_comparison_parent=True,
        parent_training_edit_config=fields['contract']['edit_config'],comparison_training_edit_config=comparison_edit,
        historical_edit_config_matches_comparison=fields['contract']['edit_config']==comparison_edit,
        semantics='Exact initial parameters with inherited outer-training normalization; not a head-only64 training run',
        torch_version=str(torch.__version__),initialization_cpu_threads=parent_cpu_threads)
    reference=dict(version=provenance['schema'],**fields,model=state,trainer=dict(steps=0),presentations={},
        guard_indices=[],device=dict(torch_version=str(torch.__version__),cpu_threads=parent_cpu_threads),
        reference_provenance=provenance)
    reference['contract']=dict(reference['contract'],version=provenance['schema'],arm='exact_initial_reference')
    output=Path(args.output)
    output.parent.mkdir(parents=True,exist_ok=True)
    if output.exists():
        raise FileExistsError(str(output))
    with open(output,'xb') as stream:
        torch.save(reference,stream)
        stream.flush()
        os.fsync(stream.fileno())
    receipt=dict(**provenance,artifact=dict(path=str(output.resolve()),sha256=sha_file(output),bytes=output.stat().st_size),
        reconstruction_and_verification_seconds=time.perf_counter()-started,
        raw_data_read=False,external_test_used=False,old_campaign_resume_compatible=False)
    write_json(output.with_suffix('.manifest.json'),receipt)
    print(json.dumps(receipt),flush=True)


if __name__=='__main__':
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('checkpoint','checkpoint-sha256','comparison-checkpoint','comparison-sha256','frozen-source','phase-source','output'):
        p.add_argument('--'+key,required=True)
    p.add_argument('--expected-parent-step',type=int,default=64)
    build(p.parse_args())
