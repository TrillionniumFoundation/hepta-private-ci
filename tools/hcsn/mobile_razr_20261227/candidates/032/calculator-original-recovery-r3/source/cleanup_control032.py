#!/usr/bin/env python3
"""Exact Calculator032 cleanup UI. New UI lease; immutable original task and RecoveryPermit."""
import argparse,copy,fcntl,hashlib,json,os,re,shlex,stat,sys,time,traceback,types,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parent
CANONICAL=Path('/home/qq/hepta-razr-d1b5e200-controller032-cleanup-d67-r1/source-r3')
SESSION=CANONICAL/'control'
PREF=Path('/home/qq/hepta-razr-d1b5e200-controller032-readonly-r1/calculator-recovery-preflight-r3/observe_calculator032_r3.py')
PREF_PIN=(16482,'55a8c4f78d00f1042c22eff182db41a0d9695a6bf2315fb0d47d2c58fcbe9634')
OBS=PREF.parent/'observation-1798860082961856524'
PROC_PIN=(9748,'f576ed606989c497088d9d7664d3711463157d973fd9787d0c85bd23b602d070')
ORIGINAL_RESULT_PIN=(5868,'e9d40cbbdfc466ec8129c6b684c958fd9ad44b8cfee7b2962f5d1659a813a745')
DEX=Path('/home/qq/hepta-razr-daf91a-20261231/release022/controller568766026-r1/controller/probe.dex')
SCHEMA='hepta.calculator032.original-owner-cleanup-control.v1'
RECOVER='清理所选应用后台空间'
def need(v,s):
 if not v:raise RuntimeError('CALCULATOR032_CLEANUP_UI: '+s)
def sha(b):return hashlib.sha256(b).hexdigest()
def raw(path,pin=None,limit=24*1024*1024):
 p=Path(path);a=p.lstat()
 need(p.is_absolute()and p.resolve()==p and stat.S_ISREG(a.st_mode)and a.st_nlink==1 and a.st_size<=limit,'REGULAR_FILE')
 data=p.read_bytes();z=p.lstat()
 need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns),'STABLE_FILE')
 need(pin is None or (len(data),sha(data))==pin,'EXACT_PIN');return data
def ref(path):
 data=raw(path);return {'path':str(path),'bytes':len(data),'sha256':sha(data)}
def encode(value):return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
def putnew(path,data):
 fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,'wb')as h:h.write(data);h.flush();os.fsync(h.fileno())
 fd=os.open(Path(path).parent,os.O_DIRECTORY|os.O_RDONLY)
 try:os.fsync(fd)
 finally:os.close(fd)
def module(path,data,name):
 m=types.ModuleType(name);m.__file__=str(path);exec(compile(data,str(path),'exec'),m.__dict__);return m
def load():
 need(ROOT==CANONICAL,'NEW_CANONICAL_DOMAIN')
 for prior in ('source-r1','source-r2'):
  old=CANONICAL.parent/prior/'control'
  need(not old.exists()and not old.is_symlink(),'NO_REPLACEMENT_OF_PRIOR_CONTROL_ATTEMPT')
 raw(CANONICAL.parent/'source-r2'/'cleanup_control032.py',(25216,'e2d95b3db43534de436e8d6bec918d9a851b289ec4070bfddb0bfae04be42d45'))
 raw(CANONICAL.parent/'source-r2'/'HOST-QUALIFICATION.json',(4738,'aab80ed78dae304544f75e68204cac59cae7a17418102760dc622928b0e1f59d'))
 pre=module(PREF,raw(PREF,PREF_PIN),'exact_calculator032_read_source')
 m,b,original,journal=pre.prepare()
 failed=pre.parse(raw(OBS/'RESULT.json',ORIGINAL_RESULT_PIN))
 need(failed.get('observation_complete')is False and failed.get('cleanup_known')is False
  and failed.get('error')=='RuntimeError: fresh whole census still has unknown/busy processes'
  and len(failed.get('waves',[]))==2,'ORIGINAL_PARTIAL_OBSERVATION_NOT_RECLASSIFIED')
 proc=pre.parse(raw(OBS/'wave1-parsed.json',PROC_PIN))
 need([x['pid']for x in proc['original_owner_observations']]==[16335,16343,16344],'ORIGINAL_OWNER_CHAIN')
 expected={r['pid']:r for r in proc['original_owner_observations']}
 need(expected[16344]['start_ticks']==95352323 and expected[16344]['uids']==[0]*4
  and expected[16344]['broker_class_argument']is True and expected[16344]['argv_sha256']=='01bba7b01df95ff49b5a5e6bf5b18665f061d1baf2f3f5b6a8b4cfa61807235e','ORIGINAL_BROKER')
 need(raw(DEX,(111940,b.DEX_SHA)),'ORIGINAL_HELPER_DEX')
 base_raw=raw(m.BASE,(m.BASE_PIN['bytes'],m.BASE_PIN['sha256']))
 original_api=b.explicit_readonly_api()
 return pre,m,b,original,journal,proc,base_raw,original_api
