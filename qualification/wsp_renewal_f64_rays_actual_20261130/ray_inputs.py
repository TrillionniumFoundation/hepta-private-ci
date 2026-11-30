"""Read the completed calibration custody and complete frozen endpoint artifacts.

The expected byte pins belong to the trusted frozen controller. These consistency
checks are not a provider signature or a distributed once-only execution service.
"""
import gzip
import io
from pathlib import Path
import struct
import zipfile

from records import MAGIC, Records, encoded, parsed, sha

FITS = (11, 23, 37, 53, 71)
ARMS = ('KEEP', 'RAW_DIRECT', 'RAW_GD', 'ALIGNED_DIRECT', 'ALIGNED_GD')


def pin(raw):
    return dict(bytes=len(raw), sha256=sha(raw))


def checked(path, expected, cap=32 << 20):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > cap:
        raise ValueError('bounded complete regular input')
    raw = path.read_bytes()
    if pin(raw) != expected:
        raise ValueError('complete frozen input changed')
    return raw


def decode_model(raw):
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
        body = stream.read((32 << 20) + 1)
    if len(body) > 32 << 20:
        raise ValueError('bounded complete JSON')
    return parsed(body)


def original_inputs(root, expected, work, budget):
    root = Path(root)
    original = parsed(checked(root/'ORIGINAL_PROTOCOL.json', expected))
    if original['fit_ids'] != list(FITS) or set(original['fits']) != set(map(str, FITS)):
        raise ValueError('original five-parent identity')
    members, bases = [], {}
    for fit in FITS:
        spec = original['fits'][str(fit)]
        if len(spec['graphs']) != 32 or len({x['world_index'] for x in spec['graphs']}) != 32:
            raise ValueError('complete original32 graph membership')
        members += [spec['model'], spec['hidden']] + [x['graph'] for x in spec['graphs']]
    if len(members) != 170 or len({x['path'] for x in members}) != 170:
        raise ValueError('complete original170 membership')
    for item in members:
        relative = Path(item['path'])
        if relative.is_absolute() or '..' in relative.parts:
            raise ValueError('relative original member')
        budget(); work['original_file_checks_attempted'] = work.get('original_file_checks_attempted', 0)+1
        checked(root/relative, {k:item[k] for k in ('bytes', 'sha256')})
        work['original_file_checks_completed'] = work.get('original_file_checks_completed', 0)+1
    for fit in FITS:
        item = original['fits'][str(fit)]['model']
        bases[fit] = decode_model(checked(root/item['path'], {k:item[k] for k in ('bytes', 'sha256')}))
        work['original_model_decodes_completed'] = work.get('original_model_decodes_completed', 0)+1
    return original, members, bases


