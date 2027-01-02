from pathlib import Path
import ast,hashlib,shutil,difflib,json

ROOT=Path(__file__).resolve().parent
old=(ROOT/'calculator032_emergency_candidate.py').read_text()
assert hashlib.sha256(old.encode()).hexdigest()=='35abf47e7c655ad7b55df4ed1f0fe25a297023a5ebcb764aa62d61e07dea327f'
private=r'''def private_namespace(b,state,directory):
 namespace={'__name__':'exact_pending_other_domains','PKG':b.PKG,'USERS':{0:10481,10:1010481},
  'PREFERENCES':('files/model/runtime-config.json','shared_prefs/background-ui-choice-v1.xml','shared_prefs/background-auto-targets-v1.xml','shared_prefs/general-app-ui-v1.xml'),
  'hashlib':hashlib,'json':json,'pathlib':__import__('pathlib'),'re':re,'shlex':shlex,'time':time,'out':directory,
  'r':{'physical_baseline':state['physical_baseline']},'observation':b.p,'power_parser':b.p.physical_power,
  'digest':lambda p:sha(raw(p)),'original':{'main_worker_census':b.main_worker_census,'require_idle':b.require_idle,'general_json':b.general_json}}
 guard=b.read_reference(b._PRECREATE_BUSY_GUARD)
 exec(compile(guard,b._PRECREATE_BUSY_GUARD['path'],'exec'),namespace)
 return namespace

def private_command(b,namespace,label,args,required):
 need(type(required)is bool and re.fullmatch(r'pending-domain(?:-[a-z0-9]+)*',label),'FIXED_PENDING_CENSUS_LABEL')
 fixed={('pm','list','packages','-U',b.PKG),('pm','list','packages','--user','0','-U',b.PKG),
  ('pm','list','packages','--user','10','-U',b.PKG),('ps','-A','-o','UID,PID,NAME')}
 cmd=args;script=None
 if len(args)==5 and args[:4]==['run-as',b.PKG,'sh','-c']:
  need(required is False,'PRIVATE_READ');script=args[4]
 elif len(args)==7 and args[:6]==['run-as',b.PKG,'--user','10','sh','-c']:
  need(required is False,'PROFILE_PRIVATE_READ');script=shlex.join(args);cmd=['sh','-c',script]
 elif args==['sh','-c',namespace['SERVICES_COMMAND']]:
  need(required is True,'COMPLETE_SERVICE_READ');script=args[2]
 else:need(tuple(args)in fixed and required is True,'ONLY_FIXED_OTHER_DOMAIN_READ')
 return cmd,script

def evaluate_private_domains(b,namespace,expect_active,call):
 namespace['call']=call;namespace['scoped_users']('pending-domain')
 def markers(stage):
  found={}
  for user in (0,10):
   for index,path in enumerate(namespace['MARKERS']):
    data=namespace['optional_private'](user,path,'pending-domain-'+stage+'-u'+str(user)+'-m'+str(index))
    if user==0 and path=='files/explicit-readonly.active.v2.json':
     if expect_active:
      need(data is not None and (len(data),sha(data))==(10450,JOURNAL_SHA),'EXACT_EXPECTED_PENDING_BARRIER')
      found[str(user)+':'+path]={'bytes':len(data),'sha256':sha(data),'not_idle':True}
     else:
      need(data is None,'ARCHIVED_ORIGINAL_ACTIVE_MUST_BE_ABSENT')
      found[str(user)+':'+path]={'missing':True}
    else:need(data is None,'FOREIGN_ACTIVE_OR_INTERRUPTION_MARKER')
   data=namespace['optional_private'](user,'files/control-session.json','pending-domain-'+stage+'-u'+str(user)+'-control')
   if data is not None:
    # The frozen original control parser owns this separate domain. The pending
    # Calculator journal is explicitly retained above, never declared idle.
    b.require_idle({'control':b.general_json(data),'markers':{}})
  return found
 first=markers('first')
 names,_=call('pending-domain-names',['ps','-A','-o','UID,PID,NAME'])
 rows=names.splitlines();need(rows and rows[0].split()==['UID','PID','NAME'],'COMPLETE_PROCESS_NAMES_HEADER')
 for line in rows[1:]:
  fields=line.split(None,2);need(len(fields)==3 and re.fullmatch(r'[1-9][0-9]*',fields[1]),'COMPLETE_PROCESS_NAME_ROW');name=fields[2]
  need(not(name.startswith('org.trillionnium.hepta.')and(':'in name or name.endswith('probe'))),'NO_MODEL_OR_PROBE_PROCESS')
 services=namespace['additional_busy_domain_census']('pending-domain');last=markers('last')
 need(first==last,'PENDING_MARKER_BRACKET')
 return {'markers_before':first,'markers_after':last,'supplemental_services':services}

def private_domains(b,phone,state,out,label,expect_active):
 phone.lock_check();directory=out/(label+'-busy-domains');directory.mkdir(mode=0o700)
 namespace=private_namespace(b,state,directory);started=time.monotonic();end=started+60;commands=[]
 def call(label,args,required=True):
  cmd,script=private_command(b,namespace,label,args,required)
  if script is not None:phone.scripts.add(script)
  try:
   left=end-time.monotonic();need(left>0,'BOUNDED_INDEPENDENT_EMERGENCY_ADMISSION_READ')
   code,data=phone.command(cmd,label,timeout=min(20,left),allowed=(0,)if required else(0,40))
  finally:
   if script is not None:phone.scripts.discard(script)
  need(time.monotonic()<end,'INDEPENDENT_ADMISSION_READ_NOT_EXTENDED')
  path=directory/(label+'.stdout');putnew(path,data)
  commands.append(dict(command_refs(out,label),label=label,required=required,raw_copy=ref(path)))
  return data.decode('utf-8','strict').strip(),code
 parsed=evaluate_private_domains(b,namespace,expect_active,call);phone.lock_check();finished=time.monotonic()
 need(finished<end,'COMPLETE_INDEPENDENT_ADMISSION_WINDOW')
 value={'schema':SCHEMA+'.other-domains',**parsed,'users':{0:10481,10:1010481},
  'guard_source':dict(b._PRECREATE_BUSY_GUARD),'commands':commands,
  'observation_window':{'started_host_monotonic':started,'finished_host_monotonic':finished,
    'deadline_host_monotonic':end,'seconds':60,'business_lease_extended':False},
  'old_task_declared_idle':False,'business_admission_restored':False,'original_lease_extended':False}
 value['raw_files']=[ref(path)for path in sorted(directory.iterdir())if path.is_file()]
 putnew(directory/'RESULT.json',encoded(value));value['result']=ref(directory/'RESULT.json');return value

def verify_private_domain(value,expect_active,b,state,w):
 need(value.get('schema')==SCHEMA+'.other-domains'and value.get('old_task_declared_idle')is False
  and value.get('business_admission_restored')is False and value.get('original_lease_extended')is False,'EXACT_OTHER_DOMAIN_SCOPE')
 key='0:files/explicit-readonly.active.v2.json'
 expected={key:({'bytes':10450,'sha256':JOURNAL_SHA,'not_idle':True}if expect_active else{'missing':True})}
 need(value.get('markers_before')==value.get('markers_after')==expected,'SAME_TWO_USER_MARKER_BRACKET')
 original=parse(checkref(value['result']));copy_value=dict(value);copy_value.pop('result')
 need(original==copy_value,'PRIVATE_DOMAIN_SUMMARY_IS_ORIGINAL_RESULT')
 need(value['guard_source']==b._PRECREATE_BUSY_GUARD,'SAME_FROZEN_OTHER_DOMAIN_PARSER')
 window=value['observation_window'];begin=window['started_host_monotonic'];end=window['deadline_host_monotonic'];finish=window['finished_host_monotonic']
 need(all(type(t)in(int,float)and t>=0 for t in(begin,end,finish))and begin<finish<end==begin+60
  and window['seconds']==60 and window['business_lease_extended']is False,'SEPARATE_BOUNDED_MANAGEMENT_READ')
 need(type(value.get('raw_files'))is list and type(value.get('commands'))is list and value['commands'],'COMPLETE_DOMAIN_RAW_REFS')
 raw_values={};raw_refs={};directory=str(Path(value['result']['path']).parent)
 for r in value['raw_files']:
  path=r['path'];need(str(Path(path).parent)==directory and path not in raw_values,'ONE_ORIGINAL_DOMAIN_RAW_FILE')
  raw_values[path]=checkref(r);raw_refs[path]=r
 class RecordedPath:
  def __init__(self,path):self.path=path
  def __truediv__(self,name):return RecordedPath(self.path+'/'+name)
  def __str__(self):return self.path
  def read_bytes(self):need(self.path in raw_values,'ONLY_CAPTURED_PRIVATE_BYTES');return raw_values[self.path]
 namespace=private_namespace(b,state,RecordedPath(directory));cursor=0;used=[];previous=begin
 def call(label,args,required=True):
  nonlocal cursor,previous
  cmd,_=private_command(b,namespace,label,args,required)
  need(cursor<len(value['commands']),'COMPLETE_ORDERED_DOMAIN_COMMANDS')
  record=value['commands'][cursor];cursor+=1
  need(record['label']==label and record['required']is required,'ORIGINAL_DOMAIN_COMMAND_ROLE')
  command=parse(checkref(record['command']));data=checkref(record['stdout']);checkref(record['stderr'])
  expected_argv=w.WIRELESS_ADB+['shell','-T',w.GUARD_PREFIX+'exec '+shlex.join(cmd)]
  need(command['argv']==expected_argv and command['automatic_retry']is False
   and command['exit_code']in((0,)if required else(0,40)),'EXACT_ORIGINAL_DOMAIN_ARGV_AND_EXIT')
  a=command['host_started_monotonic'];z=command['host_finished_monotonic']
  need(type(a)in(int,float)and type(z)in(int,float)and previous<=a<=z<finish,'ORIGINAL_DOMAIN_ORDERED_READ_CLOCKS');previous=z
  path=directory+'/'+label+'.stdout'
  need(path in raw_values and record['raw_copy']==raw_refs[path]and data==raw_values[path]and path not in used,'ORIGINAL_PRIVATE_BYTES_MATCH_COMMAND_STDOUT')
  used.append(path);return data.decode('utf-8','strict').strip(),command['exit_code']
 parsed=evaluate_private_domains(b,namespace,expect_active,call)
 need(cursor==len(value['commands'])and set(used)==set(raw_values),'NO_OMITTED_OR_EXTRA_DOMAIN_READ')
 need(all(encoded(parsed[k])==encoded(value[k])for k in parsed),'REPLAYED_MARKERS_CONTROLS_SERVICES_MATCH')
 result_refs(value)
'''