def check_control(m,ui,original):
 m.require_state(ui,m.read_policy(),m.sha(m.regular(Path(m.__file__),262144)))
 need(ui.get('cleanup_control_schema')==SCHEMA and ui.get('original_state_ref')==ref(original)
  and ui.get('cleanup_control_source')==ref(Path(__file__)),'EXACT_NEW_CONTROL_BINDING')
 need(not ui.get('explicit_readonly_attempt') and not ui.get('start_attempted')
  and set(ui.get('readonly_controls',{}))<= {'recover'},'NO_ADOPTED_OPEN_OR_BUSINESS_AUTHORITY')
 need(ui.get('cleanup_original_task')=='d67be830b9f74c21b53f85d96575b074'
  and ui.get('cleanup_original_generation')=='a267aa8b-6379-4a5f-a24a-a63fdb6e71cd','ONLY_ORIGINAL_TASK')
def shadow(original,ui):
 result=copy.deepcopy(original)
 need(not result.get('readonly_controls'),'ORIGINAL_CONTEXT_HAS_NO_RECOVERY_ATTEMPT')
 if ui.get('readonly_controls'):result['readonly_controls']=copy.deepcopy(ui['readonly_controls'])
 return result
def pending_control_record(observation):
 c=observation.get('control')
 need(type(c)is dict and all(c.get(k)is False for k in ('running','pending','blocked'))
  and c.get('cleanup_known')is True and c.get('background_lease_unreleased')is not True
  and c.get('web_helper_lease_unreleased')is not True,'OTHER_CONTROLLER_DOMAIN_MUST_BE_IDLE')
 need(set(observation.get('markers',{}))=={'explicit_readonly_v2'},'ONLY_ORIGINAL_READONLY_BARRIER')
 e=observation.get('explicit_readonly')
 need(type(e)is dict and e.get('task_id')=='d67be830b9f74c21b53f85d96575b074'
  and e.get('once_id')=='24409aac7e32bf053600e2f3b9d66246fbda6eaaee865c3ec1ef3c25273955fb'
  and e.get('cleanup_known')is False,'EXPECTED_PENDING_TASK_NOT_IDLE')
 return c
def require_expected_workers(value,ui,proc):
 expected={r['pid']:r for r in proc['selected_ps_rows']}
 rows=value.get('busy')
 need(type(rows)is list,'COMPLETE_WORKER_CLASSIFICATION')
 for r in rows:
  e=expected.get(r.get('pid'));need(e is not None and r.get('uid')==e['uid']and r.get('ppid')==e['ppid']
   and r.get('argv')==e['argv_text'],'NO_FOREIGN_BUSY_WORKER')
 need(all(r.get('classification')=='MAGISK_NOTIFY_DATA_ONLY'for r in value.get('ambient_apps',[])),'NO_UNKNOWN_INTERNAL_WORKER')
 return {'retained_original_busy_pids':[r['pid']for r in rows],
  'old_task_not_reported_idle':True,'foreign_busy_workers':False}
