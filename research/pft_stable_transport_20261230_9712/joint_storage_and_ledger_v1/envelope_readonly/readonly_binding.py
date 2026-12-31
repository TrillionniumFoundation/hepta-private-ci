"""Read-only artifact identity, metadata cross-binding and exact C/D promotion."""
from fractions import Fraction as F
import hashlib
import io
import json
from pathlib import Path
import sys
import numpy as np

LEDGER_ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(LEDGER_ROOT))
from affine_exact import Budget,Line
from ledger_model import Context,canonical_json,context_wire


class BindingError(ValueError):
    pass


def strict_json(data):
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result:raise BindingError('duplicate JSON object key')
            result[key]=value
        return result
    return json.loads(data,object_pairs_hook=unique)


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def scan(records,result,retain=()):
    """One read per distinct pathname per pass; all failures are retained."""
    by_path={}
    for key,record in records.items():
        path=Path(record['path'])
        if not path.is_absolute() or '..' in path.parts:raise BindingError('unsafe pinned path')
        by_path.setdefault(str(path),[]).append(key)
    cache,observed,errors={},{},{}
    result['binding_key_count']=len(records)
    result['distinct_binding_pathnames']=len(by_path)
    result['binding_aliases']={p:keys for p,keys in by_path.items() if len(keys)>1}
    for spelling,keys in sorted(by_path.items()):
        path=Path(spelling)
        result['file_hashes_attempted']=result.get('file_hashes_attempted',0)+1
        if path.suffix=='.npz':result.setdefault('npz_raw_hash_attempts',[]).append(spelling)
        try:
            if path.is_symlink() or not path.is_file():raise BindingError('regular non-symlink file required')
            sizes={records[k]['bytes'] for k in keys};hashes={records[k]['sha256'] for k in keys}
            if len(sizes)!=1 or len(hashes)!=1:raise BindingError('conflicting aliases')
            size=next(iter(sizes))
            if type(size) is not int or not 0<=size<=8*1024**2 or path.stat().st_size!=size:
                raise BindingError('pinned file length mismatch')
            digest=hashlib.sha256();chunks=[];count=0
            capture=bool(set(keys)&set(retain))
            with path.open('rb') as stream:
                while True:
                    chunk=stream.read(65536)
                    if not chunk:break
                    count+=len(chunk)
                    result['instrumented_binding_read_bytes']=result.get('instrumented_binding_read_bytes',0)+len(chunk)
                    if count>size:raise BindingError('file grew during read')
                    digest.update(chunk)
                    if capture:chunks.append(chunk)
            seen=dict(bytes=count,sha256=digest.hexdigest())
            result['file_hashes_completed']=result.get('file_hashes_completed',0)+1
            if path.suffix=='.npz':result.setdefault('npz_raw_hash_completions',[]).append(spelling)
            if count!=size or seen['sha256']!=next(iter(hashes)):raise BindingError('pinned file digest mismatch')
            for key in keys:
                observed[key]=seen
                if capture:cache[key]=b''.join(chunks)
        except Exception as exc:
            for key in keys:
                observed[key]=None
                errors[key]={'type':type(exc).__name__,'message':str(exc)}
    return observed,cache,errors


def array_record(array):
    return {'shape':list(array.shape),'dtype':str(array.dtype),
            'sha256':sha_bytes(np.ascontiguousarray(array).tobytes())}


