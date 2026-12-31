"""Prepare expected identities from existing JSON only; never opens actual NPZ."""
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
from readonly_binding import Budget,metadata_context,context_wire,canonical_json,strict_json

ROOT=Path(__file__).resolve().parent
WORK=Path('/workspace/scratch/9712401570d1')
TEMP=Path('/dev/shm/pft971240-global-20261231')


def main():
    original=WORK/'interval_verify/original_source'
    construction=WORK/'recovered_private/joint/construction'
    global_source=WORK/'rank2_piecewise_global_v1'
    strict_source=WORK/'rank2_optimized_strict_audit_20261231'
    ledger=ROOT.parent
    paths={
        'original_manifest':construction/'JOINT_SCALE_CANDIDATE_MANIFEST.json',
        'original_seal':construction/'JOINT_SCALE_CONSTRUCTION_SEAL.json',
        'global_manifest':TEMP/'actual_v1/construction/GLOBAL_CANDIDATE_MANIFEST.json',
        'global_seal':TEMP/'actual_v1/construction/GLOBAL_CONSTRUCTION_SEAL.json',
        'input_manifest':original/'GELU_INPUT_MANIFEST.json',
        'original_protocol':original/'JOINT_SCALE_PROTOCOL.json',
        'original_source_manifest':original/'JOINT_SCALE_SOURCE_MANIFEST.json',
        'global_freeze':global_source/'GLOBAL_FREEZE_V1.json',
        'strict_freeze':strict_source/'OPTIMIZED_STRICT_FREEZE_V1.json',
        'strict_protocol':strict_source/'OPTIMIZED_STRICT_PROTOCOL_V1_ZH.md',
        'ledger_freeze':ledger/'ENVELOPE_LEDGER_FREEZE_V1.json',
        'ledger_qualification':ledger/'ENVELOPE_LEDGER_RESULTS_V1.json',
        'ledger_operator':ledger/'ENVELOPE_LEDGER_OPERATOR_V1.json'}
    records={};meta={}
    for key,p in paths.items():
        assert p.suffix in ('.json','.md')
        data=p.read_bytes();records[key]={'path':str(p),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
        if p.suffix=='.json':meta[key]=strict_json(data)
    fixed={'original_manifest':'6616a9e00a3eae306dd9ffbf357574f88650264e69018e0ed488caac68f75733',
           'global_manifest':'d2eaf6aa2b13d90d4059d2f8b394729ae619469a9d51886fbf4c4d3240db276c',
           'input_manifest':'d5100e2448079a733856c23e1a584c63e2b8979d19a3f0f1d186a8ce6aaf1fa4',
           'global_freeze':'c3dc7e2f3fcec8e61c1a37c14bab3b1a90846e2fee50cef81acaf4c9ca4964fa',
           'strict_freeze':'a982c6b42596db81f004e5be633d1ff3f4503be83dfbfadb10f79125ab6d9585',
           'ledger_freeze':'7941b146c07e7b3e1368bd20b0c5209f9eb84abea586833289508ce53b594b26',
           'ledger_qualification':'51faf12ee2baba716600e8c406ae915f8330a496802221b83c7754cf69f2d7b5',
           'ledger_operator':'5b5b4419b30b8dad735a3781e74cf6409ec5ab6cbf55d99def7e980aa1c86ba7'}
    for key,digest in fixed.items():assert records[key]['sha256']==digest,key
    for name,parent,entry in [('analytic_npz',construction,meta['original_manifest']['analytic']),
        ('input_npz',WORK/'recovered_private/joint/input',meta['input_manifest']['private_artifact']),
        ('coefficient_npz',TEMP/'actual_v1/construction',meta['global_manifest']['coefficient_archive'])]:
        records[name]={'path':str(parent/entry.get('name',entry.get('filename'))),
                       'bytes':entry['bytes'],'sha256':entry['sha256']}
    for prefix,base,key in [('original_source',original,'original_source_manifest'),
                           ('global_source',global_source,'global_freeze'),
                           ('strict_source',strict_source,'strict_freeze')]:
        for entry in meta[key]['files']:
            rel=Path(entry['path'])
            assert not rel.is_absolute() and '..' not in rel.parts and rel.suffix!='.npz'
            records[prefix+':'+str(rel)]={'path':str(base/rel),'bytes':entry['bytes'],'sha256':entry['sha256']}
    for name,entry in meta['ledger_freeze']['files'].items():
        assert Path(entry['path']).suffix!='.npz'
        records['ledger_source:'+name]={k:entry[k] for k in ('path','bytes','sha256')}
    assert meta['ledger_qualification']['status']=='passed' and meta['ledger_operator']['status']=='passed'
    profile={'schema':'hepta.affine-ledger.readonly-input-profile.v1','kind':'actual-readonly',
        'dimensions':{'constraints':42,'selected':764,'feature':768},'rows':list(range(4,768)),
        'shards':[[0,11],[11,22],[22,32],[32,42]],'withdraw_shard':1,'budget':asdict(Budget()),
        'records':records,'metadata_keys':['original_manifest','global_manifest','input_manifest','original_protocol','global_freeze'],
        'archive_keys':sorted(meta['original_manifest']['analytic_arrays']),
        'array_records':{k:meta['original_manifest']['analytic_arrays'][k] for k in ('C','D')},
        'actual_npz_opened_during_profile_preparation':0,'expected_npz_files_raw_hashed':3,
        'expected_npz_archives_decoded':1,'expected_arrays_decoded':['C','D'],
        'new_candidates':0,'model_forwards':0,'optimizer_calls':0,'network_distributed_experiments':0}
    context=metadata_context(meta,profile)
    wire=context_wire(context)
    encoded=canonical_json(wire)
    profile['context_value_sha256']=hashlib.sha256(encoded).hexdigest()
    profile['context_file']='CONTEXT_V1.json'
    for name,data in [('CONTEXT_V1.json',encoded+b'\n'),('INPUT_BINDINGS_V1.json',(json.dumps(profile,sort_keys=True,indent=2)+'\n').encode())]:
        with (ROOT/name).open('xb') as out:out.write(data)
        print(name,len(data),hashlib.sha256(data).hexdigest())
    print('expected_binding_keys',len(records),'distinct_paths',len({x['path'] for x in records.values()}))


if __name__=='__main__':main()