def install_adapter(pre,m,b,origin,journal,proc,base_raw,original_api):
 source_ref=ref(Path(__file__))
 def origin_copy(ui):return shadow(origin,ui)
 class OriginalRecoveryBridge:
  def __getattr__(self,name):return getattr(original_api,name)
  def prepare(self,*a,**k):need(False,'NO_NEW_READONLY_REQUEST')
  recheck=prepare;arm=prepare;mark_dispatch=prepare;mark_ack=prepare
  def collect(self,phone,ui,out,label,api):
   value=original_api.collect(phone,origin_copy(ui),out,label,api)
   ui['cleanup_original_observation']=value
   return value
  def reconcile(self,observation,ui):return original_api.reconcile(observation,origin_copy(ui))
  def require_release(self,observation,ui):return original_api.require_release(observation,origin_copy(ui))
 bridge=OriginalRecoveryBridge()
 original_observation=b.app_observation
 def app_observation(phone,out,label):
  value=original_observation(phone,out,label+'-other-domains')
  e=bridge.collect(phone,phone.state,out,label,b.explicit_readonly_context())
  value['explicit_readonly']=e
  # Preserve the exact existing control bytes under the original create() filename.
  control_ref=value.get('files',{}).get('control')
  if control_ref is not None:putnew(out/(label+'-control.json'),b.read_reference(control_ref))
  if e.get('cleanup_known')is not True:
   value['markers']['explicit_readonly_v2']={'task_id':e.get('task_id'),'once_id':e.get('once_id'),
    'phase':e.get('phase'),'inner_cleanup_known':False,'original_context_ref':ref(pre.SESSION/'STATE.json')}
  b.put(out/(label+'-summary.json'),b.encoded(value));return value
 b.explicit_readonly_api=lambda:bridge
 b.app_observation=app_observation
 def control_subject(phone,ui,observation,out,label,action):
  need(action=='recover'and not ui.get('readonly_controls'),'ONLY_UNCONSUMED_ORIGINAL_RECOVER')
  return original_api.control_subject(phone,origin_copy(ui),observation,out,label,action)
 b.readonly_control_subject=control_subject
 def ui_admission(observation,ui,node,args):
  need(args.start_task is False and args.stop_task is False and args.owner_task_ui is False
   and args.text==node.get('text')==RECOVER,'RECOVERY_BUTTON_ONLY')
  need(not ui.get('readonly_controls'),'RECOVERY_ALREADY_ARMED');return 'recover'
 b.readonly_ui_admission=ui_admission
 # The old classifier and all NUL typed-notification limits are retained.
 # This isolated pending-owner domain admits only the exact already observed chain.
 complete=m.function_source(base_raw,'complete_process_census')
 old="        need(not now['busy'], 'fresh whole census still has unknown/busy processes')"
 new="        cleanup_expected_workers(now, phone.state)"
 need(complete.count(old)==1,'EXACT_COMPLETE_CENSUS_ADMISSION_SITE')
 b.cleanup_expected_workers=lambda value,ui:require_expected_workers(value,ui,proc)
 exec(compile(complete.replace(old,new),str(m.BASE)+'#exact-pending-owner-domain','exec'),b.__dict__)
 def require_pending(observation,ui):
  pending_control_record(observation)
  e=observation['explicit_readonly'];f=e.get('files',{}).get('active_before',{}).get('file')
  need(type(f)is dict and (f.get('bytes'),f.get('sha256'))==pre.JOURNAL_PIN,'SAME_ORIGINAL_PENDING_BYTES')
 b.cleanup_original_pending=require_pending
 b.cleanup_original_busy_census=lambda phone,ui,out,before:pending_census(pre,m,b,origin,journal,proc,original_api,phone,ui,out,before)
 create=m.function_source(base_raw,'create')
 replacements=[
  ('def create(phone, state, out, session, dex):','def create_cleanup_control(phone, state, out, session, dex):'),
  ('    require_idle(before_app)','    cleanup_original_pending(before_app, state)'),
  ("    _, processes = phone.command(['ps', '-A', '-o', 'PID,ARGS'], 'before-helper-processes')\n    need(not any(name in processes.decode() for name in BUSY), 'model/broker/display helper currently active')\n    precreate_busy_domain_census(phone, state, out, before)",
   '    cleanup_original_busy_census(phone, state, out, before)'),
  ("state['idle_subject_at_create']","state['other_control_record_at_create']"),
  ('    require_idle(app)','    cleanup_original_pending(app, state)'),
  ("    state['status'] = 'AWAITING_ORDINARY_UI_CONFIG_OR_START'","    state['status'] = 'ORIGINAL_RECOVERY_UI_READY'")]
 for old,new in replacements:
  need(create.count(old)==(2 if old=="state['idle_subject_at_create']"else 1),'EXACT_CLEANUP_CREATE_DELTA:'+old)
  create=create.replace(old,new)
 exec(compile(create,str(m.BASE)+'#cleanup-control-only-create','exec'),b.__dict__)
 scroll=m.function_source(base_raw,'scroll_main')
 # Scrolling changes only this new Hepta recovery page; original gestures/deadlines remain.
 n=scroll.count('require_idle(');need(n==3,'EXACT_SCROLL_IDLE_SITES')
 for expression in ('prior','latest','app'):
  old='require_idle('+expression+')';need(scroll.count(old)==1,'EXACT_SCROLL_PENDING_SITE')
  scroll=scroll.replace(old,'cleanup_original_pending('+expression+', state)')
 need('require_idle('not in scroll,'ONLY_EXPECTED_SCROLL_PREDICATES')
 exec(compile(scroll,str(m.BASE)+'#original-cleanup-ui-scroll','exec'),b.__dict__)
 workers=m.function_source(base_raw,'require_main_workers')
 old="    need(not value['busy'], 'native/broker/external diagnostic worker is active')"
 need(workers.count(old)==1,'EXACT_MAIN_WORKER_ADMISSION_SITE')
 workers_adapted=workers.replace(old,'    cleanup_expected_workers(value, state)')
 exec(compile(workers_adapted,str(m.BASE)+'#exact-retained-owner-scroll','exec'),b.__dict__)
 b._cleanup_adapter_sources={'complete_process_census':complete.replace("        need(not now['busy'], 'fresh whole census still has unknown/busy processes')",'        cleanup_expected_workers(now, phone.state)'),
  'create':create,'scroll_main':scroll,'require_main_workers':workers_adapted}
 original_phone=b.Phone
 class CleanupPhone(original_phone):
  def allow(self,cmd):
   check_control(m,self.state,pre.SESSION/'STATE.json')
   if cmd and cmd[0]=='input':
    row=self.state.get('last_input',{})
    need(cmd[:3]==['input','-d',str(self.state.get('display_id'))]and self.state['display_id']>1,'OWNED_NONPHYSICAL_INPUT')
    if len(cmd)>3 and cmd[3]=='tap':
     need(row.get('readonly_ui_kind')=='recover'and row.get('target',{}).get('text')==RECOVER,'NO_OPEN_OR_SELECTOR_OR_START')
    else:
     need(len(cmd)>3 and cmd[3]=='swipe'and row.get('kind')=='HEPTA_MAIN_DIAGNOSTIC_SCROLL'
      and not self.state.get('readonly_controls'),'RECOVERY_PAGE_SCROLL_ONLY')
   return super().allow(cmd)
 b.Phone=CleanupPhone
 return {'create_delta':replacements,'scroll_idle_predicates':n,'base_source':ref(m.BASE),'original_classifiers_retained':True,
  'only_classifier_admission_delta':'fresh complete census may retain only exact old Calculator owner chain'}
