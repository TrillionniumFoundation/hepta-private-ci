#!/usr/bin/env python3
"""HOST-only, exact pending-owner cleanup UI regression. No phone API invocation."""
import copy,difflib,hashlib,json,sys,traceback,types
from pathlib import Path
ROOT=Path(__file__).resolve().parent
SOURCE=ROOT/'cleanup_control032.py'
def digest(p):
 d=p.read_bytes();return {'path':str(p),'bytes':len(d),'sha256':hashlib.sha256(d).hexdigest()}
ns=types.ModuleType('cleanup_control032_qualification');ns.__file__=str(SOURCE)
exec(compile(SOURCE.read_bytes(),str(SOURCE),'exec'),ns.__dict__)
report={'schema':ns.SCHEMA+'.host-qualification','passed':False,'phone_calls':0,'device_mutations':0,'checks':[],'expected_refusals':[]}
def check(label,value):
 if value is not True:raise AssertionError(label)
 report['checks'].append(label)
def refused(label,fn):
 try:fn()
 except (RuntimeError,AssertionError,ValueError,KeyError):report['expected_refusals'].append(label);return
 raise AssertionError('unexpected acceptance: '+label)
try:
 pre,m,b,origin,journal,proc,base,original_api=ns.load()
 preserved={name:getattr(b,name) for name in ('physical','live','tap','release','inspect','bind_task','readonly_control_recheck','readonly_arm_control','readonly_control_dispatch')}
 methods={name:getattr(b.Phone,name) for name in ('command','wire','lock_check','installed')}
 original_raw=ns.raw(pre.SESSION/'STATE.json',pre.STATE_PIN)
 proof=ns.install_adapter(pre,m,b,origin,journal,proc,base,original_api)
 check('frozen admission transport release functions unchanged',all(getattr(b,n) is v for n,v in preserved.items()))
 check('Phone command wire lock installed implementations unchanged',all(getattr(b.Phone,n) is v for n,v in methods.items()))
 check('original source hash stays fixed',ns.sha(base)==m.BASE_PIN['sha256'])
 args=ns.parser().parse_args(['create-cleanup-ui-once'])
 ui=m.create_state(b,args,m.read_policy(),pre.ENTRY_PIN[1])
 ui.update(cleanup_control_schema=ns.SCHEMA,original_state_ref=ns.ref(pre.SESSION/'STATE.json'),cleanup_control_source=ns.ref(SOURCE),
  cleanup_original_task=pre.TASK,cleanup_original_generation=pre.GEN)
 ns.check_control(m,ui,pre.SESSION/'STATE.json')
 check('new UI domain has no Open no model and its own clock',not ui.get('explicit_readonly_attempt') and ui['host_started_monotonic']!=origin['host_started_monotonic'] and ui['model_inference_authorized'] is False)
 old=ns.shadow(origin,ui)
 check('original context exact before recover',old==origin)
 fake_control={'recover':{'qualification_only':True}}
 ui2=copy.deepcopy(ui);ui2['readonly_controls']=fake_control
 old2=ns.shadow(origin,ui2);removed=old2.pop('readonly_controls')
 check('recovery bookkeeping never changes original intent scope lease outer identity',old2==origin and removed==fake_control)
 check('original state bytes never changed',ns.raw(pre.SESSION/'STATE.json',pre.STATE_PIN)==original_raw)
 for key,value in [('explicit_readonly_attempt',origin['explicit_readonly_attempt']),('start_attempted',True),('cleanup_original_task','x'),('cleanup_original_generation','x'),('wireless_endpoint','127.0.0.1:5555'),('phone_boot','x'),('hardware_serial','x'),('readonly_controls',{'stop':{}})]:
  bad=copy.deepcopy(ui);bad[key]=value
  refused('new UI rejects '+key,lambda bad=bad:ns.check_control(m,bad,pre.SESSION/'STATE.json'))
 base_control=b.general_json(b.read_reference(origin['idle_subject_at_create']))
 obs={'control':base_control,'markers':{'explicit_readonly_v2':{}},'explicit_readonly':origin['explicit_readonly_last_observation']}
 ns.pending_control_record(obs)
 check('actual pending original journal is not relabeled idle',obs['explicit_readonly']['cleanup_known'] is False)
 for label,modify in [('foreign marker',lambda d:d['markers'].update(other={})),('different task',lambda d:d['explicit_readonly'].update(task_id='x')),('different once',lambda d:d['explicit_readonly'].update(once_id='x')),('running other controller',lambda d:d['control'].update(running=True)),('already cleaned',lambda d:d['explicit_readonly'].update(cleanup_known=True))]:
  bad=copy.deepcopy(obs);modify(bad);refused(label,lambda bad=bad:ns.pending_control_record(bad))
 workers=b.main_worker_census(b.read_reference(proc['ps']).decode('utf-8','strict'),ui,require_owned_helper=False)
 check('actual complete ps has exactly original retained three',set(r['pid'] for r in workers['busy'])=={16335,16343,16344})
 ns.require_expected_workers(workers,ui,proc)
 for label,key,value in [('foreign worker pid','pid',99999),('foreign uid','uid',2000),('foreign ppid','ppid',1),('changed full command','argv','app_process /system/bin org.unknown')]:
  bad=copy.deepcopy(workers);bad['busy'][0][key]=value
  refused(label,lambda bad=bad:ns.require_expected_workers(bad,ui,proc))
 bad=copy.deepcopy(workers);bad['ambient_apps'].append({'classification':'UNKNOWN'})
 refused('unknown internal worker remains blocked',lambda:ns.require_expected_workers(bad,ui,proc))
 a=ns.parser().parse_args(['recover-original-once']);a.text=ns.RECOVER
 check('only exact ordinary recovery control accepted',b.readonly_ui_admission(obs,ui,{'text':ns.RECOVER},a)=='recover')
 for text in ('Start','停止','后台打开一次','选择应用','清理上一次通用任务'):
  aa=copy.deepcopy(a);aa.text=text
  refused('UI forbids '+text,lambda aa=aa,text=text:b.readonly_ui_admission(obs,ui,{'text':text},aa))
 aa=copy.deepcopy(a);aa.start_task=True
 refused('Start flag forbidden',lambda:b.readonly_ui_admission(obs,ui,{'text':ns.RECOVER},aa))
 refused('recovery once already armed',lambda:b.readonly_ui_admission(obs,ui2,{'text':ns.RECOVER},a))
 for name in ('prepare','recheck','arm','mark_dispatch','mark_ack'):
  refused('new Open '+name+' unavailable',lambda name=name:getattr(b.explicit_readonly_api(),name)())
 # The wrapper retains the frozen create() raw-control filename contract.
 pre2,m2,b2,origin2,journal2,proc2,base2,api2=ns.load()
 control_dir=ROOT/'control-filename-fixture';control_dir.mkdir(mode=0o700)
 raw_control=b.read_reference(origin['idle_subject_at_create'])
 def ordinary_observation_fixture(phone,out,label):
  path=out/(label+'-control.json');ns.putnew(path,raw_control)
  return {'control':b.general_json(raw_control),'markers':{},'files':{'control':ns.ref(path)}}
 b2.app_observation=ordinary_observation_fixture
 api2.collect=lambda phone,state,out,label,ctx:copy.deepcopy(origin['explicit_readonly_last_observation'])
 ns.install_adapter(pre2,m2,b2,origin2,journal2,proc2,base2,api2)
 observed=b2.app_observation(types.SimpleNamespace(state=ui),control_dir,'before-create')
 check('new wrapper supplies original create raw-control filename with identical bytes',(control_dir/'before-create-control.json').read_bytes()==raw_control and (control_dir/'before-create-other-domains-control.json').read_bytes()==raw_control)
 check('original observation control file reference is preserved',observed['files']['control']==ns.ref(control_dir/'before-create-other-domains-control.json'))
 # Execute the actual adapted scroll_main, stubbing only phone/read dependencies.
 # Its original exact AX predicate, four-coordinate planner, reviewed SHA,
 # fresh-frame comparison and final-AX deadline run unchanged.
 scroll_dir=ROOT/'scroll-fixture';scroll_dir.mkdir(mode=0o700)
 fixture_state=copy.deepcopy(ui);fixture_state.update(display_id=2099,generation='a267aa8b-6379-4a5f-a24a-a63fdb6e71cd',task={'task_id':9001})
 fixture_state['host_started_monotonic']=b.time.monotonic()
 def node(cls,box,**values):
  return dict({'class':cls,'bounds':box,'package':b.PKG,'visible':True,'enabled':True,
   'clickable':False,'editable':False,'scrollable':False,'checkable':False,'children':[]},**values)
 anchor=node('android.widget.TextView','48 680 672 780',text='恢复检查说明',id='anchor',window_id=88)
 content=node('android.widget.LinearLayout','24 100 696 1100',children=[anchor])
 scroller=node('android.widget.ScrollView','24 100 696 1100',id='scroll',scrollable=True,children=[content])
 start=node('android.widget.Button','24 1140 336 1240',text='开始任务',clickable=True)
 stop=node('android.widget.Button','384 1140 696 1240',text='停止',clickable=True,enabled=False)
 buttons=node('android.widget.LinearLayout','24 1140 696 1240',children=[start,stop])
 ax={'windows':[{'id':88,'display_id':2099,'focused':True,'active':True,'title':'Hepta',
  'root':node('android.widget.LinearLayout','0 0 720 1280',children=[scroller,buttons])}]}
 axpath=scroll_dir/'observation.json';ns.putnew(axpath,ns.encode(ax))
 frame=scroll_dir/'frame.png';ns.putnew(frame,b'HOST fixture only, not a phone screenshot')
 receipt={k:fixture_state[k] for k in ('session_id','generation','display_id','task','apk_sha256')}
 receipt.update(observed_host_monotonic=b.time.monotonic(),observation=ns.ref(axpath),frame=ns.ref(frame))
 receiptpath=scroll_dir/'INSPECTION.json';ns.putnew(receiptpath,ns.encode(receipt))
 fixture_state['latest_inspection']=ns.ref(receiptpath)
 argv=['scroll-main','--inspection',str(receiptpath),'--frame-sha256',ns.ref(frame)['sha256'],
  '--direction','forward','--viewport-bounds','24 100 696 1100','--anchor-text','恢复检查说明',
  '--anchor-bounds','48 680 672 780','--x','360','--y','740','--end-x','360','--end-y','500']
 scroll_args=ns.parser().parse_args(argv)
 check('all four reviewed coordinates survive CLI',tuple(getattr(scroll_args,k) for k in ('x','y','end_x','end_y'))==(360,740,360,500))
 read_calls=[];prepared=[]
 b.focused=lambda ob,st:[] # owner/session fixture only; live owner gate is preserved in production.
 b.physical=lambda phone,out,label:(read_calls.append(label) or {'tasks':{}})
 b.bind_task=lambda snapshot,state:None
 b.app_observation=lambda phone,out,label:copy.deepcopy(obs)
 b.require_main_workers=lambda *a,**kw:read_calls.append('exact-worker-fixture')
 b.inspect=lambda phone,state,out:ns.ref(receiptpath)
 b.live=lambda *a,**kw:read_calls.append('original-live-gate-fixture')
 b.p.observe=lambda *a,**kw:copy.deepcopy(ax)
 b.persist=lambda path,state:prepared.append(copy.deepcopy(state))
 class BeforeWire(Exception):pass
 class NoPhone:
  state=fixture_state
  def command(self,cmd,label,**kw):
   check('actual scroll prepares only exact owned display swipe',cmd==['input','-d','2099','swipe','360','740','360','500','250'] and label=='ordinary-main-scroll')
   check('actual scroll retains original final 1.5 second input gate',kw=={'timeout':1.5} and b.time.monotonic()<self.input_deadline)
   raise BeforeWire()
 phone=NoPhone()
 missing=copy.deepcopy(scroll_args);missing.end_x=None;missing.end_y=None
 try:b.scroll_main(phone,fixture_state,scroll_dir,scroll_dir,missing)
 except ValueError as error:check('actual original four-integer guard reproduces missing-coordinate failure',str(error)=='integer coordinates required' and read_calls==[])
 else:raise AssertionError('missing endpoint unexpectedly accepted')
 try:b.scroll_main(phone,fixture_state,scroll_dir,scroll_dir,scroll_args)
 except BeforeWire:pass
 else:raise AssertionError('mock gate was not reached')
 check('actual scroll consumes exactly one reviewed inspection before wire',len(prepared)==1 and prepared[0]['used_inspections']==[ns.ref(receiptpath)['sha256']] and prepared[0]['latest_inspection'] is None and prepared[0]['hepta_ui_inputs']==0)
 target=b.selected_main_scroll(ax,fixture_state,scroll_args.viewport_bounds,scroll_args.anchor_text,scroll_args.anchor_bounds)
 for label,ss,xx,yy,ex,ey in [('physical display',dict(fixture_state,display_id=0),360,740,360,500),('outside viewport',fixture_state,360,740,360,0),('direction mismatch',fixture_state,360,740,360,900)]:
  refused('original scroll rejects '+label,lambda ss=ss,xx=xx,yy=yy,ex=ex,ey=ey:b.main_swipe_command(ss,target,'forward',xx,yy,ex,ey))
 check('new session remains absent throughout HOST qualification',not ns.SESSION.exists())
 diffs=[]
 for name,adapted in b._cleanup_adapter_sources.items():
  original=m.function_source(base,name)
  compile(adapted,'qualified-adapted-'+name,'exec')
  diffs.extend(difflib.unified_diff(original.splitlines(True),adapted.splitlines(True),fromfile='frozen032/'+name,tofile='cleanup-only/'+name))
 (ROOT/'ADAPTATION-DIFF.diff').write_text(''.join(diffs))
 report.update(passed=True,source=digest(SOURCE),original_state=ns.ref(pre.SESSION/'STATE.json'),adaptation_diff=digest(ROOT/'ADAPTATION-DIFF.diff'),preservation=proof,
  source_functions={name:{'bytes':len(src.encode()),'sha256':ns.sha(src.encode())} for name,src in b._cleanup_adapter_sources.items()},
  phone_qualification=False,recovery_dispatched=False,coordinate_fixture_uses_mocked_owner_reads=True,coordinate_fixture_stops_before_transport=True)
except BaseException as e:
 report.update(error=type(e).__name__+': '+str(e),traceback=traceback.format_exc())
report['check_count']=len(report['checks']);report['expected_refusal_count']=len(report['expected_refusals'])
path=ROOT/'HOST-QUALIFICATION.json'
if path.exists():raise RuntimeError('qualification result already exists')
ns.putnew(path,ns.encode(report))
print(json.dumps({'result':digest(path),'passed':report['passed'],'checks':report['check_count'],'expected_refusals':report['expected_refusal_count'],'error':report.get('error'),'phone_calls':0}))
sys.exit(0 if report['passed'] else 1)
