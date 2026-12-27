"""Evaluate preselected immutable campaigns; never trains or chooses a checkpoint."""
import argparse
import gc
import hashlib
import json
import time
from pathlib import Path

import torch
from campaign_data import CampaignData
from checkpoint_runtime import read_checkpoint
from config import HCSNConfig
from model import HCSNStem
from train_stem_campaign import (
    VERSION, atomic_json, baselines, compare_baselines, evaluate_model,
    source_hashes, state_hashes,
)


def evaluate_entry(entry, protocol, data, device):
    start = time.perf_counter()
    checkpoint, digest, size = read_checkpoint(
        entry['checkpoint_path'], entry['checkpoint_sha256'])
    if size != entry['checkpoint_bytes']:
        raise ValueError('checkpoint size differs from frozen selection')
    contract = checkpoint['contract']
    if contract['version'] != VERSION or contract['source_hashes'] != source_hashes():
        raise ValueError('running source differs from training source')
    if contract['source_hashes'] != entry['source_hashes']:
        raise ValueError('source differs from frozen selection')
    if contract['dataset_sha256'] != data.sha256 or contract['normalization_digest'] != data.normalization_digest:
        raise ValueError('data or normalization differs from training')
    if checkpoint['normalization'] != data.normalization or checkpoint['config'] != contract['config']:
        raise ValueError('checkpoint configuration binding differs')
    if checkpoint['trainer']['steps'] != entry['step'] or contract['target_scale'] != entry['target_scale']:
        raise ValueError('selected step or target scale differs')
    torch.manual_seed(contract['seed'])
    model = HCSNStem(HCSNConfig(**contract['config']), device='cpu', dtype=getattr(torch, contract['dtype']))
    if sum(p.numel() for p in model.parameters()) != entry['actual_parameters']:
        raise ValueError('materialized parameter count differs')
    if state_hashes(model.state_dict()) != checkpoint['initial_hashes']:
        raise ValueError('same-seed initialization could not be reconstructed')
    for parameter in model.parameters():
        parameter.requires_grad_(False)
    model.to(device)
    if device.type == 'cuda':
        torch.cuda.reset_peak_memory_stats(device)
    partition = protocol['partition']
    batch = protocol['eval_batch_size']
    reference = baselines(data, partition)
    reference['no_change_initial_model'] = evaluate_model(model, data, partition, batch)
    for tensor in checkpoint['model'].values():
        if not torch.isfinite(tensor.float()).all():
            raise ValueError('nonfinite checkpoint tensor')
    model.load_state_dict(checkpoint['model'], strict=True)
    del checkpoint
    metrics = evaluate_model(model, data, partition, batch)
    result = dict(
        run=entry['run'], scale=entry['scale'], selected_step=entry['step'],
        checkpoint_sha256=digest, checkpoint_bytes=size,
        actual_parameters=entry['actual_parameters'], target_scale=entry['target_scale'],
        metrics=metrics, baselines=reference, beats_baselines=compare_baselines(metrics, reference),
        training_updates=0, dataset_sha256=data.sha256,
        normalization_digest=data.normalization_digest,
        seconds_including_load_hash_and_initialization=time.perf_counter() - start,
        peak_allocated_bytes=int(torch.cuda.max_memory_allocated(device)) if device.type == 'cuda' else None,
    )
    del model
    gc.collect()
    if device.type == 'cuda':
        torch.cuda.empty_cache()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--protocol', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    raw = args.protocol.read_bytes()
    protocol = json.loads(raw)
    if protocol['schema'] != 'hepta.hcsn.frozen-v1-retrospective-evaluation.v1':
        raise ValueError('unsupported evaluation protocol')
    if not protocol['training_stage_closed'] or protocol['further_v1_updates_planned']:
        raise ValueError('training selection must be frozen before evaluation')
    if protocol['partition'] not in ('development', 'test'):
        raise ValueError('unsupported held-out partition')
    torch.set_num_threads(protocol['cpu_threads'])
    device = torch.device(protocol['device'])
    if device.type == 'cuda' and not torch.cuda.is_available():
        raise RuntimeError('required GPU is unavailable')
    data = CampaignData(protocol['dataset_path'])
    if data.sha256 != protocol['dataset_sha256']:
        raise ValueError('dataset differs from frozen protocol')
    result = dict(
        schema='hepta.hcsn.frozen-campaign-evaluation-result.v1', status='running',
        protocol_sha256=hashlib.sha256(raw).hexdigest(), protocol=protocol, rows=[],
        evaluator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        device=dict(torch=str(torch.__version__), name=torch.cuda.get_device_name(device) if device.type == 'cuda' else 'CPU',
                    dtype='checkpoint-bound', state_dtype='float32', eval_batch_size=protocol['eval_batch_size']),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    atomic_json(args.output, result)
    for entry in protocol['runs']:
        print(json.dumps(dict(event='evaluating', run=entry['run'], step=entry['step'])), flush=True)
        row = evaluate_entry(entry, protocol, data, device)
        result['rows'].append(row)
        atomic_json(args.output, result)
        print(json.dumps(dict(event='evaluated', run=entry['run'], heads=row['metrics']['heads'],
                              beats_baselines=row['beats_baselines'])), flush=True)
    result['status'] = 'completed'
    atomic_json(args.output, result)
    print(json.dumps(dict(event='complete', runs=len(result['rows']), output=str(args.output))), flush=True)


if __name__ == '__main__':
    main()