def pending_census(pre,m,b,origin,journal,proc,original_api,phone,ui,out,before):
 need(phone.outer_display is None and not ui.get('helper_launch_attempted')and not ui.get('generation'),'BEFORE_NEW_HELPER_ONLY')
 phone.lock_check();directory=out/'original-pending-busy-domains';directory.mkdir(mode=0o700)
 namespace={'__name__':'exact_pending_other_domains','PKG':b.PKG,'USERS':{0:10481,10:1010481},
  'PREFERENCES':('files/model/runtime-config.json','shared_prefs/background-ui-choice-v1.xml','shared_prefs/background-auto-targets-v1.xml','shared_prefs/general-app-ui-v1.xml'),
  'hashlib':hashlib,'json':json,'pathlib':__import__('pathlib'),'re':re,'shlex':shlex,'time':time,'out':directory,
  'r':{'physical_baseline':before['physical']},'observation':b.p,'power_parser':b.p.physical_power,
  'digest':lambda p:sha(raw(p)),'original':{'main_worker_census':b.main_worker_census,'require_idle':b.require_idle,'general_json':b.general_json}}
 guard=b.read_reference(b._PRECREATE_BUSY_GUARD);exec(compile(guard,b._PRECREATE_BUSY_GUARD['path'],'exec'),namespace)
 end=ui['host_started_monotonic']+900
 fixed={('pm','list','packages','-U',b.PKG),('pm','list','packages','--user','0','-U',b.PKG),
  ('pm','list','packages','--user','10','-U',b.PKG),('ps','-A','-o','UID,PID,NAME')}
 def call(label,args,required=True):
  need(re.fullmatch(r'pending-domain(?:-[a-z0-9]+)*',label),'FIXED_PENDING_CENSUS_LABEL')
  cmd=args
  if len(args)==5 and args[:4]==['run-as',b.PKG,'sh','-c']:
   need(required is False,'PRIVATE_READ');phone.scripts.add(args[4])
  elif len(args)==7 and args[:6]==['run-as',b.PKG,'--user','10','sh','-c']:
   need(required is False,'PROFILE_PRIVATE_READ');script=shlex.join(args);phone.scripts.add(script);cmd=['sh','-c',script]
  elif args==['sh','-c',namespace['SERVICES_COMMAND']]:phone.scripts.add(args[2])
  else:need(tuple(args)in fixed and required is True,'ONLY_FIXED_OTHER_DOMAIN_READ')
  left=end-time.monotonic();need(left>0,'NEW_UI_ORIGINAL_CREATE_DEADLINE')
  code,data=phone.command(cmd,label,timeout=min(20,left),allowed=(0,)if required else(0,40))
  putnew(directory/(label+'.stdout'),data);return data.decode('utf-8','strict').strip(),code
 namespace['call']=call;namespace['scoped_users']('pending-domain')
 def markers(stage):
  found={}
  for user in (0,10):
   for index,path in enumerate(namespace['MARKERS']):
    data=namespace['optional_private'](user,path,'pending-domain-'+stage+'-u'+str(user)+'-m'+str(index))
    if user==0 and path=='files/explicit-readonly.active.v2.json':
     need(data is not None and (len(data),sha(data))==pre.JOURNAL_PIN,'EXACT_EXPECTED_PENDING_BARRIER')
     found[str(user)+':'+path]={'bytes':len(data),'sha256':sha(data),'not_idle':True}
    else:need(data is None,'FOREIGN_ACTIVE_OR_INTERRUPTION_MARKER')
   data=namespace['optional_private'](user,'files/control-session.json','pending-domain-'+stage+'-u'+str(user)+'-control')
   if data is not None:
    c=b.general_json(data)
    need(all(c.get(k)is False for k in ('running','pending','blocked'))and c.get('cleanup_known')is True
     and c.get('background_lease_unreleased')is not True and c.get('web_helper_lease_unreleased')is not True,'FOREIGN_CONTROL_NOT_IDLE')
  return found
 first=markers('first')
 # Existing dedicated target is the sole permitted nonphysical resource.
 actual=b.p.physical_power.parse_snapshot(raw(out/'before-create-displays.txt').decode(),raw(out/'before-create-power.txt').decode())
 need(set(actual['displays'])=={'0','1','1059'} or set(actual['displays'])=={0,1,1059},'ONLY_ORIGINAL_PENDING_DISPLAY')
 inner=actual['displays'].get(1059,actual['displays'].get('1059'))
 need(inner['type']=='VIRTUAL'and inner['group_id']==2 and inner['unique_id']=='virtual:com.android.shell,0,hepta-bg-a267aa8b-6379-4a5f-a24a-a63fdb6e71cd,1056','ORIGINAL_INNER_DISPLAY_IDENTITY')
 tasks=before['tasks'];nonphysical=[t for t in tasks['live_tasks'].values()if t['display_id']not in (0,1)]
 need({t['task_id']for t in nonphysical}=={1345,3875}and all(t['display_id']==1059 for t in nonphysical),'ONLY_ORIGINAL_ROOT_AND_LEAF')
 root=next(t for t in nonphysical if t['task_id']==1345);leaf=next(t for t in nonphysical if t['task_id']==3875)
 need(root['dump_task_token']=='d5a3fd8'and root['user_id']==0 and root['parent_task_id']is None
  and leaf['dump_task_token']=='d97d2d3'and leaf['parent_task_id']==1345 and leaf['user_id']==10
  and len(leaf['activities'])==1 and leaf['activities'][0]['dump_activity_token']=='18811812'
  and leaf['activities'][0]['component']=='com.motorola.cn.calculator/com.motorola.cn.calculator.Calculator','ORIGINAL_LIVE_TASK_LABELS')
 # Reuse the bounded original raw /proc observer; compare all original kernel identities.
 process_ref=pre.processes(m,b,phone,origin,directory,'original-owner')
 process_value=pre.parse(b.read_reference(process_ref))
 expected={r['pid']:r for r in proc['original_owner_observations']};current=process_value['original_owner_observations']
 need({r['pid']for r in current}==set(expected),'SAME_COMPLETE_ORIGINAL_OWNER_CHAIN')
 for r in current:
  e=expected[r['pid']]
  need(r.get('present')is True and all(r[k]==e[k]for k in ('pid','ppid','start_ticks','uids','directory_identity','argv_sha256','argv_bytes','argv_count','generation_visible','broker_class_argument')),'ORIGINAL_KERNEL_OWNER_UNCHANGED')
 ps=raw(process_value['ps']['path']);worker=b.main_worker_census(ps.decode(),ui,require_owned_helper=False)
 need(worker['owned_helper']is None,'NO_PREEXISTING_CONTROL_HELPER');worker_proof=require_expected_workers(worker,ui,proc)
 names,_=call('pending-domain-names',['ps','-A','-o','UID,PID,NAME'])
 for line in names.splitlines()[1:]:
  fields=line.split(None,2);need(len(fields)==3,'COMPLETE_PROCESS_NAME_ROW');name=fields[2]
  need(not(name.startswith('org.trillionnium.hepta.')and(':'in name or name.endswith('probe'))),'NO_MODEL_OR_PROBE_PROCESS')
 services=namespace['additional_busy_domain_census']('pending-domain');last=markers('last')
 need(first==last,'PENDING_MARKER_BRACKET');phone.lock_check()
 value={'schema':SCHEMA+'.precreate-census','markers_before':first,'markers_after':last,'users':{0:10481,10:1010481},
  'original_processes':process_ref,'worker_classification':worker_proof,'supplemental_services':services,
  'old_task_declared_idle':False,'business_admission_restored':False,'original_lease_extended':False}
 putnew(directory/'RESULT.json',encode(value));ui['cleanup_pending_admission']=ref(directory/'RESULT.json');return value