getter=r'''def getter_stage_scripts(getter,wm):
 need(wm.DEX=='/data/local/tmp/hepta-vd1059-remove-mode-r1/probe.dex','ONLY_FIXED_GETTER_STAGE_PATH')
 binary=checkref(getter['artifact']);need(0<len(binary)<=131072,'BOUNDED_FIXED_GETTER_DEX')
 directory=str(Path(wm.DEX).parent);chunks=[base64.b64encode(binary[i:i+3072]).decode()for i in range(0,len(binary),3072)]
 prefix='set -eu; [ "$(id -u)" = 0 ] || exit 71; '
 scripts=[prefix+'umask 077; mkdir '+shlex.quote(directory)+'; set -C; : > '+shlex.quote(wm.DEX)]
 scripts +=[prefix+'[ ! -L '+shlex.quote(wm.DEX)+' ] || exit 72; printf %s '+shlex.quote(c)+' | base64 -d >> '+shlex.quote(wm.DEX)for c in chunks]
 scripts +=[prefix+'[ ! -L '+shlex.quote(wm.DEX)+' ] || exit 72; chmod 600 '+shlex.quote(wm.DEX)+'; sha256sum '+shlex.quote(wm.DEX)]
 need(all(len(x.encode())<8192 for x in scripts),'SHORT_GETTER_STAGE_WITH_UNCHANGED_NOTIFICATION_LIMIT')
 return scripts

def stage_getter(phone,getter,wm,out):
 scripts=getter_stage_scripts(getter,wm);rows=[]
 for i,script in enumerate(scripts):
  label='stage-getter-'+str(i);_,data=root_call(phone,script,label,20)
  expected=(getter['artifact']['sha256']+'  '+wm.DEX+'\n').encode()if i==len(scripts)-1 else b''
  need(data==expected,'STAGED_GETTER_EXACT_SHA_AND_OUTPUT');rows.append(command_refs(out,label))
 return {'commands':rows,'getter_artifact':getter['artifact'],'short_individual_commands':True,
  'original_census_limit_changed':False,'getter_executed':False}

def verify_getter_stage(value,w,getter,wm):
 scripts=getter_stage_scripts(getter,wm)
 need(value.get('getter_artifact')==getter['artifact']and len(value['commands'])==len(scripts)
  and value.get('getter_executed')is False,'EXACT_GETTER_STAGE_CHAIN')
 for i,(record,script)in enumerate(zip(value['commands'],scripts)):
  c=parse(checkref(record['command']))
  expected=w.WIRELESS_ADB+['shell','-T',w.GUARD_PREFIX+'exec '+shlex.join(['run-as','org.trillionnium.hepta.local','su','-c',script])]
  need(c['argv']==expected and c['exit_code']==0 and c['automatic_retry']is False and checkref(record['stderr'])==b'','ACTUAL_SHORT_GETTER_STAGE_ARGV')
  target=(getter['artifact']['sha256']+'  '+wm.DEX+'\n').encode()if i==len(scripts)-1 else b''
  need(checkref(record['stdout'])==target,'ACTUAL_GETTER_STAGE_STDOUT')
'''

