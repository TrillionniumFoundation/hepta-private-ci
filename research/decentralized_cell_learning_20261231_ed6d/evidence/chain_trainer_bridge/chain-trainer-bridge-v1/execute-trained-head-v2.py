#!/usr/bin/env python3
"""Local functional linkage of a real QR/SVD candidate to unchanged Native Head V2."""
import hashlib,json,pathlib,subprocess,sys,time,traceback
REPO=pathlib.Path('/home/qian-qi/work/chain-decentral-native-ed6d/repository')
BASE=REPO.parent/'trainer-bridge-v1'
FROZEN=BASE/'frozen'
TRAINER=pathlib.Path('/home/qian-qi/work/hepta-decentral-native-ed6d/trainer-bridge-v1')
BUILD=pathlib.Path('/home/qian-qi/work/hepta-decentral-native-ed6d/evidence/snapshot_build_manifest.json')
ELF=pathlib.Path('/home/qian-qi/work/hepta-decentral-native-ed6d/target-snapshot/debug/examples/head_snapshot_eval')
OUT=BASE/'cold-evaluation-001'
OUT.mkdir(mode=0o700,exist_ok=False)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def check(value,message):
    if not value:raise ValueError(message)
def write(name,data):
    with (OUT/name).open('xb') as f:f.write(data)