def required_recovery_known(b,observation,ui):
 value=observation.get('explicit_readonly')
 need(type(value)is dict and value.get('cleanup_known')is True and value.get('original_recovery_verified')is True
  and value.get('current_absence_verified')is True and value.get('recovery_cleanup_verified')is True,'ORIGINAL_RECOVERY_AND_FRESH_ABSENCE_REQUIRED')
 b.explicit_readonly_api().require_release(observation,ui)
def parser():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('command',choices=('check-host','create-cleanup-ui-once','capture','scroll-main','recover-original-once','release'))
 p.add_argument('--inspection',type=Path);p.add_argument('--frame-sha256')
 p.add_argument('--x',type=int);p.add_argument('--y',type=int);p.add_argument('--node-id')
 p.add_argument('--end-x',type=int);p.add_argument('--end-y',type=int)
 p.add_argument('--direction',choices=('forward','backward'));p.add_argument('--viewport-bounds');p.add_argument('--anchor-text');p.add_argument('--anchor-bounds')
 p.set_defaults(start_task=False,stop_task=False,owner_task_ui=False,business_seconds=90,
  text=None,dialog_title=None,list_bounds=None,target_package='com.motorola.cn.calculator',dex=DEX)
 return p
def main():
 args=parser().parse_args();pre,m,b,origin,journal,proc,base_raw,original_api=load()
 preservation=install_adapter(pre,m,b,origin,journal,proc,base_raw,original_api)
 if args.command=='check-host':
  print(json.dumps({'schema':SCHEMA+'.host-check','passed':True,'phone_calls':0,'source':ref(Path(__file__)),
   'original_state':ref(pre.SESSION/'STATE.json'),'preservation':preservation,'cleanup_known':False}));return 0
 new=args.command=='create-cleanup-ui-once'
 need((not SESSION.exists())if new else SESSION.is_dir(),'SINGLE_NEW_CLEANUP_UI_DOMAIN')
 if new:
  SESSION.mkdir(mode=0o700);ui=m.create_state(b,args,m.read_policy(),pre.ENTRY_PIN[1])
  ui.update(cleanup_control_schema=SCHEMA,original_state_ref=ref(pre.SESSION/'STATE.json'),cleanup_control_source=ref(Path(__file__)),
   cleanup_original_task=pre.TASK,cleanup_original_generation=pre.GEN,status='CREATING_ORIGINAL_CLEANUP_UI')
 else:ui=pre.parse(raw(SESSION/'STATE.json'))
 check_control(m,ui,pre.SESSION/'STATE.json')
 need(ui['host_boot']==Path('/proc/sys/kernel/random/boot_id').read_text().strip(),'SAME_HOST_BOOT')
 out=SESSION/('entry-'+str(time.time_ns())+'-'+args.command);out.mkdir(mode=0o700)
 result={'schema':SCHEMA+'.result','command':args.command,'passed':False,'cleanup_known':False,'phone_target_app_inputs':0,
  'physical_screen_inputs':0,'business_Start_authorized':False,'new_readonly_Open_authorized':False,'original_state_modified':False,'automatic_retry':False}
 fd=None;locked=False
 try:
  a=b.LOCK.lstat();need(stat.S_ISREG(a.st_mode)and a.st_nlink==1 and a.st_uid==a.st_gid==1000 and stat.S_IMODE(a.st_mode)==0o600,'ORIGINAL_LOCK')
  fd=os.open(b.LOCK,os.O_RDWR|os.O_NOFOLLOW);until=min(time.monotonic()+5,ui['host_started_monotonic']+900)
  audit={};b.acquire_operation_lock(fd,a,until,audit);locked=True;result['lock_wait']=audit
  b.operation_lock_identity(fd,a)
  need(time.monotonic()<until and (a.st_dev,a.st_ino)==(os.fstat(fd).st_dev,os.fstat(fd).st_ino),'ORIGINAL_LOCK_DEADLINE_IDENTITY')
  raw(pre.SESSION/'STATE.json',pre.STATE_PIN)
  b.readonly_check(ui);b.activation_api().require_product(ui);b.ordinary_main_mode(ui)
  if not new:b.activation_api().bound(ui,b.helper_api)
  putnew(out/'STATE-BEFORE.json',encode(ui))
  if new:
   putnew(SESSION/'CREATE-INTENT.json',encode({'schema':SCHEMA+'.intent','source':ref(Path(__file__)),'original_state':ref(pre.SESSION/'STATE.json'),'original_lease_extended':False}))
   b.persist(SESSION,ui)
  phone=b.Phone(out,fd,ui);result['installed']=phone.installed()
  if new:result['operation']=b.create_cleanup_control(phone,ui,out,SESSION,DEX)
  elif args.command=='capture':
   before=b.physical(phone,out,'before-capture');b.bind_task(before['tasks'],ui)
   review=out/'review';review.mkdir(mode=0o700);result['inspection']=b.inspect(phone,ui,review)
   after=b.physical(phone,out,'after-capture');b.bind_task(after['tasks'],ui)
   result['app_observation']=b.app_observation(phone,out,'after-capture')
  elif args.command=='scroll-main':
   need(not ui.get('readonly_controls'),'NO_SCROLL_AFTER_RECOVERY_ARMED')
   need(args.inspection and args.frame_sha256 and args.viewport_bounds and args.direction
    and args.anchor_text and args.anchor_bounds,'EXACT_MAIN_SCROLL_REVIEW')
   result['operation']=b.scroll_main(phone,ui,out,SESSION,args)
  elif args.command=='recover-original-once':
   need(not ui.get('readonly_controls'),'RECOVERY_SINGLE_USE')
   need(args.inspection is not None and args.frame_sha256 is not None,'REVIEWED_CAPTURE_REQUIRED')
   receipt=pre.parse(b.read_reference(b.reference(args.inspection)))
   observed=pre.parse(b.read_reference(receipt['observation']))
   nodes=[x for x in b.focused(observed,ui)if x.get('text')==RECOVER and all(x.get(k)is True for k in ('visible','enabled','clickable'))]
   need(len(nodes)==1,'UNIQUE_ENABLED_ORIGINAL_RECOVER_BUTTON')
   match=re.fullmatch(r'(-?\d+) (-?\d+) (-?\d+) (-?\d+)',str(nodes[0]['bounds']));need(match is not None,'REVIEWED_BUTTON_GEOMETRY')
   l,t,r,z=map(int,match.groups());need(0<=l<r<=720 and 0<=t<z<=1280,'OWNED_BUTTON_BOUNDS')
   args.text=RECOVER;args.x=(l+r)//2;args.y=(t+z)//2;args.node_id=nodes[0].get('id')
   if args.node_id=='null':args.node_id=None
   result['operation']=b.tap(phone,ui,out,SESSION,args)
  elif args.command=='release':
   observed=b.app_observation(phone,out,'before-release');required_recovery_known(b,observed,ui)
   result['operation']=b.release(phone,ui,out,SESSION)
  raw(pre.SESSION/'STATE.json',pre.STATE_PIN)
  b.readonly_check(ui);phone.installed()
  value=ui.get('cleanup_original_observation')or{}
  result['cleanup_known']=value.get('cleanup_known')is True
  result['passed']=True
 except BaseException as e:
  result['error']=type(e).__name__+': '+str(e);result['traceback']=traceback.format_exc()
 finally:
  try:
   if locked:
    b.persist(SESSION,ui);b.put(out/'STATE-AFTER.json',b.encoded(ui));result['state_after']=ref(out/'STATE-AFTER.json')
  except BaseException as e:
   result['passed']=False;result['persistence_error']=type(e).__name__+': '+str(e)
  finally:
   if fd is not None:
    if locked:fcntl.flock(fd,fcntl.LOCK_UN)
    os.close(fd)
  result['operation_lock_acquired']=locked
  putnew(out/'RESULT.json',encode(result))
 print(json.dumps({'result':ref(out/'RESULT.json'),'passed':result['passed'],'cleanup_known':result['cleanup_known'],'automatic_retry':False}))
 return 0 if result['passed']else 1
if __name__=='__main__':sys.exit(main())