s=old[:old.index('def private_domains(')]+private+'\n'+old[old.index('def stage_scripts('):]
s=s.replace('def read_mode(',getter+'\ndef read_mode(',1)
oldcall="verify_private_domain(value['other_domains_before'],True);verify_private_domain(value['other_domains_after'],True)"
assert s.count(oldcall)==1;s=s.replace(oldcall,"verify_private_domain(value['other_domains_before'],True,b,state,w);verify_private_domain(value['other_domains_after'],True,b,state,w)")
oldcall="verify_private_domain(value['other_domains_before'],True);verify_private_domain(value['other_domains_after'],False)"
assert s.count(oldcall)==1;s=s.replace(oldcall,"verify_private_domain(value['other_domains_before'],True,b,state,w);verify_private_domain(value['other_domains_after'],False,b,state,w)")
s=s.replace("  verify_stage(value['stage'],w,native)","  verify_stage(value['stage'],w,native)") if False else s
assert s.count(" verify_stage(value['stage'],w,native)")==1
s=s.replace(" verify_stage(value['stage'],w,native)"," verify_stage(value['stage'],w,native)\n verify_getter_stage(value['getter_stage'],w,getter,wm)")
oldstage="   result['stage_attempted']=True;result['stage']=stage_native(phone,native,out)"
assert s.count(oldstage)==1
s=s.replace(oldstage,"   result['getter_stage_attempted']=True;result['getter_stage']=stage_getter(phone,getter,wm,out)\n   result['stage_attempted']=True;result['stage']=stage_native(phone,native,out)")
old_validate="def validate_census(x,ps,o,state,after=False):\n d={int(k):v for k,v in x['power']['displays'].items()}\n need(set(d)==({0,1}if after else{0,1,1059}),'FULL_DISPLAY_INVENTORY_AND_BOTH_OUTERS_ABSENT')\n members={int(k):v for k,v in x['power']['members'].items()};groups={int(k)for k in x['power']['groups']}\n need(members==({0:[0],1:[1]}if after else{0:[0],1:[1],2:[1059]})and groups==set(members),'COMPLETE_GROUP_INVENTORY')\n for did,unique in[(0,'local:4630947043778501779'),(1,'local:4630947043778501780')]:\n  need(d[did]['type']=='INTERNAL'and d[did]['display_id']==did and d[did]['unique_id']==unique,'ORIGINAL_PHYSICAL_HARDWARE')\n if not after:need(d[1059]['type']=='VIRTUAL'and d[1059]['group_id']==2 and d[1059]['unique_id']==UNIQUE,'EXACT_RETAINED_VD1059')\n rows=census_processes(ps)\n need(not any(r['pid']in OUTER_PIDS or any(z in r['argv']for z in OUTER_REMOTES)for r in rows),'BOTH_OUTER_HELPERS_CURRENTLY_ABSENT')\n chain=[r for r in rows if r['pid']in CHAIN or GEN in r['argv']or TASK in r['argv']]\n need((not chain)if after else({r['pid']for r in chain}==set(CHAIN)),'CURRENT_ORIGINAL_PROCESS_SET')\n tables=x['tasks'];live=tables['live_tasks']\n if not after:\n  need({r['task_id']for r in live.values()if r['display_id']==1059}==OWNED_IDS,'ONLY_ORIGINAL_ROOT_LEAF_ON_INNER_VD')\n  rec=tables['internal'].get('3875')\n  need(rec is not None and rec['full_uid']==1010383 and rec['root_task_id']==1345 and rec['last_display_id']==1059\n   and rec['base_component']==rec['activity_component']==COMPONENT,'CURRENT_COMPLETE_ORIGINAL_TARGET_RECENT')\n  root=live.get('1345');leaf=live.get('3875')\n  need(root is not None and leaf is not None and root['dump_task_token']=='d5a3fd8'and root['user_id']==0\n   and root['parent_task_id']is None and root['activities']==[],'EXACT_ORIGINAL_ROOT')\n  need(leaf['dump_task_token']=='d97d2d3'and leaf['user_id']==10 and leaf['parent_task_id']==1345\n   and leaf['activities']==[{'dump_activity_token':'18811812','user_id':10,'component':COMPONENT,'task_id':3875}],'EXACT_ORIGINAL_LEAF_ACTIVITY')\n outside={}\n for section in ('live_tasks','internal','visible','hidden'):\n  table=tables[section];need(type(table)is dict,'FULL_TASK_TABLE');kept={}\n  for key,r in table.items():\n   tid=r.get('task_id');need(tid not in(1344,1346)and r.get('display_id')not in(1058,1060)\n    and r.get('last_display_id')not in(1058,1060),'BOTH_CONTROL_DOMAINS_ABSENT')\n   if tid in OWNED_IDS:\n    need(not after and r['dump_task_token']==('d5a3fd8'if tid==1345 else'd97d2d3'),'ONLY_CURRENT_ORIGINAL_TASKS_BEFORE_SIGNAL')\n    if 'display_id'in r:need(r['display_id']==1059,'OWNED_LIVE_TASK_NOT_MOVED')\n    if 'last_display_id'in r:need(r['last_display_id']==1059,'OWNED_RECENT_TASK_NOT_MOVED')\n    if 'user_id'in r:need(r['user_id']==(0 if tid==1345 else 10),'ORIGINAL_TASK_USER')\n    if tid==3875 and 'full_uid'in r:need(r['full_uid']==1010383 and r['root_task_id']==1345 and\n      r['base_component']==r['activity_component']==COMPONENT,'EXACT_CURRENT_TARGET_RECENT')\n    continue\n   need(r.get('display_id')!=1059 and r.get('last_display_id')!=1059,'NO_OTHER_INNER_TASK')\n   names=[r.get('base_component'),r.get('activity_component')]+[a.get('component')for a in r.get('activities',[])]\n   need(not(r.get('user_id')==10 and (r.get('full_uid')==1010383 or\n    any(type(n)is str and n.split('/')[0]==TARGET for n in names))),'TARGET_ONLY_AT_ORIGINAL_LEAF')\n   kept[key]=r\n  outside[section]=kept\n return {'physical':x['physical']['physical_screens'],'physical_displays':{str(k):d[k]for k in(0,1)},'tasks':outside}"
new_validate="def validate_census(x,ps,o,state,after=False):\n d={int(k):v for k,v in x['power']['displays'].items()}\n need(set(d)==({0,1}if after else{0,1,1059}),'FULL_DISPLAY_INVENTORY_AND_BOTH_OUTERS_ABSENT')\n members={int(k):v for k,v in x['power']['members'].items()};groups={int(k)for k in x['power']['groups']}\n need(members==({0:[0],1:[1]}if after else{0:[0],1:[1],2:[1059]})and groups==set(members),'COMPLETE_GROUP_INVENTORY')\n for did,unique in[(0,'local:4630947043778501779'),(1,'local:4630947043778501780')]:\n  need(d[did]['type']=='INTERNAL'and d[did]['display_id']==did and d[did]['unique_id']==unique,'ORIGINAL_PHYSICAL_HARDWARE')\n if not after:need(d[1059]['type']=='VIRTUAL'and d[1059]['group_id']==2 and d[1059]['unique_id']==UNIQUE,'EXACT_RETAINED_VD1059')\n rows=census_processes(ps)\n need(not any(r['pid']in OUTER_PIDS or any(z in r['argv']for z in OUTER_REMOTES)for r in rows),'BOTH_OUTER_HELPERS_CURRENTLY_ABSENT')\n chain=[r for r in rows if r['pid']in CHAIN or GEN in r['argv']or TASK in r['argv']]\n need((not chain)if after else({r['pid']for r in chain}==set(CHAIN)),'CURRENT_ORIGINAL_PROCESS_SET')\n tables=x['tasks'];live=tables['live_tasks']\n if not after:\n  need({r['task_id']for r in live.values()if r['display_id']==1059}==OWNED_IDS,'ONLY_ORIGINAL_ROOT_LEAF_ON_INNER_VD')\n  rec=tables['internal'].get('3875')\n  need(rec is not None and rec['full_uid']==1010383 and rec['root_task_id']==1345 and rec['last_display_id']==1059\n   and rec['base_component']==rec['activity_component']==COMPONENT,'CURRENT_COMPLETE_ORIGINAL_TARGET_RECENT')\n  root=live.get('1345');leaf=live.get('3875')\n  need(root is not None and leaf is not None and root['dump_task_token']=='d5a3fd8'and root['user_id']==0\n   and root['parent_task_id']is None and root['activities']==[],'EXACT_ORIGINAL_ROOT')\n  need(leaf['dump_task_token']=='d97d2d3'and leaf['user_id']==10 and leaf['parent_task_id']==1345\n   and leaf['activities']==[{'dump_activity_token':'18811812','user_id':10,'component':COMPONENT,'task_id':3875}],'EXACT_ORIGINAL_LEAF_ACTIVITY')\n outside={}\n for section in ('live_tasks','internal','visible','hidden'):\n  table=tables[section];need(type(table)is dict,'FULL_TASK_TABLE');kept={}\n  for key,r in table.items():\n   tid=r.get('task_id');need(tid not in(1344,1346)and r.get('display_id')not in(1058,1060)\n    and r.get('last_display_id')not in(1058,1060),'BOTH_CONTROL_DOMAINS_ABSENT')\n   if tid in OWNED_IDS:\n    need(not after and r['dump_task_token']==('d5a3fd8'if tid==1345 else'd97d2d3'),'ONLY_CURRENT_ORIGINAL_TASKS_BEFORE_SIGNAL')\n    if 'display_id'in r:need(r['display_id']==1059,'OWNED_LIVE_TASK_NOT_MOVED')\n    if 'last_display_id'in r:need(r['last_display_id']==1059,'OWNED_RECENT_TASK_NOT_MOVED')\n    if 'user_id'in r:need(r['user_id']==(0 if tid==1345 else 10),'ORIGINAL_TASK_USER')\n    if tid==3875 and 'full_uid'in r:need(r['full_uid']==1010383 and r['root_task_id']==1345 and\n      r['base_component']==r['activity_component']==COMPONENT,'EXACT_CURRENT_TARGET_RECENT')\n    continue\n   need(r.get('display_id')!=1059 and r.get('last_display_id')!=1059,'NO_OTHER_INNER_TASK')\n   names=[r.get('base_component'),r.get('activity_component')]+[a.get('component')for a in r.get('activities',[])]\n   need(not(r.get('user_id')==10 and (r.get('full_uid')==1010383 or\n    any(type(n)is str and n.split('/')[0]==TARGET for n in names))),'TARGET_ONLY_AT_ORIGINAL_LEAF')\n   kept[key]=r\n  outside[section]=kept\n groups_by_id={int(k):v for k,v in x['power']['groups'].items()}\n physical_power={}\n for did in(0,1):\n  gid=d[did]['group_id'];g=groups_by_id[gid]\n  physical_power[str(did)]={'display':dict(d[did]),'group_members':list(members[gid]),\n   'wakefulness':g['wakefulness'],'last_user_activity':g['last_user_activity'],\n   'last_user_activity_no_change_lights':g['last_user_activity_no_change_lights']}\n return {'physical':x['physical']['physical_screens'],'physical_displays':{str(k):d[k]for k in(0,1)},\n  'physical_power':physical_power,'tasks':outside}"
assert s.count(old_validate)==1
s=s.replace(old_validate,new_validate)
ast.parse(s)
dest=ROOT/'source-r2';dest.mkdir(exist_ok=False)
(dest/'calculator032_emergency_candidate.py').write_text(s)
for n in ('effective_destroy_gate032.py','calculator032_owner.c','build_native032_host.py'):shutil.copy2(ROOT/n,dest/n)
diff=''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True),fromfile='frozen-source-r1/calculator032_emergency_candidate.py',tofile='source-r2/calculator032_emergency_candidate.py'))
(dest/'SOURCE-r1-to-r2.patch').write_text(diff)
report={'production_source':{'path':str(dest/'calculator032_emergency_candidate.py'),'bytes':len(s.encode()),'sha256':hashlib.sha256(s.encode()).hexdigest()},'source_ast_passed':True,'old_source_sha256':hashlib.sha256(old.encode()).hexdigest(),'phone_calls':0,'native_executed':False,'build_pins_still_none':True,'h_calls':0}
(dest/'SOURCE-PREPARATION.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
