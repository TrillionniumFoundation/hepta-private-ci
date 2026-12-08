"""Two synthetic wrapper failures; no cloud, compiler, data decode or fit."""
import argparse
from contextlib import redirect_stdout
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import time
from unittest.mock import patch
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent


def digest(raw):return hashlib.sha256(raw).hexdigest()


def check_case(wrapper,work,kind):
    case=work/kind;case.mkdir()
    fragments=[b'synthetic ',b'four ',b'parts ',b'only\n'];mother=b''.join(fragments)
    specification={'original_bundle_sha256':digest(mother),'original_bundle_bytes':len(mother),
        'original_source_manifest_sha256':'0'*64,'original_training_protocol_sha256':'0'*64,
        'diagnostic_source_manifest_sha256':'0'*64,'diagnostic_protocol_sha256':'0'*64,
        'wrapper_template_sha256':digest((HERE/'seed_runner.py').read_bytes()),
        'execution_protocol_sha256':'0'*64,'overlay_sha256':digest(b'no-overlay-required'),
        'overlay_bytes':0,'seeds_in_order':[271,577,911],
        'original_chunks':[{'name':f'part_{i:02d}.bin','bytes':len(raw),'sha256':digest(raw)} for i,raw in enumerate(fragments)]}
    def mapped_path(value='.',*parts):
        path=Path(value,*parts)
        if path.is_relative_to('/content'):return case/'synthetic_content'/path.relative_to('/content')
        return path
    mapped_path.cwd=lambda:case
    if kind=='missing_cc':
        inputs=mapped_path('/content/hcsn_audio_population_inputs')/digest(mother);inputs.mkdir(parents=True)
        for entry,raw in zip(specification['original_chunks'],fragments):(inputs/entry['name']).write_bytes(raw)
    capture=io.StringIO()
    with patch.object(wrapper,'Path',mapped_path),\
         patch.object(wrapper.shutil,'which',return_value=None) as compiler_probe,\
         patch.object(wrapper.subprocess,'Popen',side_effect=AssertionError('No scientific process permitted.')) as child,\
         redirect_stdout(capture):
        try:wrapper.run_seed(271,specification,'')
        except RuntimeError:pass
        else:raise AssertionError('Preflight failure returned scientific success.')
    artifact=case/'audio_population_head_ridge_seed_271.zip'
    with ZipFile(artifact) as archive:
        assert archive.namelist()==['WRAPPER_RECEIPT.json']
        receipt=json.loads(archive.read('WRAPPER_RECEIPT.json'))
    assert child.call_count==0 and receipt['scientific_child_started'] is False
    assert receipt['scientific_complete'] is False and receipt['preflight_passed'] is False
    assert receipt['compiler_invocations']==0 and receipt['real_calibration_solves']==0
    expected='ORIGINAL_INPUT_PART_UNAVAILABLE' if kind=='missing_part' else 'CC_UNAVAILABLE'
    assert receipt['failure_code']==expected
    assert compiler_probe.call_count==(0 if kind=='missing_part' else 1)
    if kind=='missing_cc':assert receipt['original_bundle_verified'] and len(receipt['verified_original_parts'])==4
    else:assert receipt['missing_original_part']=='part_00.bin'
    stdout=json.loads(capture.getvalue().strip().splitlines()[-1])
    assert stdout['artifact_sha256']==digest(artifact.read_bytes())
    assert stdout['wrapper_parent_cpu_through_packaging']>=0 and stdout['wrapper_wall_through_packaging']>=0
    return {'passed':True,'expected_failure_code':expected,'scientific_processes':child.call_count,
        'actual_compiler_invocations':0,'real_calibration_solves':0,'artifact_bytes':artifact.stat().st_size,
        'artifact_sha256':digest(artifact.read_bytes()),'receipt':receipt,'packaging_clock':{
            key:stdout[key] for key in ('artifact_packaging_wall_seconds','wrapper_parent_cpu_through_packaging','wrapper_wall_through_packaging')}}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--work',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True);a=parser.parse_args()
    if a.output.exists():raise FileExistsError('New wrapper preflight receipt required.')
    a.work.mkdir(parents=True,exist_ok=False);cpu=time.process_time();wall=time.perf_counter()
    spec=importlib.util.spec_from_file_location('head_ridge_wrapper_preflight',HERE/'seed_runner.py')
    wrapper=importlib.util.module_from_spec(spec);spec.loader.exec_module(wrapper)
    record={'scope':'Pure synthetic failure checks for missing original part and compiler; no real original inputs, overlay, native process, fitting or cloud request.',
        'wrapper_sha256':digest((HERE/'seed_runner.py').read_bytes()),'verifier_sha256':digest(Path(__file__).read_bytes()),
        'cases':{kind:check_case(wrapper,a.work,kind) for kind in ('missing_part','missing_cc')},
        'all_checks_passed':True,'cpu':time.process_time()-cpu,'wall':time.perf_counter()-wall}
    a.output.write_text(json.dumps(record,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'all_checks_passed':True,'receipt_sha256':digest(a.output.read_bytes())}))


if __name__=='__main__':main()
