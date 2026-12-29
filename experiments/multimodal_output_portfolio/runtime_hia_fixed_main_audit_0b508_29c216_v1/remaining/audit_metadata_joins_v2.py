"""Supplementary saved metadata joins; standard library only, no candidate import."""
import ast
import hashlib
import json
from pathlib import Path
import statistics
import struct
import traceback
import zipfile

ROOT = Path(__file__).resolve().parent
OLD = ROOT.parent / "runtime_hia_latest_hia_main_f62e010_v1"
BASE = ROOT / "canonical"
R = "research/hcsn_foundation_20261227/"
OUT = ROOT / "metadata_readback_v2"
CHECKS = []

def sha(data): return hashlib.sha256(data).hexdigest()
def pin(path):
    data = path.read_bytes()
    return dict(bytes=len(data), sha256=sha(data))
def check(name, okay, **detail):
    CHECKS.append(dict(name=name, passed=bool(okay), detail=detail))
    if not okay: raise ValueError(name)
def close(name, actual, expected, tol=2e-13):
    check(name, abs(actual-expected) <= tol, actual=actual, expected=expected, tolerance=tol)
def locate(path):
    for base in (BASE, OLD / "canonical"):
        p = base / path
        if p.is_file(): return p
    return None
def j(path): return json.loads(locate(path).read_text())
def write(name, data):
    raw=(json.dumps(data,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
    with (OUT/name).open('xb') as f:f.write(raw)
    return dict(bytes=len(raw),sha256=sha(raw))
def np_payload(raw):
    off=10 if raw[6:8]==b'\x01\x00' else 12
    n=struct.unpack('<H' if off==10 else '<I',raw[8:off])[0]
    return ast.literal_eval(raw[off:off+n].decode('latin1')),raw[off+n:]

def run():
    previous=json.loads((OLD/'READ_LIST.json').read_text())
    fresh=json.loads((ROOT/'READBACK_118.json').read_text())
    inventory=json.loads((OLD/'INVENTORY_VERIFICATION.json').read_text())
    union={}
    for entry in previous['entries']:
        path=entry['repository_path']; source=OLD/entry['path']
        check('prior preserved '+path,pin(source)=={k:entry[k]for k in ('bytes','sha256')})
        union[path]=dict(repository_path=path,local=str(source),bytes=entry['bytes'],sha256=entry['sha256'],
                         blob_sha=entry['git_blob_sha'],changed_in_pair=entry['changed_in_pair'],review='prior_67_body_report')
    for entry in fresh['entries']:
        path=entry['path'];source=Path(entry['local'])
        check('new distinct '+path,path not in union)
        check('new preserved '+path,pin(source)=={k:entry[k]for k in ('bytes','sha256')})
        union[path]=dict(repository_path=path,local=str(source),bytes=entry['bytes'],sha256=entry['sha256'],
                         blob_sha=entry['blob_sha'],changed_in_pair=True,review='remaining_118_body_report')
    changed={x['path']:x['after']['sha']for x in inventory['changes']}
    check('complete fixed delta body coverage',len(changed)==176 and
          {p:v['blob_sha']for p,v in union.items()if v['changed_in_pair']}==changed)
    check('185 exact bodies with 9 unchanged dependencies',len(union)==185 and sum(v['bytes']for v in union.values())==5189309)
    static=[]
    for item in fresh['entries']:
        if not item['path'].endswith('.py'):continue
        tree=ast.parse(Path(item['local']).read_bytes())
        tests=[n.name for n in ast.walk(tree)if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))and n.name.startswith('test_')]
        static.append(dict(path=item['path'],sha256=item['sha256'],test_functions=tests,AST_only=True))
    check('21 new Python bodies parsed only',len(static)==21)

    zpath=BASE/(R+'direct_stem/direct_event_reports.zip')
    duplicate_joins=[]
    with zipfile.ZipFile(zpath) as z:
        for info in z.infolist():
            if info.filename=='models/construction_receipt.json': rel=R+'direct_stem/construction_receipt.json'
            elif info.filename=='models/smoke_cpu_load.json':rel=R+'direct_stem/smoke_cpu_load.json'
            elif info.filename.startswith('qualification/'):
                rel=R+'direct_stem/remote_evidence/'+info.filename
            else:continue
            p=locate(rel)
            if p is not None:
                check('archived and published original identical '+info.filename,z.read(info)==p.read_bytes())
                duplicate_joins.append(rel)
        head_summary=[]
        for scale,width in [('0.1B',1024),('0.5B',2048),('1B',2560)]:
            rel=R+'direct_stem/remote_evidence/qualification/'+scale+'_cuda_artifacts/'
            meta=j(rel+'head_edit.json');npz=locate(rel+'head_edit.npz').read_bytes()
            check(scale+' actual head NPZ bound',sha(npz)==meta['arrays_sha256'])
            manifest=z.read('models/'+scale+'/manifest.json')
            check(scale+' actual head parent manifest bound',sha(manifest)==meta['parent_manifest_sha256'])
            with zipfile.ZipFile(locate(rel+'head_edit.npz')) as nz:
                check(scale+' four saved head members',set(nz.namelist())=={'weight.npy','old_weight.npy','bias.npy','old_bias.npy'})
                arrays={n:np_payload(nz.read(n+'.npy'))for n in ('weight','old_weight','bias','old_bias')}
                check(scale+' head shape/dtype',all(arrays[n][0]['descr']=='<f4' and arrays[n][0]['shape']==((4,)if n.endswith('bias')else(4,width))for n in arrays))
                check(scale+' other three saved head rows exact',arrays['weight'][1][width*4:]==arrays['old_weight'][1][width*4:]
                      and arrays['bias'][1][4:]==arrays['old_bias'][1][4:])
                changed_words=sum(arrays['weight'][1][i:i+4]!=arrays['old_weight'][1][i:i+4]for i in range(0,len(arrays['weight'][1]),4))
                check(scale+' actual stored row changed',changed_words>0)
                head_summary.append(dict(scale=scale,width=width,changed_weight_words=changed_words,
                                         reconstructed_forward_calls=0,finite_anchor_validation='original report; hidden arrays not fetched'))

    assignment=j(R+'budget_controller_assignment.json')
    am=j(R+'budget_controller_checkpoint/manifest.json')
    def flatten(v):
        return [y for x in v for y in flatten(x)]if isinstance(v,list) else [v]
    for tensor in am['tensors']:
        values=flatten(assignment['arrays'][tensor['name']]);payload=struct.pack('<'+'f'*len(values),*values)
        check('assignment JSON original F32 words '+tensor['name'],sha(payload)==tensor['payload_sha256'])
    check('assignment counts retained',assignment['counts']==am['counts'])

    session_index=j(R+'direct_stem/local_session_v1/ARTIFACT_INDEX.json')
    session_summary=[]
    for saved in session_index['runs']:
        version=saved['version'];pre=R+'direct_stem/local_session_v1/'+{'v1': '', 'v1.1': 'v1_1/', 'v1.2': 'v1_2/'}[version]
        ex=j(pre+'execution.json')
        for item in saved['reports']:
            p=locate(pre+Path(item['path']).name)
            check('session '+version+' report pin '+p.name,pin(p)=={k:item[k]for k in ('bytes','sha256')})
        check('session '+version+' four normal phases',len(ex['phases'])==4 and all(x['exit_code']==0 for x in ex['phases']))
        check('session '+version+' separate consumers',len(ex['distinct_process_ids'])==len(set(ex['distinct_process_ids']))==3)
        check('session '+version+' saved ten identities',len(ex['identity_rejections'])==10 and all(x is True for x in ex['identity_rejections'].values()))
        outputs=ex['replay']['outputs']
        check('session '+version+' ten saved output comparisons',ex['replay']['passed']is True and len(outputs)==10 and
              all(x['max_abs']==0 and x['exact'if version=='v1'else'exact_bytes']is True for x in outputs.values()))
        for stage in ('baseline','prefix','resume'):
            record=j(pre+stage+'.json')
            check('session '+version+'/'+stage+' inference contract',record['passed']is True and record['device']=='cpu'and record['gradients']is False and record['optimizer_steps']==0)
            if version!='v1':check('session '+version+'/'+stage+' strict nonoptimized entry',record['python_optimize_flag']==0)
        close('session '+version+' CPU phase sum',sum(x['external_cpu_seconds']for x in ex['phases']),ex['external_child_cpu_seconds'],1e-10)
        session_summary.append(dict(version=version,wall_seconds=ex['orchestration_wall_seconds'],
                                    child_cpu_seconds=ex['external_child_cpu_seconds'],snapshot=ex['snapshot']['snapshot_sha256'],
                                    underlying_raw_and_snapshot_files_read=False))
    close('session historical total wall',sum(x['wall_seconds']for x in session_summary),session_index['combined_successful_run_wall_seconds'],1e-10)
    close('session historical total CPU',sum(x['child_cpu_seconds']for x in session_summary),session_index['combined_successful_run_child_cpu_seconds'],1e-10)

    negative=[]
    for scale in ('0.1B','0.5B','1B'):
        d=j(R+'results/cell_task_'+scale+'.json')
        check(scale+' old Cell complete seven arms',d['execution_qualified']is True and d['actual_worker_count']==7 and
              d['fixed_scenario_count']==16 and d['fixed_steps_per_scenario']==64 and d['source_sha256_before']==d['source_sha256_after'])
        check(scale+' old Cell actual status',len(d['arm_statuses'])==7 and all(x['exit_code']==0 and not x['timeout']for x in d['arm_statuses'].values()))
        check(scale+' original protocol unchanged',sha(locate(R+'cell_task_protocol.json').read_bytes())==d['protocol_sha256'] and
              sha(locate(R+'cell_task_input_freeze.json').read_bytes())==d['input_freeze_sha256'])
        for pair in d['paired_comparisons']:
            vals=list(pair['cost_difference_by_seed'].values())
            check(scale+' paired all seeds '+pair['candidate']+'/'+pair['reference'],len(vals)==16)
            close(scale+' paired saved mean '+pair['candidate']+'/'+pair['reference'],statistics.mean(vals),pair['mean_cost_difference'])
            close(scale+' paired saved median '+pair['candidate']+'/'+pair['reference'],statistics.median(vals),pair['median_cost_difference'])
            check(scale+' paired counts '+pair['candidate']+'/'+pair['reference'],sum(x < -1e-12 for x in vals)==pair['wins']and sum(x > 1e-12 for x in vals)==pair['losses']and sum(abs(x)<=1e-12 for x in vals)==pair['ties'])
            close(scale+' paired mean vs arm means '+pair['candidate']+'/'+pair['reference'],pair['mean_cost_difference'],
                  d['arm_summaries'][pair['candidate']]['total_task_cost']['mean']-d['arm_summaries'][pair['reference']]['total_task_cost']['mean'])
        means={arm:x['total_task_cost']['mean']for arm,x in d['arm_summaries'].items()}
        check(scale+' zero has lower saved mean than every active arm',all(means['zero']<v for arm,v in means.items()if arm!='zero'))
        negative.append(dict(scale=scale,mean_costs=means,raw_trajectory_files_not_in_delta=True,
                             actual_wall_seconds=d['total_orchestration_to_report_wall_seconds']))
    tests=j(R+'direct_stem/FAILURE_RECORDING_TEST_RESULTS.json')
    check('12 historical failure recording tests original',tests['passed']is True and tests['tests_run']==12 and tests['errors']==tests['failures']==tests['skipped']==0 and len(tests['test_ids'])==12)
    injected=j(R+'direct_stem/reporting_v2/injected_failure.json')
    smoke=j(R+'direct_stem/reporting_v2/smoke_cpu.json')
    check('real injected failure remains failed',injected['status']=='failed'and injected['passed']is False and injected['error_type']=='RuntimeError')
    check('injected failure ten raw return claims retained',injected['raw_outputs']['supplied_arrays']==injected['raw_outputs']['persisted_arrays']==10 and not injected['failure_recording']['errors'])
    check('v2 CPU smoke successful distinct source contract',smoke['passed']is True and smoke['status']=='completed'and smoke['schema'].endswith('.v2') and smoke['profile']['device']=='cpu')
    smokegrid=j(R+'results/compact_smoke_comparison.json')
    check('old grid smoke failure not relabeled',[(x['label'],x['all_measured_error_gates_passed'])for x in smokegrid['implementations']]==[('analytic',True),('compact',True),('smoke',False)])
    transfer=j(R+'results/TRANSFER_MANIFEST.json');joined=0
    for name,descriptor in transfer['files'].items():
        if name.startswith('evaluation-v1/'):
            rel=R+'results/'+name[len('evaluation-v1/'):]
        elif name.startswith('models/'):
            continue
        else:rel=R+'results/'+name
        p=locate(rel)
        if p:
            check('old transfer member '+name,pin(p)==descriptor);joined+=1
    coverage=dict(base=inventory['base'],head=inventory['head'],head_tree=inventory['head_tree'],
                  changed_bodies=176,unchanged_dependencies=9,total_complete_bodies=185,total_body_bytes=5189309,
                  current_batch_bodies=118,current_batch_bytes=3694248,all_changed_bodies_read=True,
                  all_main_repository_bodies_read=False,latest_HEAD_claim=False,
                  unchanged_foundation_dependencies_not_fullread=['compact.py','model.py','program.py'])
    write('COMPLETE_BODY_COVERAGE.json',dict(coverage=coverage,entries=list(union.values())))
    write('STATIC_PYTHON_SCOPE.json',static)
    return dict(schema='runtime-hia.remaining-main-metadata-joins.v1',passed=True,checks=len(CHECKS),coverage=coverage,
                archive_duplicate_joins=len(duplicate_joins),head_npz_summary=head_summary,session_summary=session_summary,
                old_cell_negative_results=negative,transfer_members_bound=joined,
                new_models=0,new_candidate_imports=0,new_Rust_or_CI=0,H_calls=0,Git_writes=0)

if __name__=='__main__':
    OUT.mkdir(exist_ok=False)
    try:result=run()
    except BaseException as exc:
        result=dict(passed=False,error=repr(exc),traceback=traceback.format_exc(),checks=len(CHECKS),new_candidate_imports=0)
    write('CHECKS.json',CHECKS);write('RESULT.json',result)
    print(json.dumps({k:v for k,v in result.items()if k not in ('traceback','head_npz_summary','session_summary','old_cell_negative_results')},sort_keys=True))
    raise SystemExit(0 if result['passed'] else 1)