def main():
    pre=subprocess.run(['/usr/bin/bash','scripts/project-preflight.sh','--dev'],cwd=REPO,capture_output=True)
    write('preflight.stdout',pre.stdout);write('preflight.stderr',pre.stderr)
    check(pre.returncode==0,'original project preflight failed')
    check(subprocess.check_output(['/usr/bin/git','rev-parse','HEAD'],cwd=REPO,text=True).strip()=='264ee88493062598a507d50c68f8c590554a4cf8','fixed Chain source differs')
    check(not subprocess.check_output(['/usr/bin/git','status','--porcelain=v1'],cwd=REPO,text=True).strip(),'dirty Chain source')
    sys.path.insert(0,str(REPO/'scripts'))
    import dev_native_head_evaluation as native
    import dev_native_head_evaluation_v2 as v2
    freeze_raw=(BASE/'PRETRAIN_FREEZE.json').read_bytes()
    check(sha(freeze_raw)=='0976fba3617d82187e0fbfda2a180d700b59ae95aafaee0732bd8e82ff77583b','independent pretrain freeze pin differs')
    freeze=json.loads(freeze_raw)
    def verify_frozen():
        for name,pin in freeze['files'].items():
            raw=(FROZEN/name).read_bytes()
            check(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],'frozen file differs: '+name)
    verify_frozen()
    plan_raw=(BASE/'EVALUATION_PLAN.json').read_bytes()
    check(sha(plan_raw)=='d4b099eb28bdf43851e52a322bbc74603a91811b1a269a9ee502b63969ae157f','evaluation plan pin differs')
    plan=json.loads(plan_raw)
    ext_raw=(TRAINER/'EXTERNAL_EXECUTION.json').read_bytes()
    check(sha(ext_raw)=='7f26382adf5f8931edbc9cbc540c2a46c2540cca6696759c4c2185617391ab1a','independent trainer execution pin differs')
    ext=json.loads(ext_raw)
    check(ext['input_and_source_sha256_before']==ext['input_and_source_sha256_after'] and ext['source_and_input_unchanged'] is True,'trainer source/input changed')
    step=ext['steps'][0]
    check(step['name']=='run-001' and step['exit_code']==0,'original trainer run failed')
    for key,path in [('--training',FROZEN/'partitions/training.jsonl'),('--parent',FROZEN/'parent.json'),('--spec',FROZEN/'trainer-contract.json')]:
        check(step['argv'][step['argv'].index(key)+1]==str(path),'trainer input argv differs')
    check(not any(any(role in arg for role in ['/future.jsonl','/retention.jsonl','/next_use.jsonl','/calibration.jsonl']) for arg in step['argv']),'evaluation input in trainer argv')
    receipt_raw=(TRAINER/'run-001/TRAINER_RECEIPT.json').read_bytes()
    receipt=json.loads(receipt_raw)
    for rel,pin in receipt['artifacts'].items():
        raw=(TRAINER/'run-001'/rel).read_bytes()
        check(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],'retained trainer artifact differs: '+rel)
    for rel,original in [('training.jsonl','partitions/training.jsonl'),('parent.json','parent.json'),('spec.json','trainer-contract.json')]:
        check((TRAINER/'run-001'/rel).read_bytes()==(FROZEN/original).read_bytes(),'trainer frozen bytes differ')
    check(receipt['source_sha256']['bridge']=='e4583e9b94dba9a7491f701e84269ac6bd62ace32c54f737d82a3527c856423a','trainer bridge source differs')
    check(receipt['source_sha256']['solver']=='f5c411891252fefcfd92bcfc1de9ace67123e0fb2e8ce8ad68ade0730091c7d9','solver source differs')
    candidate_raw=(TRAINER/'run-001/candidate.json').read_bytes()
    check(sha(candidate_raw)=='88d614e71455946a9a57286d303b15d2a15c6773f125f348ec4b0fc0ef6111af'==receipt['candidate_sha256'],'actual candidate byte pin differs')
    candidate=json.loads(candidate_raw);parent=json.loads((FROZEN/'parent.json').read_bytes())
    native.validate_head(parent);native.validate_head(candidate)
    actions,width=parent['action_width'],parent['input_width']
    check(candidate['weights_q24'][actions*width:]==parent['weights_q24'][actions*width:] and candidate['bias_q24'][actions:]==parent['bias_q24'][actions:],'parent value/uncertainty changed')
    for key in native.FALSE_FLAGS:check(receipt[key] is False,'trainer authority promotion')
    build_raw=BUILD.read_bytes();build=json.loads(build_raw)
    check(sha(build_raw)=='d077801ea5c1a5fdd003e4fcb1ca3ac5c5dd793ccacc93e925397736b8d6c705','build manifest differs')
    check(sha(ELF.read_bytes())==build['executable_sha256'],'actual evaluator differs')
    admission=dict(schema=v2.ADMISSION,operation_id='qrfit-v1:controlled',scope=v2.SCOPE,
        source_pair=dict(chain=dict(commit='264ee88493062598a507d50c68f8c590554a4cf8',tree='f5acb0d8dc4f8fe98b2e7f86eb4868d8ebbf6e04'),hepta=build['git_anchor']),
        native_executable=str(ELF),native_executable_sha256=build['executable_sha256'],
        native_build_manifest_sha256=sha(build_raw),semantic_pins=json.loads((FROZEN/'semantic-pins.json').read_bytes()),
        parent=parent,candidate=candidate,partition_set=json.loads((FROZEN/'partition-set.json').read_bytes()),
        execution_limits=plan['execution_limits'],selection_rule=plan['selection_rule'])
    admission_raw=native.canonical(admission)+bytes([10])
    write('admission.json',admission_raw);write('TRAINER_RECEIPT.json',receipt_raw);write('TRAINER_EXTERNAL_EXECUTION.json',ext_raw)
    write('candidate.json',candidate_raw);write('build-manifest.json',build_raw);write('PRETRAIN_FREEZE.json',freeze_raw);write('EVALUATION_PLAN.json',plan_raw)
    source_before={name:sha(raw) for name,raw in v2.source_bytes().items()}
    verification={'schema':'controlled-qrfit-v1-local-training-material-link','training_bytes_match_pretrain_freeze':True,'parent_bytes_match':True,'spec_bytes_match':True,'candidate_matches_observed_successful_process':True,'trainer_execution_pin':sha(ext_raw),'trainer_receipt_pin':sha(receipt_raw),'candidate_sha256':sha(candidate_raw),'evaluation_targets_in_trainer_argv':False,'value_uncertainty_parameters_preserved':True,'source_sha256':source_before,**native.FALSE_FLAGS}
    write('input-verification.json',native.canonical(verification)+bytes([10]))
    started=time.perf_counter_ns()
    result=v2.execute(OUT/'admission.json',FROZEN/'partitions',OUT/'build-manifest.json',OUT/'native-run',sha(admission_raw))
    elapsed=time.perf_counter_ns()-started
    check(v2.review(OUT/'native-run',sha(admission_raw))==result,'native cold readback differs')
    verify_frozen();check(source_before=={name:sha(raw) for name,raw in v2.source_bytes().items()},'reader source changed')
    check(not subprocess.check_output(['/usr/bin/git','status','--porcelain=v1'],cwd=REPO,text=True).strip(),'Chain source changed')
    summary={'schema':'controlled-qrfit-v1-native-completion','data_kind':'authored-synthetic-two-class-functional-control','training_rows':8,'calibration_rows':0,'future_rows':6,'retention_rows':4,'next_use_rows':4,'decision':result['selection']['decision'],'parent_future_correct':result['selection']['parent_future_correct'],'candidate_future_correct':result['selection']['candidate_future_correct'],'retention_regressions':result['selection']['retention_regressions'],'selected_next_use_correct':result['next_use']['correct'],'selected_next_use_total':result['next_use']['total'],'parent_next_use_native_observation':None,'total_owned_cpu_ns':result['total_owned_cpu_ns'],'total_owned_wall_ns':result['total_owned_wall_ns'],'v2_execute_external_wall_ns':elapsed,'training_candidate_sha256':sha(candidate_raw),'native_completion_sha256':sha((OUT/'native-run/COMPLETION.json').read_bytes()),'pretrain_freeze_unchanged':True,'native_source_unchanged':True,**native.FALSE_FLAGS}
    write('PIPELINE_COMPLETION.json',native.canonical(summary)+bytes([10]))
    print(json.dumps(summary,indent=2),flush=True)
try:main()
except BaseException as e:
    write('PIPELINE_FAILURE.json',json.dumps({'exception':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()},indent=2).encode())
    raise
