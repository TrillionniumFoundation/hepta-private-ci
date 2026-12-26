"""Freeze one complete global-eta experiment without running its real oracle."""
import ast
import io
import json
from pathlib import Path
import sys
import zipfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import io_tools as c


def main():
    previous=c.load(HERE.parent/'factored_value_v3/PROTOCOL.json')
    old=c.read(Path('/tmp/wsp-factored-value-input-7b12-v3/FACTORED_INPUT.private.zip'),previous['input_archive'])
    with zipfile.ZipFile(io.BytesIO(old)) as archive:
        manifest_raw=archive.read('MANIFEST.json');assert c.pin(manifest_raw)==previous['input_manifest']
        declared=json.loads(manifest_raw)['files']
        files={name:archive.read(name) for name in declared}
        assert all(c.pin(files[name])==pin for name,pin in declared.items())
    for name in ('scalar_oracle.py','evidence.py','global_driver.py'):
        files['code/'+name]=c.read(HERE/name)
    synthetic=c.load(HERE/'SYNTHETIC_PROTOCOL.json')
    assert c.pin(files['code/scalar_oracle.py'])['sha256']==synthetic['sources']['scalar_oracle.py']
    qualification=c.load(HERE/'SYNTHETIC_QUALIFICATION.json')
    assert qualification['completed'] is True
    io_qualification=c.load(HERE/'SYNTHETIC_IO_QUALIFICATION.json')
    assert io_qualification['completed'] is True
    io_protocol=c.load(HERE/'SYNTHETIC_IO_PROTOCOL.json')
    for name,pin in io_protocol['sources'].items():assert c.pin(c.read(HERE/name))==pin
    ref=c.read(Path('/tmp/wsp-factored33-collected-7b12-v3/artifacts/REFERENCE_VALUES.private.json'),
        dict(bytes=28018,sha256='9efb2efd91379e0669083171a904959502c781f5fb0be47761cda890d7d0918a'))
    files['V3_COMPLETED_REFERENCES.private.json']=ref
    metadata=json.loads(files['INPUT_METADATA.private.json'])
    baseline_source=Path('/tmp/wsp-risk159-7b12-20261225-evaluation-v1/actions/development_000.json.gz')
    baseline_pin=dict(bytes=923,sha256='010112ea21b54cead906595f653d1cc43f6901bfde5208638685bbf475414233')
    baseline=c.load(baseline_source,baseline_pin)
    prepared_source=Path('/tmp/wsp-risk159-7b12-20261225-v1/cases/development_000.json.gz')
    prepared_pin=dict(bytes=3227,sha256='73e99343a00944c37043c00103a8b0a9d0f484662e854fbd5978c85a783ac01a')
    prepared=c.load(prepared_source,prepared_pin)
    assert baseline['name']==prepared['name']=='development_000'
    assert {key:baseline['prepared'][key] for key in prepared_pin}==prepared_pin
    assert {key:prepared['world'][key] for key in ('bytes','sha256')}==metadata['world']
    assert prepared['keys']==json.loads(files['AUGMENTED_KEYS.private.json'])
    actions=baseline['actions']['e6'];assert c.pin(bytes.fromhex(actions['hex']))=={key:actions[key] for key in ('bytes','sha256')}
    assert actions['bytes']==396 and actions['sha256']=='9e252639bb7b7e177b824edca01438c934dc39ceb4082a6a4253c7289fb8dc8b'
    files['E6_BASELINE_ACTIONS.private.json']=c.encoded(dict(actions=actions,
        original_action_archive=baseline_pin,original_prepared_archive=prepared_pin,
        world=metadata['world'],key_list=c.pin(files['AUGMENTED_KEYS.private.json'])))
    for name,body in files.items():
        if name.endswith('.py'):ast.parse(body)
    manifest=dict(schema='hepta-global-eta-input-closure-v1',files={name:c.pin(body) for name,body in files.items()})
    files['MANIFEST.json']=c.encoded(manifest)
    output=io.BytesIO()
    with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for name,body in sorted(files.items()):
            entry=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
            entry.compress_type=zipfile.ZIP_DEFLATED;entry.external_attr=0o600<<16
            archive.writestr(entry,body)
    folder=Path('/tmp/wsp-global-eta-input-7b12-v1');folder.mkdir(exist_ok=False)
    archive_pin=c.save(folder,'GLOBAL_INPUT.private.zip',output.getvalue(),binary=True)
    artifacts=['SUMMARY.json','RESULT.json','CLOSURE_LAYOUT.private.json','POLICIES.private.json']
    artifacts+=['CLOSURE_PART%d.private.bin'%i for i in range(4)]
    artifacts+=['ETA_PART%d.private.bin'%i for i in range(2)]
    artifacts+=['PMF_%s_%s.private.bin'%(law,label) for law in ('learned_exact','archived_independent')
        for label in ('e6','anchor','global','stop')]
    assert len(artifacts)==18
    source_files=('scalar_oracle.py','evidence.py','global_driver.py','freeze.py','launcher.py.in',
        'CONTRACT.zh.md','qualify_oracle.py','qualify_evidence.py','evidence_decode.py')
    protocol=dict(schema='hepta-real-global-eta-contract-v1',
        request_id='wsp25-7b12-global-eta-real-v1',status_at_freeze='zero real scalar-closure or eta-sweep executions',
        anchor_eta='84307385024375687/72057594037927936',gamma='1/4',alpha='19/20',
        hinge_multiplier='5',inclusive_call_cost='1/100',eta_count=276,fees=92,
        control_nodes=396,control_edges=437,root_pmf_atom_bound=54,science_single_world=True,
        policy_labels=['e6','anchor','global','stop'],scientific_artifacts=artifacts,
        input_archive={key:archive_pin[key] for key in ('bytes','sha256')},
        input_manifest=c.pin(files['MANIFEST.json']),input_files=len(files),
        input_uncompressed_bytes=sum(map(len,files.values())),
        baseline_actions=c.pin(files['E6_BASELINE_ACTIONS.private.json']),
        v3_completed_references=c.pin(ref),v3_protocol=c.pin(c.read(HERE.parent/'factored_value_v3/PROTOCOL.json')),
        source_files={name:c.pin(c.read(HERE/name)) for name in source_files},
        synthetic_protocol=c.pin(c.read(HERE/'SYNTHETIC_PROTOCOL.json')),
        synthetic_qualification=c.pin(c.read(HERE/'SYNTHETIC_QUALIFICATION.json')),
        synthetic_IO_protocol=c.pin(c.read(HERE/'SYNTHETIC_IO_PROTOCOL.json')),
        synthetic_IO_qualification=c.pin(c.read(HERE/'SYNTHETIC_IO_QUALIFICATION.json')),
        static_output_preflight=c.pin(c.read(HERE/'STATIC_OUTPUT_PREFLIGHT.json')),
        input_identity=dict(model=metadata['model'],world=metadata['world'],joint_source=metadata['joint_source'],
            prior_source=metadata['deploy_source'],baseline_archive=baseline_pin),
        all_eta_before_selection=True,secondary_law_after_policy_freeze=True,
        physical_compute_price='unknown',optional_resource_price='0',constrained_budget_LP=False,
        CPU_soft=500,CPU_hard=520,wall_alarm=540,address_space_bytes=2*1024**3,
        maximum_science_bytes=26059236,maximum_with_attestations_and_logs=42967524,
        maximum_single_scientific_file_bytes=3426157,collect_maximum_bytes=67108864)
    assert protocol['input_files']==25 and len(output.getvalue())<4*1024**2
    c.save(HERE,'PROTOCOL.json',protocol)
    template=c.read(HERE/'launcher.py.in').decode();marker='PROTOCOL = None  # REPLACED_PROTOCOL'
    assert template.count(marker)==1
    source=template.replace(marker,'PROTOCOL = json.loads('+repr(c.encoded(protocol).decode())+')')
    ast.parse(source);assert len(source.encode())<=262144
    source_pin=c.save(HERE,'SOURCE.py',source.encode(),binary=True)
    receipt=dict(schema='hepta-global-eta-build-v1',source=source_pin,protocol=c.pin(c.read(HERE/'PROTOCOL.json')),
        input=dict(path=str(folder/'GLOBAL_INPUT.private.zip'),**archive_pin),
        input_files=len(files),uncompressed_input_bytes=sum(map(len,files.values())),
        actual_real_closure_compilations=0,actual_real_eta_DPs=0,new_Actor_calls=0,new_worlds=0,new_gradients=0)
    c.save(HERE,'BUILD_RECEIPT.json',receipt)
    print(c.encoded(receipt).decode())


if __name__=='__main__':main()
