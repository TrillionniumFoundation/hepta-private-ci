"""Prepare train/dev-only inputs and collect bounded fixed-backbone GPU chunks."""
import argparse
import json
import os
from pathlib import Path
import sys
import time
import zipfile
import numpy as np
from common import SCHEMA, json_digest, pinned_checkpoint, sha_file, source_hashes, tensor_hash, validate_plan, write_json


def selected_npz_rows(archive, name, indices):
    """Materialize permitted rows only; skip test array regions in the container."""
    with archive.open(name + '.npy') as stream:
        version = np.lib.format.read_magic(stream)
        reader = np.lib.format.read_array_header_1_0 if version == (1, 0) else np.lib.format.read_array_header_2_0
        shape, fortran, dtype = reader(stream)
        if fortran or dtype.hasobject or len(shape) < 1:
            raise ValueError('only C-order fixed-width arrays are accepted')
        indices = np.asarray(indices, np.int64)
        if len(set(indices.tolist())) != len(indices) or np.any(indices < 0) or np.any(indices >= shape[0]):
            raise ValueError('invalid permitted rows')
        row_bytes = int(np.prod(shape[1:])) * dtype.itemsize
        begin = stream.tell()
        result = np.empty((len(indices),) + shape[1:], dtype=dtype)
        order = np.argsort(indices)
        ordered = indices[order]
        position = 0
        while position < len(order):
            end = position + 1
            while end < len(order) and ordered[end] == ordered[end - 1] + 1:
                end += 1
            stream.seek(begin + int(ordered[position]) * row_bytes)
            payload = stream.read((end - position) * row_bytes)
            result[order[position:end]] = np.frombuffer(payload, dtype=dtype).reshape((end - position,) + shape[1:])
            position = end
        return result


def temporal_folds(starts, ends, folds=3):
    order = np.lexsort((starts, ends))
    blocks = np.array_split(order, folds + 1)
    if any(len(block) < 2 for block in blocks):
        raise ValueError('not enough training windows for blocked selection')
    fit_masks, validation_masks, descriptions = [], [], []
    for fold in range(1, len(blocks)):
        validation = blocks[fold]
        prefix = np.concatenate(blocks[:fold])
        cutoff = int(np.min(starts[validation]))
        fit = prefix[ends[prefix] < cutoff]
        if len(fit) < 2:
            raise ValueError('time purge removed the fitting block')
        fm, vm = np.zeros(len(starts), bool), np.zeros(len(starts), bool)
        fm[fit], vm[validation] = True, True
        fit_masks.append(fm)
        validation_masks.append(vm)
        descriptions.append(dict(fold=fold,fit_windows=len(fit),validation_windows=len(validation),
            purged_fit_windows=len(prefix)-len(fit),fit_latest_observation=int(ends[fit].max()),
            validation_earliest_observation=cutoff,validation_latest_observation=int(ends[validation].max())))
    return np.asarray(fit_masks), np.asarray(validation_masks), descriptions


def parent_transition_exposure(times, global_indices, exposed_ids):
    lookup = {int(i): p for p, i in enumerate(global_indices)}
    pairs = {(int(times[lookup[i], t]), int(times[lookup[i], t + 1])) for i in exposed_ids for t in range(times.shape[1]-1)}
    exposed = np.asarray([[(int(row[t]), int(row[t+1])) in pairs for t in range(len(row)-1)] for row in times], bool)
    return exposed, pairs


