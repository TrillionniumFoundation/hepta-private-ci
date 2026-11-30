"""Authenticate the complete prior factorial; never reconstruct its head outputs."""
import io
import json
from pathlib import Path
import zipfile
import numpy as np

ARMS = ('KEEP', 'FULL', 'SIGN', 'CONF')
DETAIL = ('actions', 'values', 'occupancy', 'raw_gap', 'scores')


def open_prior(root, protocol, helpers, work, budget):
    records = {}
    for name, pin in protocol['prior']['files'].items():
        budget(); records[name] = helpers.checked(root, dict(path=name, **pin))
        work['prior_complete_files_read'] = work.get('prior_complete_files_read', 0) + 1
        work['prior_complete_bytes_read'] = work.get('prior_complete_bytes_read', 0) + len(records[name])
    final = json.loads(records['owner/OWNED_FINAL.json'])
    process = json.loads(records['owner/PROCESS_RESULT.json'])
    terminal = json.loads(records['EXEC_COMPLETE.tool.json'])
    request = json.loads(records['REQUEST.json'])
    if (terminal.get('exit_code') != 0 or json.loads(terminal['output']) != final
            or final['process'] != process or final['terminal'] != 'SUCCEEDED'
            or final['scientific_complete'] is not True or final['readback_error'] is not None
            or final['request_sha256'] != helpers.sha(records['REQUEST.json'])
            or final['protocol_sha256'] != protocol['prior']['protocol_sha256']
            or request['protocol_sha256'] != final['protocol_sha256']
            or not all(process[k] is True for k in ('child_reaped', 'all_children_absent_echild',
                'scientific_cost_complete', 'cleanup_certain'))
            or process['unexpected_descendants'] or process['timed_out'] or process['errors']
            or process['child_exit_code'] != 0 or process['child_signal'] is not None
            or not 0 <= final['whole_cpu_seconds'] <= 120 or not 0 <= final['whole_wall_seconds'] <= 150):
        raise ValueError('original complete owner and external exit evidence required')
    raw = records['owner/RESULTS.zip']; pin = protocol['prior']['files']['owner/RESULTS.zip']
    if final['archive'] != dict(pin, members=326):
        raise ValueError('owner archive identity')
    archive = zipfile.ZipFile(io.BytesIO(raw))
    try:
        names = archive.namelist()
        if len(names) != 326 or len(set(names)) != len(names) or archive.testzip() is not None:
            raise ValueError('complete prior ZIP membership and CRC')
        manifest = json.loads(archive.read('ARTIFACT_MEMBERS.json'))
        if set(names) != set(manifest) | {'ARTIFACT_MEMBERS.json'} or sum(v['bytes'] for v in manifest.values()) > 32 << 20:
            raise ValueError('complete prior manifest bounded closure')
        for name, item in manifest.items():
            budget(); body = archive.read(name)
            if len(body) != item['bytes'] or helpers.sha(body) != item['sha256']:
                raise ValueError('prior ZIP member changed')
        whole = archive.read('RESULT.json')
        if dict(bytes=len(whole), sha256=helpers.sha(whole)) != protocol['prior']['result']:
            raise ValueError('prior complete RESULT pin')
        result = json.loads(whole)
        if result['status'] != 'COMPLETE' or set(result['fits']) != set(map(str, helpers.FITS)):
            raise ValueError('prior complete fixed five fits')
        work['prior_archive_members_verified'] = len(names)
        return archive, result
    except BaseException:
        archive.close(); raise


def world(archive, prior, fit, ordinal, item, model_pin, head, hidden, graph, helpers, work):
    record = prior['fits'][str(fit)][ordinal]
    if len(prior['fits'][str(fit)]) != 32:
        raise ValueError('complete prior32')
    expected = dict(fit=fit, ordinal=ordinal, world_index=item['world_index'],
        graph_sha256=item['graph']['sha256'], hidden_slice_sha256=helpers.sha(hidden.tobytes()),
        model_sha256=model_pin['sha256'], head_sha256=helpers.sha(head.tobytes()))
    if any(record.get(k) != v for k, v in expected.items()) or not record['whole_world_complete']:
        raise ValueError('prior model/graph/H/order identity differs')
    public = json.loads(archive.read(f'{fit}_{ordinal}/WORLD.json'))
    if public['result'] != record or public['completed_arms'] != list(ARMS) or public['reports'] != record['reports']:
        raise ValueError('prior original world/report linkage')
    wanted = {'belief', 'logits', 'posterior'} | {a + '/' + k for a in ARMS for k in DETAIL}
    arrays = {}
    with np.load(io.BytesIO(archive.read(f'{fit}_{ordinal}/ARRAYS.npz')), allow_pickle=False) as z:
        if set(z.files) != wanted or set(public['arrays']) != wanted:
            raise ValueError('complete original23 array keys')
        for name in z.files:
            value = z[name]; pin = public['arrays'][name]
            if (dict(shape=list(value.shape), dtype=str(value.dtype), sha256=helpers.sha(value.tobytes())) != pin
                    or value.dtype.hasobject or not np.isfinite(value).all()):
                raise ValueError('complete prior array identity')
            arrays[name] = value
    n = len(graph['states']); keep = {k: arrays['KEEP/' + k] for k in DETAIL}
    for name, value in keep.items():
        dtype = np.dtype('<i8') if name == 'actions' else np.dtype('<f8')
        if value.dtype != dtype or value.shape != ((n, 6) if name == 'scores' else (n,)):
            raise ValueError('original KEEP exact shapes/dtypes')
    masks = np.asarray(graph['masks'], dtype=bool)
    if (not np.array_equal(np.where(masks, keep['scores'], -np.inf).argmax(1), keep['actions'])
            or helpers.sha(keep['actions'].tobytes()) != public['reports']['KEEP']['action_sha256']
            or helpers.sha(keep['occupancy'].tobytes()) != public['reports']['KEEP']['occupancy_sha256']
            or arrays['posterior'].tobytes() != np.asarray(graph['posterior'], dtype='<f8').tobytes()
            or arrays['FULL/scores'][:, 4:].tobytes() != np.asarray(graph['terminal'], dtype='<f8')[:, 4:].tobytes()
            or np.any(keep['occupancy'] < 0)
            or float(keep['values'][graph['initial']]).hex() != float(public['reports']['KEEP']['utility']).hex()):
        raise ValueError('prior actual actions/posterior/utility words')
    # The old complete archive already contains exact graph validation. No new DP.
    if record['certificate']['full_terminal_winner_matches_graph_everywhere'] is not True:
        raise ValueError('prior certificate contradiction')
    work['prior_worlds_authenticated'] = work.get('prior_worlds_authenticated', 0) + 1
    work['prior_arrays_authenticated'] = work.get('prior_arrays_authenticated', 0) + len(arrays)
    return dict(detail=keep, report=public['reports']['KEEP'], identity=expected)
