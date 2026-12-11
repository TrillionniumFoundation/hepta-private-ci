"""One frozen ten-call native qualification; no fitting and no new schedules."""
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import subprocess
import sys
import tarfile
import time
import traceback

ROOT = Path('/home/qian-qi/work/wsp-native-ndu-gate-20261204-root30796')
OLD = Path('/home/qian-qi/work/wsp-fit53-fixed-reference-20261204-v1')
REPAIR = Path('/home/qian-qi/work/wsp-ndu-retention-repair-20261204-root30796')
BINARY_SHA = '047f692f42ccea74f135c6e5152c2cd4b652fac04516ca015c763a66e4c5a35d'
IMPLEMENTATION = '346d8eb601404f63404999690d14344ee69c7bd7c6f3f252eb51f88e3f963512'
REFERENCE_SHA = '776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def main():
    start = time.perf_counter()
    build_raw = (ROOT/'BUILD_V3.json').read_bytes()
    build = json.loads(build_raw)
    require(build['status'] == 'PASS' and build['version'] == 3, 'final native build')
    for item in build['files']:
        raw = (ROOT/item['path']).read_bytes()
        require(len(raw) == item['bytes'] and sha(raw) == item['sha256'], item['path'])
    binary = ROOT/'target/release/fit53-cost-only-ndu-native-reader'
    require(sha(binary.read_bytes()) == BINARY_SHA, 'native binary identity')
    source = ROOT/'qualification/fit53-cost-only-ndu-20261204/reader/src/source_identity.rs'
    names = re.findall(r'\(\s*"([^"]+)",\s*include_bytes!', source.read_text())
    require(len(names) == 16, 'named compiled source list')
    h = hashlib.sha256(b'hepta.fit53-cost-only-reader-source.v1\0')
    for name in names:
        raw = (ROOT/name).read_bytes();key = name.encode()
        h.update(len(key).to_bytes(8,'little'));h.update(key)
        h.update(len(raw).to_bytes(8,'little'));h.update(raw)
    require(h.hexdigest() == IMPLEMENTATION, 'compiled implementation identity')
    model_inputs = {
        'b49': (OLD/'inputs/derived_q_compiled_b.json', 'be7bdcc10f14e755ec68b3223bdd78fe5774c375ae2d1cc9f38f96075fc42fae'),
        'joint': (OLD/'inputs/compiled_q_compiled_b.json', '1ef287f2a0bbe286116d85167541371377b3e17a6e18846c4447d5e9d9d109f7'),
        'trained': (OLD/'inputs/trained_q_trained_b.json', '608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937'),
        'v1': (REPAIR/'native/CANDIDATE_APPROVED.json', '78de5a8e2d3ff38a5e75b53039804c54deeb788c3a095824061dae317d867695'),
        'gradient': (REPAIR/'gradient-native/CANDIDATE_APPROVED.json', 'ee84d4568bb9de642c24e88c59e5f56bcc1e504a2e93759a093dbf41fec707f5'),
    }
    raw_models = {}
    inputs = []
    for label, (path, pin) in model_inputs.items():
        raw = path.read_bytes();require(sha(raw) == pin, label + ' model identity')
        raw_models[label] = raw
        inputs.append({'label':label,'path':str(path),'bytes':len(raw),'sha256':pin})
    reference_path = OLD/'qualification/fit53-fixed-reference-20261204/ENVIRONMENT_REFERENCE.json'
    reference = reference_path.read_bytes();require(sha(reference) == REFERENCE_SHA, 'reference packet identity')
    worlds = []
    for name, pin in [('world_0000_PUBLIC.json','1b51c51f450a0c4acea6c8b20750aa0a9dbf89762d505b797952dc96c160caab'),
                      ('world_0032_PUBLIC.json','16cf08ada19c85c54116326ec6492119b8e9704a67852dd6c14e31ee04c1ef2d')]:
        path = OLD/'inputs'/name;raw = path.read_bytes();require(sha(raw) == pin, 'schedule identity')
        worlds.append({'public_json':raw.decode(),'expected_public_sha256':pin})
        inputs.append({'label':name,'path':str(path),'bytes':len(raw),'sha256':pin})
    inputs.append({'label':'environment_reference','path':str(reference_path),'bytes':len(reference),'sha256':REFERENCE_SHA})
    cases = [(f'b49_{name}_{law}', 'b49', model, law)
             for law in ('stored_normalized','fixed_reference')
             for name,model in [('identity','b49'),('joint','joint'),('v1','v1'),('gradient','gradient')]]
    cases += [('trained_identity_fixed_reference','trained','trained','fixed_reference'),
              ('trained_joint_fixed_reference','trained','joint','fixed_reference')]
    seal = {'schema':'hepta.cost-only-native-matrix-seal.v1','frozen_at_unix_ns':time.time_ns(),
            'plan_sha256':sha((ROOT/'PLAN.md').read_bytes()),'build_sha256':sha(build_raw),
            'runner_sha256':sha(Path(__file__).read_bytes()),'verifier_sha256':sha((ROOT/'verify_cost_only.py').read_bytes()),
            'binary_sha256':BINARY_SHA,'implementation_sha256':IMPLEMENTATION,'inputs':inputs,'cases':cases,
            'post_known_results_implementation_qualification':True,'new_worlds':0,'optimizer_calls':0}
    with (ROOT/'QUALIFICATION_SEAL.json').open('xb') as f:f.write(encoded(seal))
    output = ROOT/'execution-v1';output.mkdir(mode=0o700,exist_ok=False)
    report = {'schema':'hepta.cost-only-native-matrix-execution.v1','status':'RUNNING','cases':[],
              'seal_sha256':sha((ROOT/'QUALIFICATION_SEAL.json').read_bytes()),'new_optimizer_calls':0,
              'new_worlds':0,'effect_authorized':False}
    try:
        for name, baseline, candidate, law in cases:
            request={'profile':'hepta.joint-renewal.cost-only-q32-policy-delta.v1',
                     'expected_implementation_sha256':IMPLEMENTATION,
                     'original_json':raw_models[baseline].decode(),'expected_original_sha256':sha(raw_models[baseline]),
                     'candidate_json':raw_models[candidate].decode(),'expected_candidate_sha256':sha(raw_models[candidate]),
                     'environment_law':law,'environment_reference_json':reference.decode(),
                     'expected_environment_reference_sha256':REFERENCE_SHA,
                     'declared_edit_cost':0,'minimum_net_gain':0,'worlds':worlds}
            raw=encoded(request);(output/(name+'.request.json')).write_bytes(raw)
            t=time.perf_counter();before=resource.getrusage(resource.RUSAGE_CHILDREN)
            result=subprocess.run([str(binary)],input=raw,capture_output=True,cwd=ROOT,timeout=35)
            after=resource.getrusage(resource.RUSAGE_CHILDREN)
            (output/(name+'.response.json')).write_bytes(result.stdout)
            (output/(name+'.stderr')).write_bytes(result.stderr)
            row={'name':name,'baseline_sha256':sha(raw_models[baseline]),'candidate_sha256':sha(raw_models[candidate]),
                 'law':law,'response_path':name+'.response.json','response_sha256':sha(result.stdout),
                 'response_bytes':len(result.stdout),'request_sha256':sha(raw),'returncode':result.returncode,
                 'wall_seconds':time.perf_counter()-t,
                 'child_cpu_seconds':after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime}
            report['cases'].append(row)
            (output/'EXECUTION.json').write_bytes(encoded(report))
            require(result.returncode == 0 and len(result.stdout) <= 8*1024*1024, name+' native result')
            value=json.loads(result.stdout)
            require(value['request_sha256']==sha(raw) and value['candidate_sha256']==row['candidate_sha256'] and
                    value['original_sha256']==row['baseline_sha256'], name+' native source binding')
            require(value['source_identity']['implementation_sha256']==IMPLEMENTATION, name+' implementation')
            require(not value['effect_authorized'] and not value['production_eligible'] and not value['artifacts_published'],
                    name+' readonly effects')
            quality=value['quality']
            require(quality['environment_law']==law and quality['complete_requested_cohort_evaluated'] and
                    quality['worlds_checked']==2 and quality['native_states']==792 and
                    quality['augmented_contexts']==5219, name+' complete finite domain')
            row.update({'accepted':quality['accepted'],'all_context_noninferiority':quality['all_context_noninferiority'],
                        'root_gain':quality['uniform_cohort_mean_gross_gain'],
                        'world_counts':[w['all_contexts'] for w in quality['worlds']]})
            (output/'EXECUTION.json').write_bytes(encoded(report))
            print(json.dumps({k:row[k] for k in ('name','accepted','all_context_noninferiority','root_gain','world_counts')}),flush=True)
        for item in inputs:
            raw=Path(item['path']).read_bytes()
            require(len(raw)==item['bytes'] and sha(raw)==item['sha256'], 'input changed during native qualification')
        for item in build['files']:
            require(sha((ROOT/item['path']).read_bytes())==item['sha256'],'compiled source changed during qualification')
        require(sha(binary.read_bytes())==BINARY_SHA, 'binary changed during qualification')
        report.update(status='PASS',source_and_inputs_unchanged=True)
    except BaseException as error:
        report.update(status='FAIL',error=repr(error),traceback=traceback.format_exc())
    report['wall_seconds']=time.perf_counter()-start
    (output/'EXECUTION.json').write_bytes(encoded(report))
    print(json.dumps({'status':report['status'],'native_calls':len(report['cases']),
                      'wall_seconds':report['wall_seconds'],'error':report.get('error')}),flush=True)
    return 0 if report['status']=='PASS' else 1


if __name__ == '__main__':
    if sys.flags.optimize:raise SystemExit('normal Python execution required')
    raise SystemExit(main())