def load_calibration(paths, expected, original, bases, selected_fit, np, dc, work, budget):
    names = {'request', 'protocol', 'final', 'process', 'outer_exit', 'result', 'archive', 'readback'}
    if set(paths) != names or set(expected) != names or type(selected_fit) is not int or selected_fit not in FITS:
        raise ValueError('complete prior custody and fixed parent')
    raw = {k:checked(paths[k], expected[k]) for k in sorted(names)}
    obj = {k:parsed(v) for k,v in raw.items() if k != 'archive'}
    final, process, result = (obj[k] for k in ('final', 'process', 'result'))
    if (final['schema'] != 'hepta-single-python-owned-final-v1' or final['terminal'] != 'SUCCEEDED'
            or final['scientific_complete'] is not True or final['readback_error'] is not None
            or final['process'] != process or final['request_sha256'] != expected['request']['sha256']
            or final['protocol_sha256'] != expected['protocol']['sha256']
            or obj['request']['protocol_sha256'] != expected['protocol']['sha256']
            or {k:final['archive'][k] for k in ('bytes','sha256')} != expected['archive']
            or obj['outer_exit']['request_sha256'] != expected['request']['sha256']
            or type(obj['outer_exit']['exit_code']) is not int or obj['outer_exit']['exit_code'] != 0
            or obj['outer_exit']['timeout'] is not False):
        raise ValueError('original complete owner/external exit')
    if (any(process[k] is not True for k in ('child_reaped','all_children_absent_echild','cleanup_certain','scientific_cost_complete'))
            or process['unexpected_descendants'] is not False or process['timed_out'] is not False
            or process['child_signal'] is not None or process['errors']
            or type(process['child_exit_code']) is not int or process['child_exit_code'] != 0
            or not 0 <= final['whole_cpu_seconds'] <= 120 or not 0 <= final['whole_wall_seconds'] <= 150
            or not 0 <= obj['outer_exit']['waited_cpu_seconds'] <= 120
            or not 0 <= obj['outer_exit']['wall_seconds'] <= 150):
        raise ValueError('original cleanup/whole cost')
    if (obj['protocol']['status'] != 'FROZEN_FOR_ONE_LOCAL_STUDY' or result['status'] != 'COMPLETE'
            or result['error'] is not None or result['frame_write_unknown'] is not False
            or obj['readback']['completed'] is not True or obj['readback']['archive'] != expected['archive']
            or obj['readback']['all_CRC_bytes_SHA_and_external_files_equal'] is not True):
        raise ValueError('original scientific completion and independently retained bytes')
    with zipfile.ZipFile(io.BytesIO(raw['archive'])) as archive:
        if len(archive.namelist()) != len(set(archive.namelist())) or len(archive.namelist()) != 13:
            raise ValueError('complete original archive membership')
        manifest = parsed(archive.read('ARTIFACT_MEMBERS.json'))
        if set(archive.namelist()) != set(manifest)|{'ARTIFACT_MEMBERS.json'} or archive.testzip() is not None:
            raise ValueError('original archive CRC')
        payload = {n:archive.read(n) for n in manifest}
    for n,b in payload.items():
        budget()
        if pin(b) != manifest[n]:
            raise ValueError('whole original member bytes')
    if sum(map(len,payload.values())) > 32 << 20 or payload['RESULT.json'] != raw['result']:
        raise ValueError('original archive cap/result bytes')
    if pin(payload['FRAME_INDEX.json']) != result['frame_index']:
        raise ValueError('original complete frame index')
    input_record = parsed(payload['INPUTS.json'])
    if input_record['original_protocol'] != obj['protocol']['original_protocol']:
        raise ValueError('original protocol link')
    index = parsed(payload['FRAME_INDEX.json'])['frames']
    if len(index) != 2445 or len(index) != result['acknowledged_frame_count']:
        raise ValueError('original complete2445 frame index')
    reader = Records.__new__(Records); reader.np = np
    selected, candidate_heads, count = {}, {}, 0
    for fit in FITS:
        family = result['fits'][str(fit)]
        if family['completed'] is not True or set(family['arms']) != set(ARMS):
            raise ValueError('all original25 complete candidate records')
        head = dc.head(bases[fit]); stream = io.BytesIO(payload['FIT_'+str(fit)+'.frames'])
        if stream.read(len(MAGIC)) != MAGIC:
            raise ValueError('original frame stream header')
        seen = set()
        for item in (x for x in index if x['fit'] == fit):
            budget(); count += 1
            if item['path'] != 'FIT_'+str(fit)+'.frames' or stream.tell() != item['offset']:
                raise ValueError('original frame order')
            header = stream.read(40); size = struct.unpack('>Q', header[:8])[0]
            if not 0 < size <= 8 << 20 or size != item['payload_bytes']:
                raise ValueError('original complete frame length')
            body = stream.read(size)
            if sha(body) != header[8:].hex() or sha(body) != item['payload_sha256']:
                raise ValueError('whole original frame identity')
            meta, arrays = reader.decode(body)
            if meta['fit'] != fit or meta['stage'] != item['stage']:
                raise ValueError('original frame stage')
            m = meta['metadata']; key = (meta['stage'],m.get('world_index'),m.get('arm'))
            if key in seen:
                raise ValueError('unique original scientific stage')
            seen.add(key)
            if meta['stage'] == 'SAVED_CANDIDATE':
                arm = m['arm']; model_raw = arrays['model_gzip'].tobytes(); model = decode_model(model_raw)
                candidate = dc.head(model)
                if (candidate.tobytes() != arrays['head'].tobytes() or sha(candidate.tobytes()) != m['head_sha256']
                        or sha(model_raw) != m['model_sha256'] or m['head_sha256'] != family['arms'][arm]['head_sha256']
                        or m['model_sha256'] != family['arms'][arm]['model_sha256'] or candidate[3].tobytes() != head[3].tobytes()
                        or not dc.exact_radius(head,candidate)['within_shared_ball']):
                    raise ValueError('complete saved endpoint/ball/B49 binding')
                model['network']['w2'],model['network']['b2'] = bases[fit]['network']['w2'],bases[fit]['network']['b2']
                if encoded(model) != encoded(bases[fit]):
                    raise ValueError('complete canonical nonhead protection')
                work['prior_saved_models_verified'] = work.get('prior_saved_models_verified',0)+1
                if fit == selected_fit:
                    candidate_heads[arm] = candidate.copy()
            if fit == selected_fit and meta['stage'] in ('KEEP_SCORES','KEEP_POLICY'):
                selected[key] = (m,arrays)
        if stream.read(1):
            raise ValueError('uncommitted original frame tail')
    if count != 2445 or set(candidate_heads) != set(ARMS) or len(selected) != 64:
        raise ValueError('complete source-selected cached baseline and four directions')
    return dict(heads=candidate_heads, baseline=selected, prior_result=result,
                custody=dict(pins=expected, prior_whole_owner_cost={k:final[k] for k in ('whole_cpu_seconds','whole_wall_seconds','unmeasured_tail')},
                             all_archive_members_verified=True, all25_endpoints_verified=True,
                             new_training_or_solver_calls=0, provider_authority_created_here=False))


