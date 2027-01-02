"""Exact staged Calculator030 continuation after the frozen r3 pre-signal failure.
Original census limits/classifier, device native once and all old records stay unchanged.
No Start/Stop/cleanup RPC, no physical input, no session-state mutation, no NPU unlock.
Signal and journal archival are separate once gates. A signal is not release proof.
"""
import argparse,base64,copy,fcntl,hashlib,json,os,re,shlex,stat,sys,time,traceback,types,uuid
from pathlib import Path
NATIVE_BUILD_SHA='6b5bc15a7741de8061a88ebc3a5a8b28a142d3f67f7f6d9d5b5cebe0a327f779'
ROOT=Path(__file__).resolve().parent
ORIGINAL=Path('/home/qq/hepta-razr-d1b5e200-controller030-readonly-r1/calculator-orphan1057-emergency-r1')
CANONICAL=ORIGINAL/'continuation-r4'
BASE=ORIGINAL.parent
FAILED_OUT=ORIGINAL/'signal-1798856425500118503'
FAILED_EVIDENCE_SHA='1d3ac1ebec0f7f1fdebe345897735e64db4ac46eea3fae9903c3ff3eab09cf9c'
R3=BASE/'calculator-process-observer-r3'
R3_SOURCE=R3/'calculator030_wireless_observer.py'
R3_SHA='5ade1da3696a11006dae5a8b41f45834289e85cc68490e335f30c2038d53ced0'
OBS=R3/'observation-1798853032369871968'
OBS_SHA='98bf2fb574e8f3eeac5819d02982285f3dd324a80a3f369d05f96429ddd4204c'
AUDIT=BASE/'calculator-orphan1057-audit-r2/RESULT.json'
AUDIT_SHA='f89b1100c578cdc095fae8bd0c6fa0615bead5b3463c9cdeb243ef27a5bf2760'
STATE_SHA='e0bb02c1d74a518e558121e13a202f47fc37efac30af2d27f12665373f2e41a6'
SERIAL='ZY22LS7WZT'
BOOT='bb5a93d4-42c9-4b5c-98fa-b56646967ade'
APK='ea52b9b2f5628439a23918e371bb3275d4bce68a83a4e161bd45e1213649176e'
TASK='4691460428fa49019072b74e5685cc16'
GEN='a77fd68b-04ff-4e20-9291-e1306ef522b2'
ONCE='f21164bae212f0eb87ad1fbdb5dc1dd07ddc13024085cd5cc3cdb1ce8e1ae071'
JOURNAL_SHA='853d78dda4486a61d96f9fcf5165e1c807decf1b9189ef941a9be3771330fd98'
TARGET='com.motorola.cn.calculator'
UNIQUE='virtual:com.android.shell,0,hepta-bg-'+GEN+',1054'
REMOTE='/data/local/tmp/hepta-calculator030-orphan1057-emergency-r1'
PROGRAM=REMOTE+'/owner'
ARCHIVE='files/explicit-readonly-v2/'+TASK+'/emergency-original-active-journal.r1.json'
ARCHIVE_RECEIPT='files/explicit-readonly-v2/'+TASK+'/emergency-archive.receipt.r1.json'
SCHEMA='hepta.calculator030.orphan-owner-emergency-recovery.v1'
CHAIN={27557:(10481,30780,94375194),27565:(0,1907,94375195),27566:(0,27565,94375195)}

def need(ok,why):
 if not ok:raise RuntimeError('CALCULATOR030_EMERGENCY_'+why)
def sha(data):return hashlib.sha256(data).hexdigest()
def encoded(x):return (json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def raw(p,digest=None,maximum=24*1024*1024):
 p=Path(p);a=p.lstat()
 need(p.is_absolute()and p.resolve()==p and stat.S_ISREG(a.st_mode)and a.st_nlink==1 and 0<=a.st_size<=maximum,'FILE_IDENTITY')
 b=p.read_bytes();z=p.lstat();need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns),'FILE_UNCHANGED')
 need(digest is None or sha(b)==digest,'FILE_HASH');return b
def parse(data):
 def pairs(rows):
  d={}
  for k,v in rows:need(k not in d,'DUPLICATE_JSON');d[k]=v
  return d
 x=json.loads(data,object_pairs_hook=pairs,parse_constant=lambda x:need(False,'FINITE_JSON'))
 need(type(x)is dict,'JSON_OBJECT');return x
def ref(p):
 b=raw(p);return {'path':str(p),'bytes':len(b),'sha256':sha(b)}
def checkref(r):
 need(type(r)is dict and set(r)=={'path','bytes','sha256'}and type(r['bytes'])is int,'REFERENCE')
 b=raw(Path(r['path']),r['sha256']);need(len(b)==r['bytes'],'REFERENCE_LENGTH');return b
