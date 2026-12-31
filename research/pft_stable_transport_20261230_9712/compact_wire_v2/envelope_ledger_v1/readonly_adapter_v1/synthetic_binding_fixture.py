"""Synthetic-only metadata/NPZ fixtures; no paths from the actual input profile."""
from dataclasses import asdict
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from affine_exact import Budget
from ledger_model import Context,context_wire,canonical_json


def digest(data):return hashlib.sha256(data).hexdigest()


def array_record(array):
    return {'shape':list(array.shape),'dtype':str(array.dtype),'sha256':digest(np.ascontiguousarray(array).tobytes())}


def reference_context(meta,profile):
    """Independent declarative identity recipe; does not call metadata_context."""
    r=profile['records'];a=meta['original_manifest']['analytic_arrays'];g=meta['global_manifest']
    layout={k:{'shape':v['shape'],'dtype':v['dtype']} for k,v in g['original_fields'].items()}
    basis={'analytic_archive':r['analytic_npz']['sha256'],'K_and_gauge':{k:a[k] for k in
        ('K','gamma0','gamma1','original_selected_head')},'fixed_coefficient_archive':r['coefficient_npz']['sha256'],
        'fixed_coefficient_arrays':g['coefficient_arrays']}
    mapping={'C':a['C'],'D':a['D'],'equation':'kappa_j >= 6 - C_ij - u*D_ij; kappa_j >= 0',
             'producer_protocol':r['original_protocol']['sha256']}
    ids={'parent_sha256':digest(canonical_json(g['original_fields'])),
         'field_layout_sha256':digest(canonical_json(layout)),'basis_sha256':digest(canonical_json(basis)),
         'constraint_mapping_sha256':digest(canonical_json(mapping)),
         'threshold_sha256':digest(canonical_json({'exact_threshold':['6','1']})),
         'source_version_sha256':digest(canonical_json({k:r[k]['sha256'] for k in
             ('original_source_manifest','global_freeze','ledger_freeze')})),
         'storage_semantics_sha256':digest(canonical_json({'source':r['global_freeze']['sha256'],
             'head_rule':g['head_rule'],'ledger_does_not_construct_weights':True})),
         'strict_audit_sha256':r['strict_freeze']['sha256'],
         'u_semantics_sha256':digest(canonical_json({'domain':[['0','1'],['1','1']],
             'zero_is_envelope_boundary_only':True,'head_reciprocal_at_zero_not_evaluated':True})),
         'coefficient_semantics_sha256':digest(canonical_json({'input':'finite binary64 exact as_integer_ratio',
             'alpha':'Fraction(6)-exact(C)','beta':'-exact(D)','zero_baseline':True}))}
    return context_wire(Context(tuple(sorted(ids.items())),tuple(profile['rows']),(F(0),F(1)),Budget(**profile['budget'])))


def fixture(root):
    root.mkdir(mode=0o700,parents=True,exist_ok=False)
    n,m,d=6,3,7
    C=np.asarray([[5+i/8+j/4 for j in range(m)] for i in range(n)],dtype='<f8')
    D=np.asarray([[(-1)**(i+j)*(i+1)/8 for j in range(m)] for i in range(n)],dtype='<f8')
    arrays={'C':C,'D':D,'K':np.zeros((d,n),dtype='<f8'),'gamma0':np.zeros(n,dtype='<f8'),
            'gamma1':np.ones(n,dtype='<f8')/8,'original_selected_head':np.ones(m,dtype='<f8')/2}
    coefficients={k:np.zeros(d if k not in ('q0','q1','w') else n if k!='w' else m,dtype='<f8')
                  for k in ('a0','a1','v','q0','q1','w')}
    coefficients['w']=arrays['original_selected_head'].copy()
    records={};meta={}
    def add(key,path):
        data=path.read_bytes();records[key]={'path':str(path),'bytes':len(data),'sha256':digest(data)}
        return {'name':path.name,'bytes':len(data),'sha256':digest(data)}
    for key,values in [('analytic_npz',arrays),('input_npz',{'synthetic_parent':np.zeros(1,dtype='<f4')}),('coefficient_npz',coefficients)]:
        p=root/(key+'.npz');np.savez_compressed(p,**values);add(key,p)
    def write(key,value):
        p=root/(key+'.json');p.write_bytes(canonical_json(value)+b'\n');add(key,p);meta[key]=value
    for key in ('original_source_manifest','ledger_freeze','strict_freeze'):write(key,{'synthetic':key})
    write('original_protocol',{'design_activation_floor':6})
    write('input_manifest',{'private_artifact':{'filename':'input_npz.npz',
          'bytes':records['input_npz']['bytes'],'sha256':records['input_npz']['sha256']}})
    rows=list(range(4,4+m))
    original={'schema':'hepta.joint_scale.candidate_manifest.v1','input_sha256':records['input_npz']['sha256'],
              'protocol_sha256':records['original_protocol']['sha256'],
              'source_manifest_sha256':records['original_source_manifest']['sha256'],
              'analytic':{'name':'analytic_npz.npz','bytes':records['analytic_npz']['bytes'],'sha256':records['analytic_npz']['sha256']},
              'analytic_arrays':{k:array_record(v) for k,v in arrays.items()},
              'candidate_arrays':{'selected_rows':array_record(np.asarray(rows,dtype='<i8'))}}
    write('original_manifest',original)
    parent_map={'input':'input_npz','analytic':'analytic_npz','candidate_manifest':'original_manifest',
                'input_manifest':'input_manifest','protocol':'original_protocol','source_manifest':'original_source_manifest'}
    write('global_freeze',{'parent':{k:records[v]['sha256'] for k,v in parent_map.items()}})
    names=('a1','a3','b1','b3','base_b1','base_b3','base_ln_bias','base_ln_weight','base_w1','base_w3')
    original_fields={k:array_record(np.asarray([i],dtype='<f4')) for i,k in enumerate(names)}
    global_manifest={'schema':'hepta.rank2-piecewise.candidate-manifest.v1',
        'freeze_sha256':records['global_freeze']['sha256'],'original_fields':original_fields,
        'parent_id':digest(canonical_json(original_fields)),
        'coefficient_archive':{'name':'coefficient_npz.npz','bytes':records['coefficient_npz']['bytes'],
                               'sha256':records['coefficient_npz']['sha256']},
        'coefficient_arrays':{k:array_record(v) for k,v in coefficients.items()},'head_rule':'synthetic-fixed-storage-rule'}
    write('global_manifest',global_manifest)
    profile={'schema':'hepta.affine-ledger.readonly-input-profile.v1','kind':'synthetic-fixture',
        'dimensions':{'constraints':n,'selected':m,'feature':d},'rows':rows,
        'shards':[[0,2],[2,4],[4,5],[5,6]],'withdraw_shard':1,'budget':asdict(Budget()),
        'records':records,'metadata_keys':['original_manifest','global_manifest','input_manifest','original_protocol','global_freeze'],
        'archive_keys':sorted(arrays),'array_records':{k:array_record(arrays[k]) for k in ('C','D')}}
    expected=reference_context(meta,profile)
    profile['context_value_sha256']=digest(canonical_json(expected))
    assert all(Path(record['path']).is_relative_to(root) for record in records.values())
    return profile,expected,arrays,meta