def prepare(args):
    import torch
    torch.set_num_threads(args.cpu_threads)
    root = Path(args.output)
    root.mkdir(parents=True, exist_ok=True)
    if (root / 'plan.json').exists():
        raise FileExistsError('plan already frozen')
    bases, bindings = {}, {}
    for arm, path, expected in [('all', args.checkpoint, args.checkpoint_sha256),
                                ('initial_body', args.reference, args.reference_sha256)]:
        bases[arm], bindings[arm] = pinned_checkpoint(path, expected, root / 'bases' / (arm + '.pt'))
    base, reference = bases['all'], bases['initial_body']
    for key in ('config', 'normalization', 'initial_hashes'):
        if base[key] != reference[key]:
            raise ValueError('paired backbones disagree on ' + key)
    for key in ('seed', 'dtype', 'dataset_sha256', 'normalization_digest', 'source_hashes'):
        if base['contract'][key] != reference['contract'][key]:
            raise ValueError('paired contract mismatch: ' + key)
    body_names = [name for name in reference['model'] if name.startswith(('blocks.', 'input_projection.'))]
    for name in body_names:
        if tensor_hash(reference['model'][name]) != reference['initial_hashes']['tensors'][name]['sha256']:
            raise ValueError('reference body is not exactly seed initialization: ' + name)
    source = Path(args.frozen_source).resolve()
    for name, expected in base['contract']['source_hashes'].items():
        if sha_file(source / name) != expected:
            raise ValueError('frozen source mismatch: ' + name)
    norm = base['normalization']
    if json_digest(norm) != base['contract']['normalization_digest']:
        raise ValueError('normalization digest mismatch')
    with open(args.dataset, 'rb') as stream:
        import hashlib
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b''):
            digest.update(block)
        dataset_sha = digest.hexdigest()
        if dataset_sha != base['contract']['dataset_sha256']:
            raise ValueError('dataset does not match parent')
        stream.seek(0)
        with np.load(stream, allow_pickle=False) as archive:
            train = archive['train_indices'].astype(np.int64)
            development = archive['development_indices'].astype(np.int64)
        if set(train.tolist()) & set(development.tolist()) or json_digest(train.tolist()) != norm['train_indices_sha256']:
            raise ValueError('invalid or changed partitions')
        ids = np.r_[train, development]
        stream.seek(0)
        with zipfile.ZipFile(stream) as archive:
            arrays = {name: selected_npz_rows(archive, name, ids) for name in
                ('events_raw', 'next_observation_raw', 'next_observation_mask', 'observed_at_ms')}
    raw, future, mask, times = (arrays[name] for name in
        ('events_raw', 'next_observation_raw', 'next_observation_mask', 'observed_at_ms'))
    if raw.shape[1:] != (24, 8) or not mask[:, :-1].all() or mask[:, -1].any():
        raise ValueError('expected 24-event windows with exactly 23 real transition targets')
    if not np.isfinite(raw).all() or not np.array_equal(future[:, :-1], raw[:, 1:, :4]):
        raise ValueError('prediction targets must equal actual next observations')
    if not np.all(np.diff(times, axis=1) > 0) or np.any(raw[:, :-1, 6:] != 0):
        raise ValueError('noncausal timestamps or future action leakage')
    if set(times[:len(train)].reshape(-1).tolist()) & set(times[len(train):].reshape(-1).tolist()):
        raise ValueError('training and external development share physical observation timestamps')
    exposed_ids = set()
    for item in bases.values():
        exposed_ids |= {int(key) for key in item['presentations']} | {int(key) for key in item.get('guard_indices', [])}
    if not exposed_ids <= set(train.tolist()):
        raise ValueError('parent reports non-training supervision')
    exposed, pairs = parent_transition_exposure(times, ids, exposed_ids)
    if exposed[len(train):].any():
        raise ValueError('external development transition appeared in training replay')
    fm, vm, folds = temporal_folds(times[:len(train), 0], times[:len(train), -1], args.folds)
    for fold, description in enumerate(folds):
        description['validation_transition_rows'] = int((vm[fold, :, None] & ~exposed[:len(train)]).sum())
        description['excluded_parent_exposed_transitions'] = int((vm[fold, :, None] & exposed[:len(train)]).sum())
    files = {}
    for partition, take in [('train', slice(0, len(train))), ('development', slice(len(train), len(ids)))]:
        output = root / ('data_' + partition + '.npz')
        if output.exists():
            raise FileExistsError(str(output))
        extra = dict(fold_fit=fm, fold_validation=vm) if partition == 'train' else {}
        np.savez_compressed(output, raw=raw[take], next_raw=future[take, :-1], times=times[take],
            global_indices=ids[take], parent_exposed=exposed[take], **extra)
        files[partition] = dict(path=str(output.resolve()),sha256=sha_file(output),windows=len(ids[take]),
            transition_presentations=len(ids[take])*23,
            unique_timestamp_pairs=len({(int(row[t]),int(row[t+1])) for row in times[take] for t in range(23)}))
    plan = dict(schema=SCHEMA, phase_sources=source_hashes(), bases=bindings, frozen_source=str(source),
        frozen_source_hashes=base['contract']['source_hashes'], dataset_sha256=dataset_sha,
        normalization=norm,normalization_digest=base['contract']['normalization_digest'],config=base['config'],
        body_dtype=base['contract']['dtype'],initial_model_tensor_sha256=base['initial_hashes']['model_tensor_sha256'],
        reference_body_initial_tensors_verified=len(body_names),partitions=files,folds=folds,
        parent_steps={key:int(value['trainer']['steps']) for key,value in bases.items()},
        parent_exposed_windows=len(exposed_ids),parent_exposed_unique_pairs=len(pairs),
        validation_exclusion='Union of both parents training/replay timestamp pairs; indirect shared representation exposure remains.',
        instrument_scope=args.instrument_key,external_test_included=False,retrospective_only=True,
        target='(next_observed_raw[:4] - current_raw[:4]) / parent_train_std[:4]',
        decoder='current_raw[:4] + parent_train_std[:4] * prediction_increment_normalized',
        readout_dtype='float32',raw_current_bypass_unclipped=True,
        selection_scope='conditional readout selection with fixed shared training normalization and fixed parent representations')
    write_json(root / 'plan.json', plan)
    print(json.dumps(dict(event='prepared',plan_sha256=sha_file(root/'plan.json'),partitions=files,
        reference_body_initial_tensors_verified=len(body_names),parent_exposed_unique_pairs=len(pairs))), flush=True)