def putnew(p,data):
 f=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(f,'wb')as h:h.write(data);h.flush();os.fsync(h.fileno())
 d=os.open(Path(p).parent,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(d)
 finally:os.close(d)
def load():
 s=raw(R3_SOURCE,R3_SHA);need(len(s)==7267,'R3_SIZE')
 w=types.ModuleType('calculator030_frozen_r3_emergency');w.__file__=str(R3_SOURCE);sys.modules[w.__name__]=w;exec(compile(s,str(R3_SOURCE),'exec'),w.__dict__)
 r2,o,m,b,parent=w.prepare();state,journal=o.historical(m,b)
 result=parse(raw(OBS/'RESULT.json',OBS_SHA));audit=parse(raw(AUDIT,AUDIT_SHA))
 need(result['observation_complete']is True and result['cleanup_known']is False and result['device_mutations']==0,'REAL_READONLY_OBSERVATION')
 need(audit['passed']is True and audit['observed_live_inner_display_id']==1057 and audit['original_broker_present']is True and audit['cleanup_known']is False,'REAL_INNER_DISPLAY_AUDIT')
 need(result['active_before']['stat']['inode']==342713 and result['active_before']['stat']['device']==65086,'ORIGINAL_JOURNAL_INODE')
 need(raw(o.SESSION/'STATE.json',STATE_SHA)==raw(o.ANCHOR/'STATE-AFTER.json',STATE_SHA),'ORIGINAL_STATE_UNCHANGED')
 native=parse(raw(ORIGINAL/'build-r2/NATIVE-BUILD.json',NATIVE_BUILD_SHA));checkref(native['binary']);checkref(native['source']);checkref(native['header'])
 need(native['phone_executed']is False and native['fixed_target']==27566 and native['binary']['path']==str(ORIGINAL/'build-r2/owner'),'FIXED_NATIVE_BUILD')
 continuation_history(native,w)
 return w,o,m,b,state,journal,result,native
def continuation_history(native,w):
 evidence=parse(raw(ROOT/'FAILED-R3-EVIDENCE.json',FAILED_EVIDENCE_SHA))
 need(evidence.get('schema')=='hepta.calculator030.failed-signal-before-dispatch.v1'and evidence.get('passed')is True
  and evidence.get('root_job')=='1a2d432b577-5600-37b7','EXACT_FAILED_R3_AUDIT')
 result_refs(evidence)
 need(evidence['original_source']=={'path':str(ORIGINAL/'calculator030_emergency_r3.py'),'bytes':31896,'sha256':'316b67d9beb4d8c055902a43b522038577378f9a1fee82685dc3d34c3fb66bdb'}
  and evidence['failed_result']=={'path':str(ORIGINAL/'SIGNAL-RESULT.json'),'bytes':5642,'sha256':'d6dec3541a1821a26412b5dd6b57dbc706d112c47a20f88d3763493924488cf1'},'EXACT_FAILED_R3_BINDING')
 failure=parse(checkref(evidence['failed_result']))
 need(checkref(evidence['failed_result'])==checkref(evidence['failed_output_result'])
  and failure.get('schema')==SCHEMA+'.signal'and failure.get('passed')is False and failure.get('staging_verified')is True
  and failure.get('error')=='RuntimeError: actual complete typed notification fields and tail'
  and failure.get('source')==evidence['original_source']and failure.get('intent')==evidence['original_signal_intent'],'UNCHANGED_ORIGINAL_FAILURE')
 need(not any(k in failure for k in('signal_dispatch_attempted','signal_nonce','native','native_receipt','native_command','before_processes','before')),'NO_OLD_NATIVE_DISPATCH_OR_CENSUS_PASS')
 need(failure.get('task_id')==TASK and failure.get('generation')==GEN and failure.get('once_id')==ONCE
  and failure.get('hardware_serial')==SERIAL and failure.get('phone_boot')==BOOT and failure.get('apk_sha256')==APK
  and failure.get('cleanup_known')is False and failure.get('journal_retired')is False
  and failure.get('UI_inputs')==0 and failure.get('cleanup_requests_dispatched')==0,'SAME_FAILED_ORIGINAL_SCOPE')
 unchanged_journal(checkref(failure['active_before']['file']),failure['active_before'])
 names=['0001-phone-boot','0002-installed-path','0003-installed-apk','0004-installed-version','0005-installed-uid',
  '0006-explicit-read-active-before-json','0007-stage-fixed-original-owner-helper','0008-before-ps','0009-before-ps-complete-proc']
 need([r['name']for r in evidence['commands']]==names
  and {p.name for p in(FAILED_OUT/'commands').iterdir()}=={n+e for n in names for e in('.json','.stdout','.stderr')},'EXACT_NINE_OLD_COMMANDS_ONLY')
 for row in evidence['commands']:
  cmd=parse(checkref(row['command']))
  need(cmd['exit_code']==0 and cmd['automatic_retry']is False and checkref(row['stderr'])==b''
   and cmd['argv'][:len(w.WIRELESS_ADB)+2]==w.WIRELESS_ADB+['shell','-T']
   and cmd['argv'][-1].startswith(w.GUARD_PREFIX+'exec '),'ORIGINAL_COMMAND_SUCCESS_AND_IDENTITY')
 payload=base64.b64encode(checkref(native['binary'])).decode()
 script='set -eu; [ "$(id -u)" = 0 ] || exit 71; umask 077; mkdir '+shlex.quote(REMOTE)+'; printf %s '+shlex.quote(payload)+' | base64 -d > '+shlex.quote(PROGRAM)+'; chmod 700 '+shlex.quote(PROGRAM)+'; sha256sum '+shlex.quote(PROGRAM)
 stage=evidence['commands'][6];cmd=parse(checkref(stage['command']))
 need(cmd['argv']==w.WIRELESS_ADB+['shell','-T',w.GUARD_PREFIX+'exec '+shlex.join(['run-as','org.trillionnium.hepta.local','su','-c',script])]
  and checkref(stage['stdout'])==(native['binary']['sha256']+'  '+PROGRAM+'\n').encode(),'EXACT_SUCCEEDED_OLD_STAGE_BYTES')
 notification=checkref(evidence['notification']['cmd_a'])
 need(notification==checkref(evidence['notification']['cmd_b'])and notification.endswith(b'\0'),'STABLE_ACTUAL_NOTIFICATION')
 args=[p.decode('utf-8','strict')for p in notification[:-1].split(b'\0')]
 need(args==['/system/bin/app_process','/system/bin','com.android.commands.content.Content','call','--uri',
  'content://com.topjohnwu.magisk.provider','--user','0','--method','notify']+
  [v for value in['from.uid:i:10481','to.uid:i:0','pid:i:1225','policy:i:2','target:i:-1','context:s:','gids:s:',
   'command:s:/system/bin/sh -c '+script,'legacy_cmd:b:false','notify:b:false','log:b:true']for v in('--extra',value)],
  'ACTUAL_LONG_COMMAND_IS_ONLY_THIS_OLD_STAGE_NOTIFICATION')
 need(len(args[25][10:].encode())==39388 and evidence['notification']['existing_limit']==32768
  and evidence['signal_dispatch_attempted']is False and evidence['native_signal_command_present']is False,'ORIGINAL_BOUND_STILL_REJECTS_OLD_NOTIFICATION')
 for name in('ARCHIVE-INTENT.json','ARCHIVE-RESULT.json'):
  try:(ORIGINAL/name).lstat()
  except FileNotFoundError:pass
  else:need(False,'OLD_ARCHIVE_MUST_NOT_HAVE_RUN')
 return evidence
def parse_staged_check(data,nonce,native):
 lines=data.decode('ascii','strict').splitlines()
 need(data.endswith(b'\n')and len(lines)==8 and lines[0]=='HEPTA_STAGED_'+nonce
  and lines[-1]=='HEPTA_STAGED_END_'+nonce and lines[6]=='SIGNAL_MARKERS_ABSENT','COMPLETE_STAGED_IDENTITY_FRAME')
 need(lines[1]==lines[4]and lines[2]==lines[5]
  and lines[3]==native['binary']['sha256']+'  '+PROGRAM,'STAGED_IDENTITY_AND_BYTES_UNCHANGED')
 def fields(text):
  need(re.fullmatch(r'[0-9]+:[0-9]+:[0-9]+:[0-9]+:[0-7]+:[0-9]+:[0-9]+',text)is not None,'STAGED_STAT_FORMAT')
  return [int(x)for x in text.split(':')]
 directory=fields(lines[1]);binary=fields(lines[2])
 need(directory[0]>0 and directory[1]>0 and directory[2:5]==[0,0,700]and directory[5]>=2
  and binary[0]==directory[0]and binary[1]>0 and binary[2:]==[0,0,700,1,native['binary']['bytes']],'ORIGINAL_ROOT_PRIVATE_STAGED_FILE')
 return {'schema':SCHEMA+'.existing-stage-check','nonce':nonce,'directory_stat':lines[1],'binary_stat':lines[2],
  'binary_sha256':native['binary']['sha256'],'signal_intent_absent':True,'signal_receipt_absent':True,
  'uploaded':False,'existing_directory_recreated':False}
def existing_stage_script(nonce):
 need(re.fullmatch(r'[0-9a-f]{32}',nonce)is not None,'STAGED_CHECK_NONCE')
 script='set -eu; [ "$(id -u)" = 0 ] || exit 71; d='+shlex.quote(REMOTE)+'; p='+shlex.quote(PROGRAM)+'; '
 script+='[ -d "$d" ] && [ ! -L "$d" ] && [ -f "$p" ] && [ ! -L "$p" ] || exit 72; '
 script+='a=$(stat -c "%d:%i:%u:%g:%a:%h:%s" "$d"); b=$(stat -c "%d:%i:%u:%g:%a:%h:%s" "$p"); h=$(sha256sum "$p"); '
 script+='c=$(stat -c "%d:%i:%u:%g:%a:%h:%s" "$d"); e=$(stat -c "%d:%i:%u:%g:%a:%h:%s" "$p"); '
 script+='[ "$a" = "$c" ] && [ "$b" = "$e" ] || exit 73; '
 script+='for n in signal.intent.json signal.receipt.json; do [ ! -e "$d/$n" ] && [ ! -L "$d/$n" ] || exit 74; done; '
 script+='printf "%s\n" '+shlex.quote('HEPTA_STAGED_'+nonce)+' "$a" "$b" "$h" "$c" "$e" SIGNAL_MARKERS_ABSENT '+shlex.quote('HEPTA_STAGED_END_'+nonce)
 return script
def verify_already_staged(phone,native,out):
 nonce=uuid.uuid4().hex;script=existing_stage_script(nonce)
 _,data=root_call(phone,script,'verify-existing-stage-no-signal',15)
 parsed=parse_staged_check(data,nonce,native);putnew(out/'already-staged-check.txt',data)
 parsed['raw']=ref(out/'already-staged-check.txt');parsed['command']=command_refs(out,'verify-existing-stage-no-signal')
 return parsed

def verify_existing_stage_evidence(value,w,native):
 need(value.get('staging_attempted')is False and value.get('staging_reused_without_upload')is True,'NO_REPEATED_NATIVE_UPLOAD')
 v=value['staged_original_check'];data=checkref(v['raw']);parsed=parse_staged_check(data,v['nonce'],native)
 need({k:x for k,x in v.items()if k not in('raw','command')}==parsed,'ACTUAL_EXISTING_STAGE_RECEIPT')
 cmd=parse(checkref(v['command']['command']))
 need(checkref(v['command']['stdout'])==data and checkref(v['command']['stderr'])==b''and cmd['exit_code']==0 and cmd['automatic_retry']is False,'ACTUAL_STAGED_COMMAND_SUCCESS')
 expected=w.WIRELESS_ADB+['shell','-T',w.GUARD_PREFIX+'exec '+shlex.join(['run-as','org.trillionnium.hepta.local','su','-c',existing_stage_script(v['nonce'])])]
 need(cmd['argv']==expected,'EXACT_READONLY_STAGED_CHECK_COMMAND')

def validate_processes(rows,after=False):
 if after:
  need(not rows,'ORIGINAL_CHAIN_MUST_BE_ABSENT');return
 need({r['pid']for r in rows}==set(CHAIN),'EXACT_ORIGINAL_PROCESS_SET')
 for r in rows:
  need(r.get('present')is True and (r['uid'],r['ppid'],r['start_ticks'])==CHAIN[r['pid']]
   and r['observed_after']['start_ticks']==r['start_ticks']and r['original_generation_visible']is True,'EXACT_CHAIN_LIFETIMES')
 need(next(r for r in rows if r['pid']==27566)['exact_original_broker_argv']is True,'COMPLETE_ORIGINAL_BROKER_ARGV')
def validate_census(x,ps,o,state,after=False):
 d={int(k):v for k,v in x['power']['displays'].items()}
 need(set(d)==({0,1}if after else{0,1,1057}),'COMPLETE_DISPLAY_INVENTORY')
 members={int(k):v for k,v in x['power']['members'].items()};groups={int(k)for k in x['power']['groups']}
 need(members==({0:[0],1:[1]}if after else{0:[0],1:[1],2:[1057]})and groups==set(members),'COMPLETE_DISPLAY_GROUP_RELEASE')
 need(all(d[k]['type']=='INTERNAL'and d[k]['display_id']==k for k in (0,1)),'PHYSICAL_DISPLAY_IDENTITY')
 if not after:need(d[1057]['type']=='VIRTUAL'and d[1057]['group_id']==2 and d[1057]['unique_id']==UNIQUE,'EXACT_INNER_DISPLAY')
 rows=o.parse_ps(ps,False);match=[r for r in rows if r['pid']in CHAIN or GEN in r['argv_text']or TASK in r['argv_text']]
 need(not any(r['pid']==11692 or state['remote']in r['argv_text']for r in rows),'OUTER_HELPER_ABSENT')
 need(not after or not match,'ORIGINAL_PROCESS_COMMANDS_ABSENT')
 for section in ('live_tasks','internal','visible','hidden'):
  table=x['tasks'][section];need(type(table)is dict,'FULL_TASK_TABLE')
  for r in table.values():
   need(r.get('task_id')!=1340 and r.get('display_id')not in (1056,1057)and r.get('last_display_id')not in (1056,1057),'ORIGINAL_TASK_LOCATION_ABSENT')
   names=[r.get('base_component'),r.get('activity_component')]+[a.get('component')for a in r.get('activities',[])]
   need(not(r.get('user_id')==10 and any(isinstance(n,str)and n.split('/')[0]==TARGET for n in names)),'TARGET_TASK_ABSENT')
 return {'physical':x['physical']['physical_screens'],'physical_displays':{str(k):d[k]for k in (0,1)},'tasks':{k:x['tasks'][k]for k in ('live_tasks','internal','visible','hidden')}}

def validate_native(v,nonce,deadline):
 need(v.get('schema')=='hepta.calculator030.orphan-owner-native.v1'and v.get('passed')is True and v.get('phase')==1
  and v.get('nonce')==nonce and v.get('pid')==27566 and v.get('start_ticks')==94375195,'NATIVE_EXACT_RECEIPT')
 need(v.get('signal_attempted')is True and v.get('pidfd_used')is True and v.get('pidfd_exit_observed')is True
  and v.get('numeric_pid_signal')is False and v.get('group_signal')is False and v.get('wrapper_signals')==0
  and v.get('cleanup_known')is False,'NATIVE_HELD_PIDFD_ONLY')
 need(v.get('signal_errno')in(0,3)and v.get('signal_delivered')is(v['signal_errno']==0),'NATIVE_DELIVERY_NOT_RELEASE')
 a,z=v.get('started_elapsed_ms'),v.get('finished_elapsed_ms')
 need(type(a)is int and type(z)is int and 943841914<a<=z<deadline==v.get('deadline_elapsed_ms')and deadline-a<=5000,'NATIVE_ABSOLUTE_BUDGET')
def root_call(phone,script,label,timeout=20):
 phone.scripts.add(script)
 try:return phone.command(['run-as','org.trillionnium.hepta.local','su','-c',script],label,timeout=timeout)
 finally:phone.scripts.discard(script)
def read_journal(phone,b,o,out,label,optional=False,archive=False):
 api=b.explicit_readonly_api();context=b.explicit_readonly_context()
 if not archive:return api.read_private(phone,api.JOURNAL,out,label,context,optional=optional)
 script=api.private_script(ARCHIVE,196608)
 phone.scripts.add(script)
 try:rc,data=phone.command(['run-as',o.PKG,'sh','-c',script],'read-emergency-archive')
 finally:phone.scripts.discard(script)
 data,meta=api.parse_private(data,196608);putnew(out/label,data);return data,{'stat':meta,'file':ref(out/label)}
def processes(phone,b,o,journal,out,label,after=False):
 _,ps=phone.command(['ps','-A','-o','UID,PID,PPID,ARGS'],label+'-ps');putnew(out/(label+'-ps.txt'),ps)
 selected=o.candidates(o.parse_ps(ps));nonce=uuid.uuid4().hex;script=o.proc_script([r['pid']for r in selected],nonce)
 _,data=root_call(phone,script,label+'-proc',15);putnew(out/(label+'-proc.txt'),data)
 rows=o.proc_records(data,selected,nonce,journal);validate_processes(rows,after)
 return {'ps':ref(out/(label+'-ps.txt')),'proc':ref(out/(label+'-proc.txt')),'nonce':nonce,'rows':rows}
def pairs(phone,b,o,state,out,label,after=False,baseline=None):
 end=time.monotonic()+8;values=[];outside=None
 for wave in (1,2):
  name=label+'-'+str(wave);x,ps=b.release_absence_census(phone,out,name,end)
  current=validate_census(x,ps,o,state,after)
  if not after:require_empty_window_states(raw(out/(name+'-window-details.txt')))
  need(baseline is None or current==baseline,'UNRELATED_PHYSICAL_AND_TASKS_UNCHANGED')
  if outside is not None:need(current==outside,'TWO_WAVES_SAME_OUTSIDE_RESOURCES')
  outside=current
  if after:
   detail=raw(out/(name+'-window-details.txt'))
   for display in (1056,1057):require_window_absence(b,detail,display)
  batch=parse(raw(out/(name+'-batch.json')))
  need(batch['command_count']==9 and batch['input_commands']==0 and batch['deadline_extended']is False
   and batch['started_host_monotonic']<batch['finished_host_monotonic']<batch['deadline_host_monotonic']==end,'ORIGINAL_CENSUS_WINDOW')
  roles=['windows-before','window-details','windows','activities','displays','recents','power-inventory','power','processes']
  files={role:ref(out/(name+'-'+role+'.txt'))for role in roles}
  need([v['bytes']for v in files.values()]==batch['output_bytes']and[v['sha256']for v in files.values()]==batch['output_sha256'],'COMPLETE_RAW_CENSUS_BYTES')
  commands=list((out/'commands').glob('*-'+name+'-batch.json'));need(len(commands)==1,'UNIQUE_CENSUS_COMMAND')
  command=commands[0];v=parse(raw(command));need(v['exit_code']==0 and v['automatic_retry']is False,'SUCCESSFUL_ORIGINAL_CENSUS')
  ns=re.findall(r'hepta_release_nonce=([0-9a-f]{32})',v['argv'][-1]);need(len(ns)==1,'CENSUS_NONCE')
  original=b._decode_release_census_batch(raw(command.with_suffix('.stdout')),ns[0])
  need(original==[checkref(v)for v in files.values()],'ORIGINAL_FRAMED_READS')
  values.append({'wave':wave,'parsed':ref(out/(name+'-parsed.json')),'batch':ref(out/(name+'-batch.json')),'command':ref(command),'stdout':ref(command.with_suffix('.stdout')),'stderr':ref(command.with_suffix('.stderr')),'raw':files})
  need(time.monotonic()<end,'ORIGINAL_8_SECOND_WINDOW')
  if wave==1:time.sleep(min(.2,max(0,end-time.monotonic())))
 return {'waves':values,'outside':outside,'last_finished_host_monotonic':time.monotonic(),'window_seconds':8,'deadline_extended':False}
def stage(phone,native):
 data=checkref(native['binary']);need(len(data)<=98304,'SMALL_FIXED_PROGRAM')
 payload=base64.b64encode(data).decode()
 script='set -eu; [ "$(id -u)" = 0 ] || exit 71; umask 077; mkdir '+shlex.quote(REMOTE)+'; printf %s '+shlex.quote(payload)+' | base64 -d > '+shlex.quote(PROGRAM)+'; chmod 700 '+shlex.quote(PROGRAM)+'; sha256sum '+shlex.quote(PROGRAM)
 _,reply=root_call(phone,script,'stage-fixed-original-owner-helper')
 need(reply.decode()==native['binary']['sha256']+'  '+PROGRAM+'\n','STAGED_NATIVE_BYTES')
def native_call(phone,native,mode,nonce,deadline,proof=None):
 script='set -eu; [ "$(id -u)" = 0 ] || exit 71; [ "$(sha256sum '+shlex.quote(PROGRAM)+' | cut -d " " -f 1)" = '+native['binary']['sha256']+' ] || exit 72; unset LD_PRELOAD LD_AUDIT LD_LIBRARY_PATH; exec '+shlex.join([PROGRAM,mode,nonce,str(deadline)]+([]if proof is None else[proof]))
 return root_call(phone,script,'fixed-original-owner-'+('signal'if proof is None else'archive'),10)
def unchanged_journal(data,meta):
 need(data is not None and sha(data)==JOURNAL_SHA and len(data)==1767,'UNCHANGED_ORIGINAL_JOURNAL_BYTES')
 st=meta['stat'];need(st['uid']==10481 and st['device']==65086 and st['inode']==342713 and st['links']==1 and st['bytes']==1767,'UNCHANGED_ORIGINAL_JOURNAL_INODE')

def command_refs(out,label):
 paths=list((out/'commands').glob('*-'+label+'.json'));need(len(paths)==1,'ONE_NATIVE_COMMAND')
 p=paths[0];return {'command':ref(p),'stdout':ref(p.with_suffix('.stdout')),'stderr':ref(p.with_suffix('.stderr'))}
def verify_native_command(record,native,w,archive=False):
 cmd=parse(checkref(record['native_command']['command']))
 data=checkref(record['native_command']['stdout'])
 need(cmd['exit_code']==0 and cmd['automatic_retry']is False and checkref(record['native_command']['stderr'])==b'','ACTUAL_NATIVE_EXIT_ZERO')
 need(data==checkref(record['native_receipt']),'NATIVE_RECEIPT_IS_ORIGINAL_STDOUT')
 mode='--archive-original-journal-once'if archive else'--signal-original-broker-once'
 nonce=record['archive_nonce'if archive else'signal_nonce'];deadline=record['emergency_deadline_ms']
 args=[PROGRAM,mode,nonce,str(deadline)]+([record['archive_admission']['sha256']]if archive else[])
 script='set -eu; [ "$(id -u)" = 0 ] || exit 71; [ "$(sha256sum '+shlex.quote(PROGRAM)+' | cut -d " " -f 1)" = '+native['binary']['sha256']+' ] || exit 72; unset LD_PRELOAD LD_AUDIT LD_LIBRARY_PATH; exec '+shlex.join(args)
 expected=w.WIRELESS_ADB+['shell','-T',w.GUARD_PREFIX+'exec '+shlex.join(['run-as','org.trillionnium.hepta.local','su','-c',script])]
 need(cmd['argv']==expected,'ONLY_FIXED_NATIVE_COMMAND_ACTUALLY_DISPATCHED')
def result_refs(result):
 refs=[]
 def walk(v):
  if type(v)is dict:
   if set(v)=={'path','bytes','sha256'}:refs.append(v)
   else:
    for w in v.values():walk(w)
  elif type(v)is list:
   for w in v:walk(w)
 walk(result)
 for r in refs:checkref(r)
 return len(refs)
def validate_signal_result(value):
 need(value.get('schema')==SCHEMA+'.signal'and value.get('passed')is True and value.get('resources_released')is True
  and value.get('cleanup_known')is False and value.get('journal_retired')is False,'EXISTING_SIGNAL_AND_RESOURCE_PROOF')
 need(value.get('task_id')==TASK and value.get('generation')==GEN and value.get('once_id')==ONCE
  and value.get('hardware_serial')==SERIAL and value.get('phone_boot')==BOOT and value.get('apk_sha256')==APK,'ORIGINAL_PROOF_SCOPE')
 need(value.get('UI_inputs')==0 and value.get('cleanup_requests_dispatched')==0 and value.get('wrapper_signals')==0
  and value.get('session_state_written')is False and value.get('old_failures_rewritten')is False,'NO_BORROWED_BUSINESS_PERMISSION')
 validate_native(value['native'],value['signal_nonce'],value['emergency_deadline_ms'])
 need(parse(checkref(value['native_receipt']))==value['native'],'SIGNAL_SUMMARY_EQUALS_ACTUAL_NATIVE_RECEIPT')
 need(len(value['before']['waves'])==len(value['after']['waves'])==2
  and value['before']['outside']==value['after']['outside']and value['after_processes']['rows']==[],'COMPLETE_RELEASE_AND_OUTSIDE_PROOF')
 result_refs(value)
def run(mode):
 need(ROOT==CANONICAL and ROOT.resolve()==ROOT,'CANONICAL_FIXED_OPERATION')
 w,o,m,b,state,journal,old,native=load()
 if mode=='archive':
  prior=parse(raw(ROOT/'SIGNAL-RESULT.json'));verify_signal_evidence(prior,w,o,b,state,native)
 else:prior=None
 out=ROOT/(mode+'-'+str(time.time_ns()));out.mkdir(mode=0o700)
 intent={'schema':SCHEMA+'.'+mode+'.intent','source':ref(Path(__file__)),'native_build':ref(ORIGINAL/'build-r2/NATIVE-BUILD.json'),
  'state_sha256':STATE_SHA,'original_observation':ref(OBS/'RESULT.json'),'task_id':TASK,'generation':GEN,'once_id':ONCE,
  'output':str(out),'automatic_retry':False,'physical_inputs':0,'same_scope_emergency_only':True}
 intent['original_failed_r3_signal']=ref(ORIGINAL/'SIGNAL-RESULT.json');intent['original_signal_once_preserved']=True
 if prior is not None:intent['signal_result']=ref(ROOT/'SIGNAL-RESULT.json')
 putnew(ROOT/(mode.upper()+'-INTENT.json'),encoded(intent))
 result={'schema':SCHEMA+'.'+mode,'passed':False,'resources_released':False,'cleanup_known':False,'journal_retired':False,
  'task_id':TASK,'generation':GEN,'once_id':ONCE,'hardware_serial':SERIAL,'phone_boot':BOOT,'apk_sha256':APK,
  'old_owner_pid':27566,'old_owner_start_ticks':94375195,'inner_display_id':1057,'physical_display_ids':[0,1],
  'UI_inputs':0,'cleanup_requests_dispatched':0,'wrapper_signals':0,'session_state_written':False,
  'old_failures_rewritten':False,'npu_latch_touched':False,'business_goal_verified':False,'automatic_retry':False,
  'source':ref(Path(__file__)),'native_build':ref(ORIGINAL/'build-r2/NATIVE-BUILD.json'),'intent':ref(ROOT/(mode.upper()+'-INTENT.json')),
  'original_failed_recovery':ref(o.ANCHOR/'after-capture-explicit-recovery030/RESULT.json'),'original_live_display_audit':ref(AUDIT)}
 result['original_failed_r3_signal']=ref(ORIGINAL/'SIGNAL-RESULT.json');result['original_signal_once_preserved']=True
 result['native_binary_reuploaded']=False;result['original_census_classifier_changed']=False
 fd=None;locked=False;phone=None
 try:
  a=b.LOCK.lstat();need(stat.S_ISREG(a.st_mode)and a.st_nlink==1 and a.st_uid==a.st_gid==1000 and stat.S_IMODE(a.st_mode)==0o600,'ORIGINAL_LOCK')
  fd=os.open(b.LOCK,os.O_RDWR|os.O_NOFOLLOW);end=b.operation_lock_deadline(types.SimpleNamespace(command='release'),o.SESSION,time.monotonic())
  result['operation_lock_wait']={};b.acquire_operation_lock(fd,a,end,result['operation_lock_wait']);locked=True
  b.operation_lock_identity(fd,a);need(time.monotonic()<end,'ORIGINAL_LOCK_DEADLINE')
  o.exact_state(m,b,parse(raw(o.SESSION/'STATE.json',STATE_SHA)));w.bind_transport(b)
  parent=b.Phone
  class FixedEmergencyPhone(parent):
   def allow(self,cmd):
    need(cmd and cmd[0]in('getprop','cat','head','dumpsys','ps','sha256sum','pm','cmd','sh','run-as'),'NO_UI_OR_NEW_APP')
    return super().allow(cmd)
  phone=FixedEmergencyPhone(out,fd,state);result['installed_before']=phone.installed()
  need(result['installed_before']['apk_sha256']==APK,'EXACT_030_INSTALLED')
  data,meta=read_journal(phone,b,o,out,'active-before.json');unchanged_journal(data,meta);result['active_before']=meta
  if mode=='signal':
   result['staging_attempted']=False;result['staging_reused_without_upload']=True
   result['staged_original_check']=verify_already_staged(phone,native,out)
   result['before_processes']=processes(phone,b,o,journal,out,'before',False)
   result['before']=pairs(phone,b,o,state,out,'before',False)
  else:
   result['signal_result']=ref(ROOT/'SIGNAL-RESULT.json')
   result['before_processes']=processes(phone,b,o,journal,out,'before',True)
   result['before']=pairs(phone,b,o,state,out,'before',True,prior['after']['outside'])
  api=b.explicit_readonly_api();ctx=b.explicit_readonly_context()
  clock=api.device_clock(phone,out,'dispatch-clock',ctx);need(clock['boot_count']==86 and clock['elapsed_ms']>943841914,'SAME_BOOT_EXPIRED_LEASE')
  need(time.monotonic()-result['before']['last_finished_host_monotonic']<=1.5,'FRESH_FINAL_CENSUS_1500MS')
  nonce=uuid.uuid4().hex;deadline=clock['elapsed_ms']+5000
  result['emergency_deadline_ms']=deadline;result['dispatch_clock']=clock
  if mode=='signal':
   result['signal_nonce']=nonce;result['signal_dispatch_attempted']=True
   _,data=native_call(phone,native,'--signal-original-broker-once',nonce,deadline)
   putnew(out/'native-signal.json',data);v=parse(data);validate_native(v,nonce,deadline);result['native']=v;result['native_receipt']=ref(out/'native-signal.json');result['native_command']=command_refs(out,'fixed-original-owner-signal')
  else:
   envelope={'schema':SCHEMA+'.archive-admission','task_id':TASK,'generation':GEN,'once_id':ONCE,'original_journal_sha256':JOURNAL_SHA,
    'signal_result':ref(ROOT/'SIGNAL-RESULT.json'),'current_absence':result['before'],'current_processes':result['before_processes'],
    'active_before':result['active_before'],'archive_nonce':nonce,'emergency_deadline_ms':deadline,'does_not_rewrite_original_recovery':True}
   putnew(out/'ARCHIVE-ADMISSION.json',encoded(envelope));result['archive_admission']=ref(out/'ARCHIVE-ADMISSION.json')
   result['archive_nonce']=nonce;result['archive_dispatch_attempted']=True
   _,data=native_call(phone,native,'--archive-original-journal-once',nonce,deadline,result['archive_admission']['sha256'])
   putnew(out/'native-archive.json',data);v=parse(data)
   need(v.get('schema')=='hepta.calculator030.orphan-owner-native.v1'and v.get('passed')is True and v.get('phase')==2
    and v.get('nonce')==nonce and v.get('host_release_proof_sha256')==result['archive_admission']['sha256']
    and v.get('original_journal_sha256')==JOURNAL_SHA and v.get('atomic_archive')is True
    and v.get('original_inode_preserved')is True and v.get('active_absent')is True and v.get('old_failures_rewritten')is False
    and v.get('npu_latch_touched')is False,'EXACT_ATOMIC_ARCHIVE_RECEIPT')
   result['native_archive']=v;result['native_receipt']=ref(out/'native-archive.json');result['native_command']=command_refs(out,'fixed-original-owner-archive')
  result['after_processes']=processes(phone,b,o,journal,out,'after',True)
  result['after']=pairs(phone,b,o,state,out,'after',True,result['before']['outside'])
  result['clock_after']=api.device_clock(phone,out,'after-clock',ctx);need(result['clock_after']['boot_count']==86,'SAME_BOOT_AFTER')
  data,meta=read_journal(phone,b,o,out,'active-after.json',optional=(mode=='archive'));result['active_after']=meta
  if mode=='signal':unchanged_journal(data,meta)
  else:
   need(data is None and meta.get('missing')is True,'ACTIVE_ABSENT_AFTER_ARCHIVE')
   data,meta=read_journal(phone,b,o,out,'archived-original.json',archive=True);unchanged_journal(data,meta);result['archived_original']=meta
  result['installed_after']=phone.installed();need(result['installed_after']==result['installed_before'],'INSTALLED_PRODUCT_UNCHANGED')
  raw(o.SESSION/'STATE.json',STATE_SHA);result.update(passed=True,resources_released=True)
  if mode=='archive':result.update(cleanup_known=True,journal_retired=True)
 except BaseException as error:result.update(error=type(error).__name__+': '+str(error),traceback=traceback.format_exc())
 finally:
  if fd is not None:
   if locked:fcntl.flock(fd,fcntl.LOCK_UN)
   os.close(fd)
  putnew(out/'RESULT.json',encoded(result));putnew(ROOT/(mode.upper()+'-RESULT.json'),encoded(result))
 print(json.dumps({'schema':SCHEMA+'.output','mode':mode,'passed':result['passed'],'cleanup_known':result['cleanup_known'],'result':ref(out/'RESULT.json'),'fixed_result':ref(ROOT/(mode.upper()+'-RESULT.json')),'error':result.get('error')},ensure_ascii=False))
 return 0 if result['passed']else 1

def replay_physical_projection(chunks,b,state):
 """Frozen main_snapshot replay into memory; no filesystem/phone/clock renewal."""
 calls=b._release_census_commands()[:7];saved={};cursor=0
 class RecordedReads:
  def __init__(self):self.state=copy.deepcopy(state)
  def command(self,argv,label):
   nonlocal cursor
   need(cursor<len(calls)and tuple(argv)==calls[cursor][1]and label=='offline-'+calls[cursor][0],'ONLY_ORIGINAL_ORDERED_PROJECTION_READ')
   value=chunks[cursor];cursor+=1;return 0,value
 def retain(path,value):
  need(str(path)not in saved,'NO_PROJECTION_OVERWRITE');saved[str(path)]=value
 phone=RecordedReads();out=Path('/__hepta_offline_memory_only__')
 value=b.p.main_snapshot(phone,out,types.SimpleNamespace(put=retain),'offline')
 need(cursor==7 and len(saved)==7 and list(saved.values())==chunks[:7],'COMPLETE_SEVEN_ORIGINAL_PHYSICAL_READS')
 b.p.require_no_escape(value)
 if state.get('physical_baseline'):b.p.require_main_unchanged(state['physical_baseline'],value)
 return value
def verify_signal_evidence(value,w,o,b,state,native):
 validate_signal_result(value);verify_existing_stage_evidence(value,w,native);verify_native_command(value,native,w,False)
 verify_pair_files(value['before'],b,o,state,False,w);verify_pair_files(value['after'],b,o,state,True,w)
 need(value['source']==ref(Path(__file__))and value['native_build']==ref(ORIGINAL/'build-r2/NATIVE-BUILD.json'),'SAME_FIXED_SIGNAL_EXECUTOR')
 p=value['after_processes'];rows=o.candidates(o.parse_ps(checkref(p['ps'])))
 need(o.proc_records(checkref(p['proc']),rows,p['nonce'],parse(raw(o.ANCHOR/'after-capture-explicit-recovery030/original-journal.json',JOURNAL_SHA)))==[],'EXACT_SIGNAL_PROCESS_RAW_ABSENCE')
def verify_pair_files(value,b,o,state,after,w):
 need(value['window_seconds']==8 and value['deadline_extended']is False and len(value['waves'])==2,'TWO_COMPLETE_ORIGINAL_WAVES')
 outside=None;common_deadline=None
 roles=['windows-before','window-details','windows','activities','displays','recents','power-inventory','power','processes']
 for i,wave in enumerate(value['waves'],1):
  need(wave['wave']==i and set(wave['raw'])==set(roles),'COMPLETE_RAW_ROLES')
  chunks=[checkref(wave['raw'][k])for k in roles]
  batch=parse(checkref(wave['batch']));command=parse(checkref(wave['command']))
  need(batch['command_count']==9 and batch['input_commands']==0 and batch['deadline_extended']is False
   and batch['started_host_monotonic']<batch['finished_host_monotonic']<batch['deadline_host_monotonic'],'REAL_ORIGINAL_CENSUS_DEADLINE')
  deadline=batch['deadline_host_monotonic'];need(0<deadline-batch['started_host_monotonic']<=8 and(common_deadline is None or deadline==common_deadline),'UNCHANGED_EIGHT_SECOND_CENSUS_WINDOW');common_deadline=deadline
  need([len(x)for x in chunks]==batch['output_bytes']and[sha(x)for x in chunks]==batch['output_sha256'],'COMPLETE_FRAMED_BYTES')
  need(command['exit_code']==0 and command['automatic_retry']is False and checkref(wave['stderr'])==b'','SUCCESSFUL_CENSUS_COMMAND')
  ns=re.findall(r'hepta_release_nonce=([0-9a-f]{32})',command['argv'][-1]);need(len(ns)==1,'CENSUS_NONCE')
  need(b._decode_release_census_batch(checkref(wave['stdout']),ns[0])==chunks,'EXACT_NINE_RAW_READS')
  script=b._release_census_script(ns[0],BOOT)
  need(command['argv']==w.WIRELESS_ADB+['shell','-T',w.GUARD_PREFIX+'exec '+shlex.join(['sh','-c',script])],'EXACT_ORIGINAL_CENSUS_ARGV')
  parsed=parse(checkref(wave['parsed']))
  power=b.p.physical_power.parse_snapshot(chunks[4].decode(),chunks[7].decode())
  tasks=b.p.outer_recent.projection(chunks[5],chunks[3],BOOT,b.p.strict_main_task_ids)
  need(encoded(parsed['power'])==encoded(power)and encoded(parsed['tasks'])==encoded(tasks),'REPARSED_POWER_AND_ALL_TASKS')
  physical=replay_physical_projection(chunks,b,state)
  need(encoded(physical)==encoded(parsed['physical']),'PHYSICAL_PROJECTION_FROM_ORIGINAL_SEVEN_READS')
  b.p.require_no_escape(physical);current=validate_census(parsed,chunks[8],o,state,after)
  if not after:require_empty_window_states(chunks[1])
  need(current==value['outside']and(outside is None or current==outside),'OUTSIDE_WAVES_IDENTICAL');outside=current
  if after:
   for display in(1056,1057):require_window_absence(b,chunks[1],display)
 return outside
def require_empty_window_states(data):
 text=data.decode('utf-8','strict')
 starts=list(re.finditer(r'(?m)^  Window #([0-9]+) Window\{[^\r\n]+\}:\s*$',text))
 need(starts and[int(m.group(1))for m in starts]==list(range(len(starts)))and'  mGlobalConfiguration='in text,'FULL_CURRENT_WINDOW_STATES')
 for i,m in enumerate(starts):
  end=starts[i+1].start()if i+1<len(starts)else text.index('  mGlobalConfiguration=',m.end())
  ids=re.findall(r'(?m)^\s+mDisplayId=([0-9]+)(?: taskId=([0-9]+))?\s+mSession=',text[m.end():end])
  need(len(ids)==1 and int(ids[0][0])not in(1056,1057),'NO_INNER_OR_OUTER_WINDOWSTATE')
def require_window_absence(b,data,display):
 value=b.explicit_readonly_api().window_state_absence(data,display,[])
 need(not re.search(rb'(?m)^\s*Minimum task size of display#'+str(display).encode()+rb'\s',data),'CURRENT_DISPLAYCONTENT_ABSENT')
 return value
def verify_emergency_recovery030(reference):
 """Read only, no phone/subprocess. Requires actual final archive result."""
 need(Path(reference['path'])==CANONICAL/'ARCHIVE-RESULT.json','ONLY_THIS_FINAL_EMERGENCY_RESULT')
 w,o,m,b,state,journal,old,native=load();value=parse(checkref(reference))
 need(value.get('schema')==SCHEMA+'.archive'and value.get('passed')is True and value.get('cleanup_known')is True
  and value.get('journal_retired')is True and value.get('resources_released')is True,'COMPLETE_ACTUAL_EMERGENCY')
 need(value.get('task_id')==TASK and value.get('generation')==GEN and value.get('once_id')==ONCE
  and value.get('hardware_serial')==SERIAL and value.get('phone_boot')==BOOT and value.get('apk_sha256')==APK
  and value.get('old_owner_pid')==27566 and value.get('old_owner_start_ticks')==94375195
  and value.get('inner_display_id')==1057,'FINAL_ORIGINAL_BINDING')
 need(value.get('UI_inputs')==0 and value.get('cleanup_requests_dispatched')==0 and value.get('wrapper_signals')==0
  and value.get('session_state_written')is False and value.get('old_failures_rewritten')is False
  and value.get('npu_latch_touched')is False and value.get('business_goal_verified')is False,'NO_BORROWED_OR_REWRITTEN_RESULT')
 signal=parse(checkref(value['signal_result']));validate_signal_result(signal);verify_existing_stage_evidence(signal,w,native)
 for record in(value,signal):
  need(record.get('original_failed_r3_signal')==ref(ORIGINAL/'SIGNAL-RESULT.json')and record.get('original_signal_once_preserved')is True
   and record.get('native_binary_reuploaded')is False and record.get('original_census_classifier_changed')is False,'EXACT_UNDISPATCHED_R3_CONTINUATION')
 need(signal['source']==value['source']==ref(Path(__file__))and signal['native_build']==value['native_build']==ref(ORIGINAL/'build-r2/NATIVE-BUILD.json'),'FROZEN_SAME_EXECUTOR')
 for result,first_after in[(signal,False),(value,True)]:
  verify_native_command(result,native,w,archive=first_after)
  verify_pair_files(result['before'],b,o,state,first_after,w);verify_pair_files(result['after'],b,o,state,True,w)
  need(result['before']['outside']==result['after']['outside']and result['after_processes']['rows']==[],'EXACT_UNRELATED_PRESERVATION')
  p=result['after_processes'];ps=checkref(p['ps']);rows=o.candidates(o.parse_ps(ps))
  need(o.proc_records(checkref(p['proc']),rows,p['nonce'],journal)==[],'ACTUAL_ORIGINAL_PROCESS_ABSENCE')
  need(result['installed_before']==result['installed_after']==old['installed_after'],'SAME_030_PRODUCT')
 need(value['before']['outside']==signal['after']['outside'],'SIGNAL_TO_ARCHIVE_PRESERVATION')
 a=value['native_archive'];need(parse(checkref(value['native_receipt']))==a and a.get('atomic_archive')is True
  and a.get('original_inode_preserved')is True and a.get('active_absent')is True
  and a.get('original_journal_sha256')==JOURNAL_SHA and a.get('host_release_proof_sha256')==value['archive_admission']['sha256'],'NATIVE_ATOMIC_ARCHIVE')
 need(value['active_after'].get('missing')is True and value['active_after'].get('exit_code')==40,'CURRENT_ACTIVE_ABSENT')
 archived=value['archived_original'];unchanged_journal(checkref(archived['file']),archived);count=result_refs(value)
 return {'schema':SCHEMA,'passed':True,'hardware_serial':SERIAL,'phone_boot':BOOT,'version_code':568766030,'apk_sha256':APK,
  'task_id':TASK,'generation':GEN,'once_id':ONCE,'old_owner_pid':27566,'old_owner_start_ticks':94375195,
  'inner_display_id':1057,'resources_released':True,'journal_retired':True,'cleanup_known':True,
  'ordinary_original_cleanup_succeeded':False,'old_failures_preserved':True,'npu_latch_touched':False,
  'business_goal_verified':False,'physical_inputs':0,'final_result':reference,'verified_file_references':count,
  'continued_from_failed_r3_signal':ref(ORIGINAL/'SIGNAL-RESULT.json'),'old_signal_once_preserved':True,'native_binary_reuploaded':False,
  'original_census_classifier_changed':False}

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=['check-evidence','signal-original-once','archive-original-once','verify-proof']);args=p.parse_args()
 if args.mode=='check-evidence':
  w,o,m,b,state,journal,old,native=load()
  print(json.dumps({'schema':SCHEMA+'.host-evidence','passed':True,'phone_executed':False,'task_id':TASK,'generation':GEN,
   'original_observation':ref(OBS/'RESULT.json'),'native_build':ref(ORIGINAL/'build-r2/NATIVE-BUILD.json'),'actual_emergency_completed':False}));return 0
 if args.mode=='verify-proof':print(json.dumps(verify_emergency_recovery030(ref(ROOT/'ARCHIVE-RESULT.json')),ensure_ascii=False));return 0
 return run('signal'if args.mode=='signal-original-once'else'archive')
if __name__=='__main__':raise SystemExit(main())
