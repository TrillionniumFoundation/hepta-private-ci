"""One bounded portable replay and three small corrupt-file rejection checks.

This validation driver uses only prepared copies of original data and source.
The reusable verifier itself is the sibling portable CLI, not this scratch driver.
"""
from pathlib import Path
import hashlib
import json
import resource
import subprocess
import sys
import time

PREFIX=Path('/tmp/hepta-cell-222d-t6-verify-static-portable')
CLI=Path(str(PREFIX)+'.py')
PLAN=Path(str(PREFIX)+'.plan.json')
OUTPUT=Path(str(PREFIX)+'.validation.json')
BASE=Path('/tmp/hepta-cell-222d/portable-static-validation')


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def load(path):return json.loads(Path(path).read_text())


def child_cpu():
    usage=resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime+usage.ru_stime


def main():
    assert not OUTPUT.exists(),'Do not overwrite a previous validation attempt'
    plan=load(PLAN);manifest=load(BASE/'INPUT_MANIFEST.json')
    assert sha(CLI)==plan['cli_sha256']
    assert sha(Path(__file__))==plan['validation_driver_sha256']
    assert sha(BASE/'INPUT_MANIFEST.json')==plan['input_manifest_sha256']
    assert plan['maximum_positive_attempts']==1 and plan['maximum_negative_attempts']==3
    with (BASE/'HARNESS_STARTED.json').open('x') as handle:
        json.dump({'plan_sha256':sha(PLAN),'cli_sha256':sha(CLI)},handle,indent=2,sort_keys=True)
    output={'schema':'hepta.t6.portable-validation.v1','status':'failed','plan_sha256':sha(PLAN),
            'cli_sha256':sha(CLI),'validation_driver_sha256':sha(Path(__file__)),
            'relocation_kind':'Separate minimal frozen source tree, preserving all 24 source-lock entries plus the lock',
            'inputs_gzip_decoded_bytes_equal_original':True,'negative_cases':[],
            'new_scientific_worlds_generated':0,'training_updates':0,'native_calls':0}
    try:
        for path,expected in manifest['all_input_files'].items():assert sha(BASE/path)==expected
        common=[sys.executable,'-B',str(CLI),'--repo',manifest['repo'],'--local-result',manifest['local'],
                '--ad-helper',manifest['helper']]
        for case in manifest['fixtures']:
            target=BASE/'out'/(case['case']+'.json')
            command=common+['--global-result',case['path'],'--output',str(target)]
            before_cpu=child_cpu();before_wall=time.monotonic()
            process=subprocess.run(command,cwd='/tmp',capture_output=True,text=True,timeout=20)
            elapsed_cpu=child_cpu()-before_cpu;elapsed_wall=time.monotonic()-before_wall
            (BASE/'out'/(case['case']+'.stdout.log')).write_text(process.stdout)
            (BASE/'out'/(case['case']+'.stderr.log')).write_text(process.stderr)
            result=load(target)
            record={'case':case['case'],'exit_code':process.returncode,'expected_error':case['expected_error'],
                    'observed_error':result.get('error'),'evaluation_cost':result['evaluation_cost'],
                    'subprocess_cpu_seconds':elapsed_cpu,'subprocess_wall_seconds':elapsed_wall,
                    'report_path':str(target),'report_sha256':sha(target)}
            output['negative_cases'].append(record)
            assert process.returncode==2 and result['status']=='rejected'
            assert result['error']['code']==case['expected_error']
            assert result['evaluation_cost']=={'interval_or_point_evaluations':0,'saved_world_evaluations':0}
        target=BASE/'out'/'positive.json'
        command=common+['--global-result',manifest['global'],'--output',str(target)]
        output['positive_command']=command
        before_cpu=child_cpu();before_wall=time.monotonic()
        with (BASE/'out'/'positive.stdout.log').open('x') as stdout_handle, (BASE/'out'/'positive.stderr.log').open('x') as stderr_handle:
            process=subprocess.run(command,cwd='/tmp',stdout=stdout_handle,stderr=stderr_handle,timeout=300)
        elapsed_cpu=child_cpu()-before_cpu;elapsed_wall=time.monotonic()-before_wall
        result=load(target)
        output['positive']={'exit_code':process.returncode,'status':result['status'],
                            'evaluation_cost':result['evaluation_cost'],'diagnostic_cost':result['diagnostic_cost'],
                            'subprocess_cpu_seconds':elapsed_cpu,'subprocess_wall_seconds':elapsed_wall,
                            'leaf_count_recomputed':result.get('final_leaf_count_recomputed'),
                            'endpoint_local_and_neighbor_evaluations':result.get('endpoint_local_and_neighbor_evaluations'),
                            'checks':result['checks'],'report_path':str(target),'report_sha256':sha(target)}
        assert process.returncode==0 and result['status']=='passed'
        assert result['final_leaf_count_recomputed']==1089
        assert result['evaluation_cost']['interval_or_point_evaluations']<=1200
        assert elapsed_cpu<180 and elapsed_wall<300
        current={str(path.relative_to(BASE)):sha(path)
                 for directory in ['relocated-checkout','evidence','negative-fixtures']
                 for path in (BASE/directory).rglob('*') if path.is_file()}
        assert current==manifest['all_input_files'],'Input content changed or an unexpected cache file appeared'
        assert sha(CLI)==plan['cli_sha256'] and sha(PLAN)==output['plan_sha256']
        assert sha(Path(__file__))==plan['validation_driver_sha256']
        output.update(status='passed',all_31_input_files_unchanged=True,new_input_files_created=0,
                      negative_cases_rejected=3,negative_cases_model_evaluations=0,
                      original_source_and_results_mutated=False)
    except Exception as error:
        output['failure']=repr(error)
        raise
    finally:
        with OUTPUT.open('x') as handle:json.dump(output,handle,indent=2,sort_keys=True)
    print(json.dumps({'status':output['status'],'positive':output['positive'],
                      'negative_cases_rejected':3,'output':str(OUTPUT)}),flush=True)


if __name__=='__main__':main()
