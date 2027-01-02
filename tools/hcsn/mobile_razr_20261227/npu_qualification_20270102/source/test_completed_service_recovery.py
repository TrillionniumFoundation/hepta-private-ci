#!/usr/bin/env python3
"""Actual initial fixtures, synthetic service writers; zero Phone operations."""
from pathlib import Path
import copy, importlib.util, json, tempfile, types
p=Path(__file__).with_name('restore_completed_numeric_service.py')
s=importlib.util.spec_from_file_location('test_target',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
d,a,_,_=m.load_original(); root=m.ROOT/'numeric032-7981e29f-old11-smoke-r1'
before=json.loads((root/'accessibility-before.json').read_bytes()); crashed=json.loads((root/'accessibility-post-finish.json').read_bytes())
done={'original_instrumentation_finished':True,'original_instrumentation_process_absent':True,'native_cleanup_known':True,'probe_entry_excluded':False}
drop=m.drop_exact_token(before['settings']['0:enabled_accessibility_services']); checks=[]
def require(ok,label):
    if not ok:raise AssertionError(label)
    checks.append(label)
def reject(fn,label):
    try:fn()
    except (RuntimeError,FileExistsError):checks.append(label);return
    raise AssertionError(label)
require(drop=='com.motorola.actioncore/.screenhelper.TalkBackService:com.motorola.actioncore/com.motorola.actioncore.screenhelper.TalkBackService\n','preserve duplicate aliases/order')
require(m.plan(before,crashed,done,a)==drop,'actual crash admitted')
for k in ('native_cleanup_known','original_instrumentation_process_absent','original_instrumentation_finished'):
    reject(lambda k=k:m.plan(before,crashed,{**done,k:False},a),'reject missing '+k)
reject(lambda:m.process_absent(b'Unknown command: instrumentation\n',22973),'reject rc0 error as process proof')
require(m.process_absent(b'UID PID ARGS\nroot 1 init\n',22973),'strict ps absence')
disabled=copy.deepcopy(crashed)
for u in (0,10):disabled['settings'][str(u)+':enabled_accessibility_services']=drop
disabled['binding']['enabled_components']=[v for v in disabled['binding']['enabled_components'] if v!=m.HEPTA]
disabled['binding']['crashed_section']=''
with tempfile.TemporaryDirectory(prefix='service-host-test-') as tmp:
    m.OWN=Path(tmp)
    class Fake:
        def __init__(self,name,nonce,fail=False):
            self.out=m.OWN/name;self.out.mkdir();ip=self.out/'INVOCATION.json';a.put(ip,a.encoded({'args':{'nonce':nonce}}))
            self.cfg={'phone_boot':'SYNTHETIC'};self.result={'invocation':a.pin(ip)};self.phase='crashed';self.fail=fail;self.writes=[]
        def call(self,label,args):
            self.writes.append((label,args));self.phase='disabled' if label=='service-reset-remove-once' else 'bound';return b'',0
    def state(p):return copy.deepcopy({'crashed':crashed,'disabled':disabled,'bound':before}[p.phase])
    def snapshot(p,label):
        if p.fail and label.startswith('service-reset-disabled-'):
            p.fail=False;raise RuntimeError('synthetic read failure after remove')
        v=state(p);path=p.out/(label+'.json');a.put(path,a.encoded(v));return v,a.pin(path)
    api=types.SimpleNamespace(before_required=a.before_required,final_required=a.final_required,snapshot=snapshot,
        settings=lambda p,label:state(p)['settings'],put=a.put,encoded=a.encoded,pin=a.pin)
    f=Fake('normal','f'*32);r=json.loads(d['checked'](m.restore_once(f,before,done,api)))
    require(r['passed'] and len(f.writes)==2 and f.writes[0][1][-1]==drop[:-1]
            and f.writes[1][1][-1]==before['settings']['0:enabled_accessibility_services'][:-1],'two exact writes and Binder proof')
    f2=Fake('new-name-same-nonce','f'*32);reject(lambda:m.restore_once(f2,before,done,api),'fixed nonce refuses second reset')
    require(f2.writes==[],'duplicate invokes no settings write')
    f3=Fake('read-error','e'*32,True);reject(lambda:m.restore_once(f3,before,done,api),'original read error preserved')
    r=f3.result['service_reset_progress']
    require(len(f3.writes)==2 and f3.writes[1][0]=='service-reset-compensating-add-once'
            and f3.phase=='bound' and r['passed']is False and r['compensation_attempted']is True,
            'post-remove exception compensates once without success certification')
print(json.dumps({'passed':True,'checks':len(checks),'check_names':checks,'phone_operations':0,
                  'actual_initial_fixtures':True,'writers_and_transitions_synthetic':True}),flush=True)
