"""Verify the complete cloud pair and bind the already frozen evaluation code."""
import hashlib
import io
import json
import sys
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import io_tools as c


def main():
    start = time.process_time()
    package = Path(sys.argv[1]).resolve()
    summary_path = Path(sys.argv[2]).resolve()
    build = c.load(HERE/'cloud_fit_v2/BUILD_RECEIPT.json')
    source_freeze = c.load(HERE/'EVALUATION_SOURCE_FREEZE.json')
    for name,pin in source_freeze['evaluation_sources'].items():
        c.read(HERE/name,pin)
    summary = c.load(summary_path)
    assert summary['completed'] is True and summary['actual_weight_gradient_steps'] == 4096
    assert summary['gradient_steps_bound'] == [4096,4096]
    assert summary['contract'] == build['contract']
    assert summary['source'] == {k:build['source'][k] for k in ('bytes','sha256')}
    raw = c.read(package)
    expected = {'START.json','fit_core.py','GRAM_ACCEPTED.json','EXACT_SPD_PROOF.json',
                'DIRECT_INTENT.json','DIRECT159.f64le','DIRECT_RESULT.json','ADAM_INTENT.json',
                'ADAM159.f64le','ADAM_COMPLETED_COUNTS.json','ADAM_RESULT.json',
                'FITTED_PARAMETERS_FROZEN.json','RESULT.json','MANIFEST.json'}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        assert len(archive.namelist()) == len(expected) and set(archive.namelist()) == expected
        assert all(x.file_size <= 3*1024**2 for x in archive.infolist())
        assert sum(x.file_size for x in archive.infolist()) <= 8*1024**2
        files = {name:archive.read(name) for name in expected}
    manifest = json.loads(files['MANIFEST.json'])
    assert set(manifest) == expected-{'MANIFEST.json'}
    assert all(c.pin(files[name]) == pin for name,pin in manifest.items())
    result = json.loads(files['RESULT.json'])
    assert result == summary
    frozen = json.loads(files['FITTED_PARAMETERS_FROZEN.json'])
    assert frozen['all_parameter_candidates_complete'] is True and frozen['independent_law_consumed'] is False
    assert frozen['protocol'] == build['contract']['scientific_protocol']
    assert frozen['gram'] == build['contract']['gram'] and frozen['fit_source'] == build['contract']['fit_source']
    assert frozen['eta'] == build['contract']['eta']
    assert files['fit_core.py'] == c.read(HERE/'fit_core.py',build['contract']['fit_source'])
    for name,filename in (('direct','DIRECT159.f64le'),('adam','ADAM159.f64le')):
        assert frozen[name]['file'] == filename and frozen[name]['bytes'] == 159*8
        assert c.pin(files[filename]) == {k:frozen[name][k] for k in ('bytes','sha256')}
        assert result[name]['parameters'] == frozen[name]
    out = Path('/tmp/wsp-risk159-fit-collected-7b12-v2')
    out.mkdir(exist_ok=False,parents=True)
    for name,body in files.items():
        c.save(out,name,body,binary=True)
    receipt = dict(schema='hepta-risk159-complete-fit-collection-v1',completed=True,
        package=dict(file=str(package),**c.pin(raw)),summary=dict(file=str(summary_path),**c.pin(c.read(summary_path))),
        all_members_verified=len(files),parameters=frozen,new_weight_updates=0,new_worlds=0,new_model_calls=0,
        provider_result_cpu_seconds=result['CPU_seconds'],CPU_seconds=time.process_time()-start,
        collected_directory=str(out))
    c.save(HERE,'FIT_COLLECTION_RECEIPT.json',receipt)
    c.save(HERE,'EVALUATION_PROTOCOL.json',dict(schema='hepta-risk159-evaluation-binding-v1',
        scientific_protocol=source_freeze['scientific_protocol'],
        evaluation_sources=source_freeze['evaluation_sources'],
        evaluation_source_freeze=c.pin(c.read(HERE/'EVALUATION_SOURCE_FREEZE.json')),
        preparation=c.pin(c.read(HERE/'PREPARATION_RESULT.json')),
        fit_root=str(out),parameters_frozen=c.pin(files['FITTED_PARAMETERS_FROZEN.json']),
        source_cloud_build=c.pin(c.read(HERE/'cloud_fit_v2/BUILD_RECEIPT.json')),
        output='/tmp/wsp-risk159-7b12-20261225-evaluation-v1',
        CPU_soft=240,CPU_hard=260,wall=300,
        actual_independent_law_reads=0,actual_evaluation_head_rows=0,
        no_candidate_selection=True,no_new_worlds=True))
    print(c.encoded({k:receipt[k] for k in ('completed','all_members_verified','CPU_seconds')}).decode())


if __name__ == '__main__':
    main()
