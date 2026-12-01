"""Authenticate whole inputs, five immutable heads and the once-only draw."""
import gzip
import io
from pathlib import Path
import zipfile
import preflight_inputs as I
import cohort_contract as C

pin, parsed, checked, read = I.pin, I.parsed, I.checked, I.read


def archive(raw, manifest_name, work, budget, selected=None, *, legacy=False):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist();manifest=parsed(z.read(manifest_name))
        if legacy:
            if (set(manifest)!={'members','unconfirmed_directories_excluded'}
                    or manifest['unconfirmed_directories_excluded']!=[]):
                raise ValueError('original owned manifest schema')
            entries=manifest['members']
            if any(set(e)!={'path','bytes','sha256'} for e in entries):
                raise ValueError('original manifest fields')
            manifest={e['path']:{k:e[k] for k in ('bytes','sha256')} for e in entries}
            if len(manifest)!=len(entries):raise ValueError('unique original members')
        if (len(names)!=len(set(names)) or set(names)!=set(manifest)|{manifest_name}
                or any(n.startswith('/') or '..' in Path(n).parts for n in names)):
            raise ValueError('complete safe original membership')
        chosen=list(manifest) if selected is None else list(selected)
        result={}
        for name in chosen:
            result[name]=checked(z.read(name),manifest[name])
            work['archive_members_authenticated']=work.get('archive_members_authenticated',0)+1
            work['archive_bytes_authenticated']=work.get('archive_bytes_authenticated',0)+len(result[name])
            budget()
    return result


def authenticate(config,p,work,budget):
    if set(config)!=set(p['input_pins']):raise ValueError('exact frozen whole input set')
    return {n:read(config[n],expected,work,budget) for n,expected in p['input_pins'].items()}


def cohort(raw,p,work,budget):
    members=archive(raw,'COMPLETE_MEMBERS.json',work,budget)
    seal=parsed(checked(members['cohort/COHORT_SEAL.json'],p['cohort_seal']))
    if (seal['fit']!=53 or seal['arms']!=list(C.ARMS) or seal['arms']!=p['arms']
            or seal['status']!='FROZEN_FIVE_HEADS_ONLY_NO_FRESH_AUTHORITY'):
        raise ValueError('five exact fit53 research heads')
    whole=checked(members['cohort/HEADS.f64'],seal['heads'])
    if len(whole)!=7840 or whole!=b''.join(checked(members['cohort/'+a+'.HEAD.f64'],
            seal['arm_records'][a]['head196']) for a in C.ARMS):
        raise ValueError('five whole196 F64 heads in frozen order')
    old=parsed(checked(members['cohort/ORIGINAL_FOUR_SEAL.json'],seal['original_four_seal']))
    if old['arms']!=list(C.ARMS[:4]) or old['status']!='FROZEN_HEADS_ONLY_NO_FRESH_AUTHORITY':
        raise ValueError('unchanged original four-arm seal')
    for a in C.ARMS:
        entry=seal['arm_records'][a]
        checked(members['cohort/'+a+'.MODEL.json.gz'],entry['model_gzip'])
        if a!='FIXED48' and any(entry[k]!=old['arm_records'][a][k]
                for k in ('head196','model_gzip','radius')):
            raise ValueError('old arm bytes or original R0 claim changed')
    fixed=seal['arm_records']['FIXED48']
    if (fixed['head196']!=dict(bytes=1568,sha256=C.FIXED48_HEAD)
            or fixed['model_gzip']!=C.FIXED48_MODEL):
        raise ValueError('sole actually retained B0 candidate')
    checked(members['cohort/FIXED48_PRIOR_SEAL.json'],seal['fixed48_prior_seal'])
    return seal,members


def decode_model(raw):
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f:
        decoded=f.read((1<<20)+1)
    if len(decoded)>1<<20:raise ValueError('bounded complete original checkpoint JSON')
    return parsed(decoded)


def models(seal,members,original,p,dc,work,budget):
    if (original['semantic_sources']!=p['semantic_sources'] or original['state_cap']!=20000
            or original['schedule_fields']!=p['schedule_fields']
            or {k:original['fits']['53']['model'][k] for k in ('bytes','sha256')}
               !=seal['arm_records']['KEEP']['model_gzip']):
        raise ValueError('original parent/source/schedule contract')
    models,heads,pins,radii={},{},{},{}
    for a in C.ARMS:
        models[a]=decode_model(members['cohort/'+a+'.MODEL.json.gz'])
        work['model_decodes']=work.get('model_decodes',0)+1
        heads[a]=dc.head(models[a]);pins[a]=seal['arm_records'][a]['head196']['sha256']
        checked(heads[a].tobytes(),seal['arm_records'][a]['head196'])
        protected=parsed(dc.canonical(models[a]))
        for name in ('w2','b2'):protected['network'][name]=models['KEEP']['network'][name]
        if (dc.canonical(protected)!=dc.canonical(models['KEEP'])
                or heads[a][3].tobytes()!=heads['KEEP'][3].tobytes()):
            raise ValueError('complete nonhead and protected B49 bytes')
        radii[a]=C.radial_contract(heads['KEEP'],heads[a],a,dc)
        if radii[a]!=seal['arm_records'][a]['domain_contract']:
            raise ValueError('frozen radius-domain evidence')
        if a!='FIXED48' and radii[a]['original_radius']!=seal['arm_records'][a]['radius']:
            raise ValueError('unchanged original four R0 evidence')
        work['exact_radius_checks']=work.get('exact_radius_checks',0)+1
        budget()
    return models['KEEP'],heads,pins,radii


def batch(raw,p,work,budget):
    index=p['batch_index']
    if type(index) is not int or not 0<=index<64:raise ValueError('fixed batch index')
    names=['DRAW_SEAL.json','RESULT.json',f'PARTITION_{index:03}.json',f'SEEDS_{index:03}.bin']
    members=archive(raw,'ARTIFACT_MEMBERS.json',work,budget,names)
    seal=parsed(checked(members['DRAW_SEAL.json'],p['draw_seal']));result=parsed(members['RESULT.json'])
    if (seal['schema']!='hepta-fit53-fixed48-five-arm-draw-seal-v1' or seal['worlds']!=2048
            or seal['batches']!=64 or seal['history_count']!=14516 or seal['worlds_per_batch']!=32
            or seal['entropy_calls']!=1 or seal['method_protocol_sha256']!=p['method_protocol_sha256']
            or seal['source_files']!=p['source_files'] or result['status']!='COMPLETE'
            or result['protocol_sha256']!=p['draw_protocol_sha256']):
        raise ValueError('complete same-source draw; independent outer owner admission required')
    entry=seal['partitions'][index]
    partition=parsed(checked(members[f'PARTITION_{index:03}.json'],entry['partition']))
    seeds=checked(members[f'SEEDS_{index:03}.bin'],entry['seeds'])
    if (partition['batch_index']!=index or entry['batch_index']!=index
            or partition['domain']!=('IID' if index%2==0 else 'OOD')):
        raise ValueError('original balanced partition order')
    return seeds,partition
