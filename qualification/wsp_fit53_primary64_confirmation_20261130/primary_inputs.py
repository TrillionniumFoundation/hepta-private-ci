"""Whole original bytes and a frozen draw, without provider or result authority."""
import gzip
import io
import json
from pathlib import Path
import zipfile
import preflight_inputs as I

pin, parsed, checked, read = I.pin, I.parsed, I.checked, I.read


def archive(raw, manifest_name, work, budget, selected=None, *, legacy=False):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        manifest = parsed(z.read(manifest_name))
        if legacy:
            if (set(manifest) != {'members','unconfirmed_directories_excluded'}
                    or manifest['unconfirmed_directories_excluded'] != []):
                raise ValueError('original owned prior manifest schema')
            entries = manifest['members']
            if any(set(e) != {'path','bytes','sha256'} for e in entries):
                raise ValueError('original owned prior member fields')
            manifest = {e['path']:{k:e[k] for k in ('bytes','sha256')} for e in entries}
            if len(manifest) != len(entries): raise ValueError('unique original member paths')
        if (len(names) != len(set(names)) or set(names) != set(manifest) | {manifest_name}
                or any(n.startswith('/') or '..' in Path(n).parts for n in names)):
            raise ValueError('complete original archive membership')
        chosen = list(manifest) if selected is None else list(selected)
        result = {}
        for name in chosen:
            result[name] = checked(z.read(name), manifest[name])
            work['archive_members_authenticated'] = work.get('archive_members_authenticated', 0) + 1
            work['archive_bytes_authenticated'] = work.get('archive_bytes_authenticated', 0) + len(result[name])
            budget()
    return result


def authenticate(config, p, work, budget):
    if set(config) != set(p['input_pins']):
        raise ValueError('exact frozen whole-input set')
    return {n: read(config[n], expected, work, budget) for n, expected in p['input_pins'].items()}


def cohort(raw, p, work, budget):
    members = archive(raw, 'COMPLETE_MEMBERS.json', work, budget)
    seal = parsed(checked(members['cohort/COHORT_SEAL.json'], p['cohort_seal']))
    if (seal['fit'] != 53 or seal['arms'] != p['arms']
            or seal['status'] != 'FROZEN_HEADS_ONLY_NO_FRESH_AUTHORITY'):
        raise ValueError('four fixed fit53 heads')
    whole = checked(members['cohort/HEADS.f64'], seal['heads'])
    if whole != b''.join(checked(members['cohort/'+a+'.HEAD.f64'], seal['arm_records'][a]['head196']) for a in p['arms']):
        raise ValueError('four whole heads in frozen order')
    for a in p['arms']:
        checked(members['cohort/'+a+'.MODEL.json.gz'], seal['arm_records'][a]['model_gzip'])
    return seal, members


def models(seal, members, original, p, dc, work, budget):
    if (original['semantic_sources'] != p['semantic_sources'] or original['state_cap'] != 20000
            or original['schedule_fields'] != p['schedule_fields']
            or {k: original['fits']['53']['model'][k] for k in ('bytes','sha256')}
               != seal['arm_records']['KEEP']['model_gzip']):
        raise ValueError('original model/source/schedule contract')
    models, heads, pins, radii = {}, {}, {}, {}
    for a in p['arms']:
        models[a] = parsed(gzip.decompress(members['cohort/'+a+'.MODEL.json.gz']))
        work['model_decodes'] = work.get('model_decodes', 0) + 1
        heads[a] = dc.head(models[a]); pins[a] = seal['arm_records'][a]['head196']['sha256']
        checked(heads[a].tobytes(), seal['arm_records'][a]['head196'])
        protected = parsed(dc.canonical(models[a]))
        for name in ('w2','b2'): protected['network'][name] = models['KEEP']['network'][name]
        if (dc.canonical(protected) != dc.canonical(models['KEEP'])
                or heads[a][3].tobytes() != heads['KEEP'][3].tobytes()):
            raise ValueError('all nonhead fields and Belief49 remain original')
        radii[a] = dc.exact_radius(heads['KEEP'], heads[a])
        work['exact_radius_checks'] = work.get('exact_radius_checks', 0) + 1
        if radii[a] != seal['arm_records'][a]['radius'] or not radii[a]['within_shared_ball']:
            raise ValueError('original exact common147 ball')
        budget()
    return models['KEEP'], heads, pins, radii


def batch(raw, p, work, budget):
    index = p['batch_index']
    if type(index) is not int or not 0 <= index < 128:
        raise ValueError('predeclared global batch index')
    names = ['DRAW_SEAL.json', 'RESULT.json', f'PARTITION_{index:03}.json', f'SEEDS_{index:03}.bin']
    members = archive(raw, 'ARTIFACT_MEMBERS.json', work, budget, names)
    seal = parsed(checked(members['DRAW_SEAL.json'], p['draw_seal']))
    original_result = parsed(members['RESULT.json'])
    if (seal['schema'] != 'hepta-fit53-primary64-draw-seal-v1' or seal['worlds'] != 8192
            or seal['batches'] != 128 or seal['history_count'] != 6324
            or seal['entropy_calls'] != 1 or seal['method_protocol_sha256'] != p['method_protocol_sha256']
            or seal['source_files'] != p['source_files'] or original_result['status'] != 'COMPLETE'
            or original_result['protocol_sha256'] != p['draw_protocol_sha256']):
        raise ValueError('complete same-source once-only draw; outer owner remains required')
    entry = seal['partitions'][index]
    partition = parsed(checked(members[f'PARTITION_{index:03}.json'], entry['partition']))
    seeds = checked(members[f'SEEDS_{index:03}.bin'], entry['seeds'])
    if partition['batch_index'] != index or entry['batch_index'] != index:
        raise ValueError('original partition order')
    return seeds, partition
