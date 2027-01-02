"""Replay recorded reads from the failed release, with zero Phone transport."""
import ast, copy, hashlib, importlib.util, json, shlex
from pathlib import Path
ROOT=Path('/home/qq/hepta-razr-7981e29f-controller035-r1/fixed-n1-release034-r1')
ENTRY=Path('/home/qq/hepta-razr-7981e29f-unified034-r1/controller-business034-r1/notes-r1/controller/sessions/acceptance034-notes-business-r1/entry-1798905995915081415-release')
WRAPPER=ROOT/'source-r2/release_fixed_n1_once.py'
WRAPPER_SHA='2327c4262fa8c98ffe10da9eedb7db9a715e4589b5a58261b6a4f3b450e65a46'
OUT=ROOT/'actual-entry-replay-r1'
def need(ok,why):
    if not ok: raise RuntimeError('ACTUAL_RELEASE_REPLAY_'+why)
def sha(raw): return hashlib.sha256(raw).hexdigest()
def main():
    need(sha(WRAPPER.read_bytes())==WRAPPER_SHA,'wrapper pin')
    spec=importlib.util.spec_from_file_location('fixed_n1_replay_wrapper',WRAPPER)
    w=importlib.util.module_from_spec(spec);spec.loader.exec_module(w)
    driver,host_check=w.check_host();reads=[]
    def read(path):
        raw=w.stable(path);reads.append({'path':str(path),**w.fingerprint(raw)});return raw
    state=json.loads(read(ENTRY/'STATE-BEFORE.json'));previous=json.loads(read(ENTRY/'RESULT.json'))
    need(previous['passed'] is False and previous['command']=='release'
         and previous['error']=='RuntimeError: GeneralApp recovery client receipt differs'
         and state['general_task_id']==w.TASK
         and state['apk_sha256']=='d44366f7868c5c4689ac108cf4c5f6eaa2a4e0eca3d92bcf8f7205ccae63094f',
         'actual failed034 release')
    rows=[]
    for path in sorted((ENTRY/'commands').glob('*.json')):
        record=json.loads(read(path));base=path.with_suffix('')
        rows.append({'index':int(path.name.split('-')[0]),'record':record,
                     'stdout':read(base.with_suffix('.stdout')),'stderr':read(base.with_suffix('.stderr'))})
    request='files/general-app-routing-v1/'+w.TASK+'/REQUEST.json'
    first_request=min(r['index'] for r in rows if request in r['record']['argv'][-1])
    active=[r for r in rows if 'files/general-app.active.v1.json' in r['record']['argv'][-1]]
    first=max(r['index'] for r in active if r['index']<first_request)
    last=min(r['index'] for r in active if r['index']>first_request)
    cohort=[r for r in rows if first<=r['index']<=last]
    need(cohort[0]['index']==first and cohort[-1]['index']==last,'bracketed original reads')
    output=OUT/'collector';output.mkdir(parents=True,exist_ok=False)
    class RecordedPhone(driver.Phone):
        def __init__(self): self.state=state;self.scripts=set();self.position=0;self.consumed=[]
        def command(self,argv,label,allowed=(0,),**kwargs):
            need(not kwargs and self.position<len(cohort),'recorded command bound')
            row=cohort[self.position];record=row['record'];suffix='exec '+shlex.join(argv)
            need(record['argv'][-1].endswith(suffix),'exact original argv at '+str(row['index'])+' '+label)
            need('ZY22LS7WZT' in record['argv'][-1]
                 and 'bb5a93d4-42c9-4b5c-98fa-b56646967ade' in record['argv'][-1]
                 and record['automatic_retry'] is False and record['exit_code'] in allowed
                 and row['stderr']==b'','original guarded read result')
            self.position+=1;self.consumed.append(row['index'])
            return record['exit_code'],row['stdout']
    phone=RecordedPhone()
    data=driver.collect_general_observation(phone,state,output,'release-admission',{'markers':{}})
    need(phone.position==len(cohort),'all original collector reads consumed')
    captures=[]
    for path in sorted(output.iterdir()):
        raw=read(ENTRY/path.name);need(path.read_bytes()==raw,'original capture bytes '+path.name)
        captures.append({'name':path.name,**w.fingerprint(raw)})
    need(len(captures)==14 and data['active_present'] is False
         and data['active_absence_bracketed'] is True,'complete actual absent-boundary observation')
    observation={'general':data};source=w.checked(w.DRIVER).decode();tree=ast.parse(source)
    fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='general_reconcile')
    original_ns=dict(driver.__dict__);exec(compile(ast.Module(body=[fn],type_ignores=[]),w.DRIVER['path'],'exec'),original_ns)
    try: original_ns['general_reconcile'](copy.deepcopy(observation),copy.deepcopy(state),validate_runtime=False)
    except RuntimeError as error: need(str(error)=='GeneralApp recovery client receipt differs','original rejection changed')
    else: raise RuntimeError('ACTUAL_RELEASE_REPLAY_original unexpectedly accepted')
    control=driver.general_reconcile(copy.deepcopy(observation),copy.deepcopy(state),validate_runtime=False)
    need(control['cleanup_known'] is True and control['active'] is False and control['phase']=='recovered'
         and control['recovered_current_absence'] is True and control['goal_verified'] is False
         and control['model_reported_complete'] is False and control['task_id']==w.TASK
         and control['generation']==w.GENERATION,'typed continuation control')
    roles=[x['role'] for x in control['fixed_n1_recovery_history']]
    need(roles==['failed_predecessor','completed_root_recovery'],'two exact history types')
    for ref in reads: need(w.fingerprint(w.stable(ref['path']))=={k:ref[k] for k in ('bytes','sha256')},'original changed')
    result={'schema':'hepta.fixed-n1-release034-actual-entry-replay.v1','passed':True,
        'wrapper':{'path':str(WRAPPER),**w.fingerprint(WRAPPER.read_bytes())},'host_check':host_check,
        'actual_failed_entry':str(ENTRY),'original_reconciliation_rejected':True,
        'original_collector_and_private_scope_checks_executed':True,
        'ordered_recorded_command_indices':phone.consumed,'captured_files_match_original':captures,
        'typed_control':control,'runtime_revalidation_requested':False,'original_main_executed':False,
        'original_release_executed':False,'phone_commands':0,'actual_business_success_claimed':False,
        'original_inputs_unchanged':reads}
    p=OUT/'RESULT.json';w.exclusive(p,w.encoded(result))
    print(json.dumps({'passed':True,'result':{'path':str(p),**w.fingerprint(p.read_bytes())},
        'recorded_commands':len(cohort),'captures':len(captures),'roles':roles,'phone_commands':0},sort_keys=True))
if __name__=='__main__':main()
