"""Freeze a same-science implementation successor before any real v3 evaluation."""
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
    old=HERE.parent/'factored_value_v2'
    previous=c.load(old/'PROTOCOL.json')
    raw=c.read(Path('/tmp/wsp-factored-value-input-7b12-v2/FACTORED_INPUT.private.zip'),previous['input_archive'])
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        manifest_raw=archive.read('MANIFEST.json')
        assert c.pin(manifest_raw)==previous['input_manifest']
        declared=json.loads(manifest_raw)['files']
        files={name:archive.read(name) for name in declared}
        assert all(c.pin(files[name])==pin for name,pin in declared.items())
    assert c.read(HERE/'circuit.py')==files['code/circuit.py']
    for name in ('driver.py','rational_kernel.py','fast_compiler.py'):
        files['code/'+name]=c.read(HERE/name)
    result_folder=Path('/tmp/wsp-factored33-collected-7b12-v2/artifacts')
    failure_raw=c.read(result_folder/'RESULT.json',dict(bytes=7293,
        sha256='d4c0c6e07e8f6bc2d8bdc084e0ebe15fd983b721d9d5120d5769442bc0cf5f6a'))
    failure=json.loads(failure_raw)
    assert failure['completed'] is False and failure['counts']['completed_fixed_cases']==2
    references=c.read(result_folder/'REFERENCE_VALUES.private.json',dict(bytes=4209,
        sha256='fa2bef9c0f26262e2069761d4616e2e7451eb31d57e3213885a1a5edda295ab2'))
    files['V2_COMPLETED_REFERENCES.private.json']=references
    for name,body in files.items():
        if name.endswith('.py'):ast.parse(body)
    manifest=dict(schema='hepta-factored-input-closure-v3',files={name:c.pin(body) for name,body in files.items()})
    files['MANIFEST.json']=c.encoded(manifest)
    output=io.BytesIO()
    with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for name,body in sorted(files.items()):
            entry=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
            entry.compress_type=zipfile.ZIP_DEFLATED;entry.external_attr=0o600<<16
            archive.writestr(entry,body)
    folder=Path('/tmp/wsp-factored-value-input-7b12-v3');folder.mkdir(exist_ok=False)
    archive_pin=c.save(folder,'FACTORED_INPUT.private.zip',output.getvalue(),binary=True)
    source_files=['rational_kernel.py','fast_compiler.py','circuit.py','driver.py','qualify_kernel.py',
        'freeze.py','launcher.py.in','CONTRACT.zh.md','MATHEMATICS.zh.md']
    p=dict(previous)
    p.update(schema='hepta-factored-full-horizon-contract-v3',arithmetic_revision=3,
        request_id='wsp25-7b12-factored33-full-horizon-v3',
        input_archive={k:archive_pin[k] for k in ('bytes','sha256')},input_manifest=c.pin(files['MANIFEST.json']),
        input_files=len(files),input_uncompressed_bytes=sum(map(len,files.values())),
        source_files={name:c.pin(c.read(HERE/name)) for name in source_files},
        synthetic_protocol=c.pin(c.read(HERE/'SYNTHETIC_PROTOCOL.json')),
        synthetic_qualification=c.pin(c.read(HERE/'SYNTHETIC_QUALIFICATION.json')),
        original_circuit_qualification=previous['synthetic_qualification'],
        v2_protocol=c.pin(c.read(old/'PROTOCOL.json')),v2_failure_result=c.pin(failure_raw),
        v2_collection_receipt=c.pin(c.read(old/'COLLECT_RESULT.private.json')),
        v2_transfer_receipt=c.pin(c.read(old/'TRANSFER_RECEIPT.json')),
        v2_completed_references=c.pin(references),
        v2_parameter_artifact=failure['parameter_artifact'],
        v2_exact_parameter_stream_sha256=failure['exact_parameter_stream_sha256'],
        integer_kernel=dict(pack_denominator_bits=65536,pack_numerator_bits=131072,
            operation_bits=262208,LRU_vectors=1024),
        kernel_semantics='exact common-denominator integer matvec/dot; original Bayes normalization retained',
        status_at_freeze='new arithmetic synthetic qualification complete; zero v3 real evaluations')
    c.save(HERE,'PROTOCOL.json',p)
    template=c.read(HERE/'launcher.py.in').decode()
    marker='PROTOCOL = None  # REPLACED_PROTOCOL'
    assert template.count(marker)==1 and p['input_files']==20
    source=template.replace(marker,'PROTOCOL = json.loads('+repr(c.encoded(p).decode())+')')
    ast.parse(source)
    source_pin=c.save(HERE,'SOURCE.py',source.encode(),binary=True)
    receipt=dict(schema='hepta-factored-build-v3',source=source_pin,protocol=c.pin(c.read(HERE/'PROTOCOL.json')),
        input=dict(path=str(folder/'FACTORED_INPUT.private.zip'),**archive_pin),
        input_files=len(files),uncompressed_input_bytes=sum(map(len,files.values())),
        real_full_horizon_v3_executions=0,new_Actor_calls=0,new_worlds=0,new_gradients=0,
        inherited_failed_v2_CPU_seconds=failure['CPU_seconds_before_final_results'])
    c.save(HERE,'BUILD_RECEIPT.json',receipt)
    print(c.encoded(receipt).decode())


if __name__=='__main__':main()