def worlds(root, original, fit, cached, np, dc, work, budget):
    root = Path(root); spec = original['fits'][str(fit)]
    hidden_raw = checked(root/spec['hidden']['path'], {k:spec['hidden'][k] for k in ('bytes','sha256')})
    with zipfile.ZipFile(io.BytesIO(hidden_raw)) as archive:
        if archive.namelist() != ['H.npy'] or archive.getinfo('H.npy').file_size > 32 << 20 or archive.testzip() is not None:
            raise ValueError('original whole hidden NPZ')
    with np.load(io.BytesIO(hidden_raw),allow_pickle=False) as archive:
        hidden = archive['H']
    if hidden.dtype != np.dtype('<f8') or hidden.ndim != 2 or hidden.shape[1] != 49 or not hidden.flags.c_contiguous or not np.isfinite(hidden).all():
        raise ValueError('actual H49 contiguous binary64 layout')
    answer=[]
    for item in spec['graphs']:
        budget(); graph=decode_model(checked(root/item['graph']['path'],{k:item['graph'][k] for k in ('bytes','sha256')}))
        keys=[dc.canonical(s) for s in graph['states']]
        if graph['keys'] != keys or dc.digest(dc.canonical(keys).encode()) != item['state_order_sha256'] or graph['state_order_sha256'] != item['state_order_sha256']:
            raise ValueError('whole graph and hidden row order')
        lo,hi=item['row_start'],item['row_end']; index=item['world_index']
        if type(lo) is not int or type(hi) is not int or not 0<=lo<hi<=len(hidden) or hi-lo != len(graph['states']):
            raise ValueError('original hidden slice')
        score=cached['baseline'][('KEEP_SCORES',index,None)][1]['scores']
        m,detail=cached['baseline'][('KEEP_POLICY',index,None)]
        if score.shape != (hi-lo,6) or score.dtype != np.dtype('<f8') or not np.isfinite(score).all():
            raise ValueError('complete incumbent scores')
        if np.where(np.asarray(graph['masks'],bool),score,-np.inf).argmax(1).tobytes() != detail['actions'].tobytes():
            raise ValueError('incumbent saved actual argmax')
        answer.append(dict(graph=graph,h=hidden[lo:hi],world_index=index,score=score,detail=detail,report=m['report']))
        work['cached_worlds_loaded'] = work.get('cached_worlds_loaded',0)+1
    return answer