def collect(args):
    import torch
    torch.set_num_threads(args.cpu_threads)
    root = Path(args.output)
    plan = validate_plan(root)
    binding = plan['bases'][args.arm]
    base, _ = pinned_checkpoint(binding['path'], binding['sha256'])
    source = Path(plan['frozen_source'])
    for name, expected in plan['frozen_source_hashes'].items():
        if sha_file(source / name) != expected:
            raise ValueError('frozen source changed')
    sys.path.insert(0, str(source))
    from config import HCSNConfig
    from model import HCSNStem
    dtype, device = getattr(torch, plan['body_dtype']), torch.device(args.device)
    model = HCSNStem(HCSNConfig(**plan['config']), device='meta', dtype=dtype)
    model.load_state_dict(base['model'], strict=True, assign=True)
    del base
    model.eval().requires_grad_(False).to(device)
    norm = plan['normalization']
    mean, std = np.asarray(norm['feature_mean']), np.asarray(norm['feature_std'])
    started = time.perf_counter()
    all_receipts = []
    for partition in ('train', 'development'):
        data_file = plan['partitions'][partition]
        if sha_file(data_file['path']) != data_file['sha256']:
            raise ValueError('phase input changed')
        with np.load(data_file['path'], allow_pickle=False) as data:
            normalized = np.clip((data['raw'].astype(np.float64)-mean)/std,
                -norm['input_clip_abs'],norm['input_clip_abs']).astype(np.float32)
        folder = root / 'features' / args.arm / partition
        folder.mkdir(parents=True, exist_ok=True)
        for begin in range(0, len(normalized), args.chunk_windows):
            end = min(begin + args.chunk_windows, len(normalized))
            output = folder / ('chunk_' + str(begin).zfill(8) + '.npz')
            receipt_path = output.with_suffix('.json')
            if receipt_path.exists():
                receipt = json.loads(receipt_path.read_text())
                if (receipt['start'],receipt['stop'],receipt['batch_size'],receipt['chunk_windows']) != (begin,end,args.batch_size,args.chunk_windows):
                    raise ValueError('collection resume geometry changed')
                if receipt['parent_checkpoint_sha256'] != binding['sha256'] or sha_file(output) != receipt['sha256']:
                    raise ValueError('existing feature chunk changed')
                all_receipts.append(receipt)
                continue
            if output.exists():
                raise ValueError('uncommitted feature chunk requires inspection: ' + str(output))
            storage_type = np.uint16 if dtype == torch.bfloat16 else np.float32
            features = np.empty((end-begin,23,plan['config']['width']),storage_type)
            original = np.empty((end-begin,23,4),np.float32)
            tick = time.perf_counter()
            with torch.no_grad():
                for offset in range(begin,end,args.batch_size):
                    stop = min(offset+args.batch_size,end)
                    x = torch.as_tensor(normalized[offset:stop],device=device,dtype=dtype)
                    result = model(x)
                    hidden = result['hidden'][:,:-1].detach().cpu().contiguous()
                    features[offset-begin:stop-begin] = (hidden.view(torch.uint16).numpy()
                        if dtype == torch.bfloat16 else hidden.float().numpy())
                    original[offset-begin:stop-begin] = result['heads']['prediction'][:,:-1].float().cpu().numpy()
            feature_key = 'hidden_bfloat16_bits' if dtype == torch.bfloat16 else 'hidden_float32'
            np.savez_compressed(output, **{feature_key:features}, parent_prediction_normalized=original)
            receipt = dict(path=str(output.resolve()),sha256=sha_file(output),bytes=output.stat().st_size,
                start=begin,stop=end,partition=partition,arm=args.arm,parent_checkpoint_sha256=binding['sha256'],
                batch_size=args.batch_size,chunk_windows=args.chunk_windows,seconds=time.perf_counter()-tick,
                hidden_storage=feature_key,scan_mode=model.config.scan_mode,device=str(device),
                device_name=torch.cuda.get_device_name(device) if device.type=='cuda' else 'cpu',
                torch_version=str(torch.__version__),cpu_threads=args.cpu_threads)
            write_json(receipt_path,receipt)
            all_receipts.append(receipt)
            if time.perf_counter()-started >= args.time_budget:
                print(json.dumps(dict(event='bounded_collection_pause',arm=args.arm,partition=partition,
                    completed_through_window=end,seconds=time.perf_counter()-started)),flush=True)
                return
    index = root / ('features_' + args.arm + '.json')
    if not index.exists():
        write_json(index,dict(schema=SCHEMA,plan_sha256=sha_file(root/'plan.json'),arm=args.arm,
            complete=True,chunks=all_receipts,feature_seconds=sum(row['seconds'] for row in all_receipts)))
    print(json.dumps(dict(event='collection_complete',arm=args.arm,index=str(index),
        index_sha256=sha_file(index),chunks=len(all_receipts),feature_seconds=sum(row['seconds'] for row in all_receipts))),flush=True)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    prep = sub.add_parser('prepare')
    for name in ('checkpoint','checkpoint-sha256','reference','reference-sha256','dataset','frozen-source','output'):
        prep.add_argument('--'+name, required=True)
    prep.add_argument('--instrument-key', required=True)
    prep.add_argument('--folds',type=int,default=3)
    prep.add_argument('--cpu-threads',type=int,default=2)
    coll = sub.add_parser('collect')
    coll.add_argument('--output',required=True)
    coll.add_argument('--arm',choices=('all','initial_body'),required=True)
    coll.add_argument('--device',default='cuda')
    coll.add_argument('--batch-size',type=int,default=8)
    coll.add_argument('--chunk-windows',type=int,default=256)
    coll.add_argument('--time-budget',type=float,default=200.)
    coll.add_argument('--cpu-threads',type=int,default=2)
    args = parser.parse_args()
    if args.cpu_threads < 1 or (args.command=='collect' and (min(args.batch_size,args.chunk_windows)<1 or not 0<args.time_budget<=240)):
        parser.error('invalid bounded collection configuration')
    return {'prepare':prepare,'collect':collect}[args.command](args)


if __name__ == '__main__':
    main()
