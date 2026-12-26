"""Freeze the full-horizon circuit task from already verified private inputs."""
import ast
import gzip
import io
import json
import sys
import zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import io_tools as c


def main():
    previous=c.load(HERE.parent/'alpha_value_v2/PROTOCOL.json')
    archive_path=Path('/tmp/wsp-alpha-value-input-7b12-v2/ALPHA_INPUT.private.zip')
    raw=c.read(archive_path,previous['input_archive'])
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        manifest=c.pin(archive.read('MANIFEST.json'))
        assert manifest==previous['input_manifest']
        declared=json.loads(archive.read('MANIFEST.json'))['files']
        files={name:archive.read(name) for name in declared}
        assert all(c.pin(files[name])==expected for name,expected in declared.items())
    files['code/alpha_runner.py']=files.pop('code/runner.py')
    files['code/circuit.py']=c.read(HERE/'circuit.py')
    files['code/driver.py']=c.read(HERE/'driver.py')
    metadata=json.loads(files['INPUT_METADATA.private.json'])
    old_case=c.read(Path('/tmp/wsp-risk159-7b12-20261225-v1/cases/development_000.json.gz'),metadata['canonical_fees_source'])
    files['AUGMENTED_KEYS.private.json']=c.encoded(json.loads(gzip.decompress(old_case))['keys'])
    result_folder=Path('/tmp/wsp-alpha33-collected-7b12-v2/artifacts')
    result=c.load(result_folder/'RESULT.json',dict(bytes=7070,sha256='5a8df3ac62a192464d88b9af526fc9f0f3cbfa5a5612660f66bedc4f80ef6c8b'))
    assert result['completed'] is True
    heads=[]
    for root in result['roots']:
        pin={k:root['artifact'][k] for k in ('bytes','sha256')}
        files[root['artifact']['file']]=c.read(result_folder/root['artifact']['file'],pin)
        heads.append(pin)
    for name,body in files.items():
        if name.endswith('.py'):ast.parse(body)
    manifest=dict(schema='hepta-factored-input-closure-v1',files={name:c.pin(body) for name,body in files.items()})
    files['MANIFEST.json']=c.encoded(manifest)
    output=io.BytesIO()
    with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for name,body in sorted(files.items()):
            entry=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
            entry.compress_type=zipfile.ZIP_DEFLATED;entry.external_attr=0o600<<16
            archive.writestr(entry,body)
    folder=Path('/tmp/wsp-factored-value-input-7b12-v2');folder.mkdir(exist_ok=False)
    archive_pin=c.save(folder,'FACTORED_INPUT.private.zip',output.getvalue(),binary=True)
    source_files=['circuit.py','driver.py','qualify.py','qualify_accounting.py','freeze.py','launcher.py.in','CONTRACT.zh.md']
    p=dict(schema='hepta-factored-full-horizon-contract-v2',environment_revision=2,
        request_id='wsp25-7b12-factored33-full-horizon-v2',
        eta=previous['eta'],lambda_hinge='5',gamma='1/4',CVaR_alpha='19/20',cost_per_inclusive_decision='1/100',
        dimensions=33,deadline_tick=6,roots=metadata['roots'],full_depths=[6,5,4],
        belief_indices=[0,32,33,34],fixed_case_count=12,
        all_action_tree_nodes_per_root=[480,204,61],
        scope='same first old world; fixed-eta new factorized architecture; no full177 quality claim',
        reference_law=previous['reference_law'],
        input_archive={k:archive_pin[k] for k in ('bytes','sha256')},input_manifest=c.pin(files['MANIFEST.json']),
        input_files=len(files),input_uncompressed_bytes=sum(map(len,files.values())),
        alpha_reference_protocol=c.pin(c.read(HERE.parent/'alpha_value_v2/PROTOCOL.json')),
        alpha_reference_result=c.pin(c.read(result_folder/'RESULT.json')),alpha_reference_heads=heads,
        model=metadata['model'],world=metadata['world'],canonical_fee_keys=c.pin(files['AUGMENTED_KEYS.private.json']),
        source_files={name:c.pin(c.read(HERE/name)) for name in source_files},
        synthetic_protocol=c.pin(c.read(HERE/'SYNTHETIC_PROTOCOL.json')),
        synthetic_qualification=c.pin(c.read(HERE/'SYNTHETIC_QUALIFICATION.json')),
        accounting_revision=c.pin(c.read(HERE/'ACCOUNTING_REVISION.json')),
        predecessor_unexecuted=c.pin(c.read(HERE.parent/'factored_value_v1/NOT_EXECUTED_RECEIPT.json')),
        static_structure=c.pin(c.read(HERE/'STRUCTURE_PREFLIGHT.json')),
        theory=c.pin(c.read(HERE.parents[1]/'root/value_circuit_v1/MATHEMATICS.zh.md')),
        limits=dict(CPU_soft=500,CPU_hard=520,wall=540,AS=2*1024**3,Fraction_bits=65536,
            control_nodes=512,emission_groups=24,primitive_scalars=58015,factored_query_dispatches=12000,
            per_file=4*1024**2,all_science_artifacts=20*1024**2,official_attestations=131072,
            collect_total=64*1024**2),
        parameter_layout='16byte HPTFCQ48/u32 scalarcount/u32 scale48; little-endian i64 lower/upper per scalar',
        graph_layout='all reachable exact fee/control nodes; groups cover all primitive scalars; no input-selected pruning',
        output_regime='complete artifacts required; partial cases retained but cannot qualify full task',
        no_new_flattened_alpha=True,no_new_worlds=True,no_new_confirm256_or_external512_reads=True,
        no_new_E6_Actor_calls=True,no_training_gradients=True,
        artifacts=['SUMMARY.json','RESULT.json','PROGRAM.private.json','PARAMETERS.q48le','REFERENCE_VALUES.private.json'],
        status_at_freeze='implementation synthetic qualification complete; zero real full-horizon circuit executions')
    c.save(HERE,'PROTOCOL.json',p)
    template=c.read(HERE/'launcher.py.in').decode()
    marker='PROTOCOL = None  # REPLACED_PROTOCOL'
    assert template.count(marker)==1
    source=template.replace(marker,'PROTOCOL = json.loads('+repr(c.encoded(p).decode())+')')
    ast.parse(source)
    source_pin=c.save(HERE,'SOURCE.py',source.encode(),binary=True)
    receipt=dict(schema='hepta-factored-build-v2',source=source_pin,protocol=c.pin(c.read(HERE/'PROTOCOL.json')),
        input=dict(path=str(folder/'FACTORED_INPUT.private.zip'),**archive_pin),
        input_files=len(files),uncompressed_input_bytes=sum(map(len,files.values())),
        real_full_horizon_executions=0,new_Actor_calls=0,new_worlds=0,new_gradients=0)
    c.save(HERE,'BUILD_RECEIPT.json',receipt)
    print(c.encoded(receipt).decode())


if __name__=='__main__':main()