def metadata_context(meta,profile):
    records=profile['records'];n,m=profile['dimensions']['constraints'],profile['dimensions']['selected']
    original,global_manifest=meta['original_manifest'],meta['global_manifest']
    if original.get('schema')!='hepta.joint_scale.candidate_manifest.v1':raise BindingError('original manifest schema')
    if global_manifest.get('schema')!='hepta.rank2-piecewise.candidate-manifest.v1':raise BindingError('global manifest schema')
    for field,key in [('input_sha256','input_npz'),('protocol_sha256','original_protocol'),('source_manifest_sha256','original_source_manifest')]:
        if original[field]!=records[key]['sha256']:raise BindingError('original manifest '+field+' mismatch')
    if meta['input_manifest']['private_artifact']['sha256']!=records['input_npz']['sha256']:
        raise BindingError('input manifest parent mismatch')
    if meta['input_manifest']['private_artifact']['bytes']!=records['input_npz']['bytes']:
        raise BindingError('input manifest byte mismatch')
    for entry,key in [(original['analytic'],'analytic_npz'),(global_manifest['coefficient_archive'],'coefficient_npz')]:
        if entry['sha256']!=records[key]['sha256'] or entry['bytes']!=records[key]['bytes']:
            raise BindingError('archive provenance mismatch')
    if global_manifest['freeze_sha256']!=records['global_freeze']['sha256']:
        raise BindingError('global source freeze mismatch')
    parent=sha_bytes(canonical_json(global_manifest['original_fields']))
    if parent!=global_manifest['parent_id']:raise BindingError('original ten-field parent identity mismatch')
    expected_fields={'a1','a3','b1','b3','base_b1','base_b3','base_ln_bias','base_ln_weight','base_w1','base_w3'}
    if set(global_manifest['original_fields'])!=expected_fields:raise BindingError('complete parent layout required')
    arrays=original['analytic_arrays']
    for name in ('C','D'):
        if arrays[name]!=profile['array_records'][name] or arrays[name]['shape']!=[n,m] or arrays[name]['dtype']!='float64':
            raise BindingError('C/D array provenance mismatch')
    if sorted(arrays)!=profile['archive_keys']:raise BindingError('original archive key manifest mismatch')
    rows=tuple(profile['rows'])
    selected=original['candidate_arrays']['selected_rows']
    if len(rows)!=m or array_record(np.asarray(rows,dtype='<i8'))!=selected:
        raise BindingError('physical selected-row binding mismatch')
    if global_manifest['coefficient_arrays']['w']!=arrays['original_selected_head']:
        raise BindingError('physical head/basis mismatch')
    if meta['original_protocol']['design_activation_floor']!=6:raise BindingError('fixed threshold changed')
    for key in ('input','analytic','candidate_manifest','input_manifest','protocol','source_manifest'):
        mapping={'input':'input_npz','analytic':'analytic_npz','candidate_manifest':'original_manifest',
                 'input_manifest':'input_manifest','protocol':'original_protocol','source_manifest':'original_source_manifest'}
        if meta['global_freeze']['parent'][key]!=records[mapping[key]]['sha256']:
            raise BindingError('global parent chain mismatch: '+key)
    layout={name:{'shape':rec['shape'],'dtype':rec['dtype']} for name,rec in global_manifest['original_fields'].items()}
    basis={'analytic_archive':records['analytic_npz']['sha256'],
           'K_and_gauge':{k:arrays[k] for k in ('K','gamma0','gamma1','original_selected_head')},
           'fixed_coefficient_archive':records['coefficient_npz']['sha256'],
           'fixed_coefficient_arrays':global_manifest['coefficient_arrays']}
    mapping={'C':arrays['C'],'D':arrays['D'],'equation':'kappa_j >= 6 - C_ij - u*D_ij; kappa_j >= 0',
             'producer_protocol':records['original_protocol']['sha256']}
    identities={
        'parent_sha256':parent,'field_layout_sha256':sha_bytes(canonical_json(layout)),
        'basis_sha256':sha_bytes(canonical_json(basis)),
        'constraint_mapping_sha256':sha_bytes(canonical_json(mapping)),
        'threshold_sha256':sha_bytes(canonical_json({'exact_threshold':['6','1']})),
        'source_version_sha256':sha_bytes(canonical_json({k:records[k]['sha256'] for k in
            ('original_source_manifest','global_freeze','ledger_freeze')})),
        'storage_semantics_sha256':sha_bytes(canonical_json({'source':records['global_freeze']['sha256'],
            'head_rule':global_manifest['head_rule'],'ledger_does_not_construct_weights':True})),
        'strict_audit_sha256':records['strict_freeze']['sha256'],
        'u_semantics_sha256':sha_bytes(canonical_json({'domain':[['0','1'],['1','1']],
            'zero_is_envelope_boundary_only':True,'head_reciprocal_at_zero_not_evaluated':True})),
        'coefficient_semantics_sha256':sha_bytes(canonical_json({'input':'finite binary64 exact as_integer_ratio',
            'alpha':'Fraction(6)-exact(C)','beta':'-exact(D)','zero_baseline':True}))}
    return Context(tuple(sorted(identities.items())),rows,(F(0),F(1)),Budget(**profile['budget']))


def load_cd(blob,profile,result):
    result['npz_decode_attempts']=result.get('npz_decode_attempts',0)+1
    values={}
    with np.load(io.BytesIO(blob),allow_pickle=False) as archive:
        result['npz_open_completed']=result.get('npz_open_completed',0)+1
        if len(archive.files)!=len(set(archive.files)) or sorted(archive.files)!=profile['archive_keys']:
            raise BindingError('archive has unexpected or duplicate members')
        for name in ('C','D'):
            result.setdefault('array_decode_attempts',[]).append(name)
            array=archive[name]
            result.setdefault('array_decode_completions',[]).append(name)
            result['decoded_array_nbytes']=result.get('decoded_array_nbytes',0)+array.nbytes
            expected=profile['array_records'][name]
            if array.dtype!=np.dtype('<f8') or list(array.shape)!=expected['shape'] or not np.isfinite(array).all():
                raise BindingError(name+': dtype, shape or finiteness')
            if array_record(array)!=expected:raise BindingError(name+': exact array identity')
            array=np.array(array,dtype='<f8',copy=True,order='C');array.setflags(write=False)
            values[name]=array
            result.setdefault('array_identity_qualified',[]).append(name)
    result['npz_decode_completions']=result.get('npz_decode_completions',0)+1
    return values


def exact_columns(values,result):
    C,D=values['C'],values['D']
    if C.shape!=D.shape or C.ndim!=2:raise BindingError('C/D shape disagreement')
    columns=[]
    result['exact_line_promotions_attempted']=0;result['exact_line_promotions_completed']=0
    for j in range(C.shape[1]):
        lines=[]
        for i in range(C.shape[0]):
            result['exact_line_promotions_attempted']+=1
            c=F(*float(C[i,j]).as_integer_ratio());d=F(*float(D[i,j]).as_integer_ratio())
            lines.append(Line(F(6)-c,-d))
            result['exact_line_promotions_completed']+=1
        columns.append(tuple(lines))
    result['exact_scalar_promotions_completed']=2*result['exact_line_promotions_completed']
    return tuple(columns)
