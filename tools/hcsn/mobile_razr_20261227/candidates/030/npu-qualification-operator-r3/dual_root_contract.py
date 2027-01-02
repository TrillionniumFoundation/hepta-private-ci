"""Bind observed App canonical aliases to unchanged shell staging identities."""
import json,stat
from pathlib import Path
from operator_common import need,checked,put,encoded,pin
SHELL_FILES='/data/user/0/org.trillionnium.hepta.local/files'
APP_FILES='/data/data/org.trillionnium.hepta.local/files'
SUFFIX='/npu-instrumentation031-d1b5-r1'
EXPECTED={'shell_files':SHELL_FILES,'app_files':APP_FILES,
          'shell_candidate':SHELL_FILES+SUFFIX,'app_candidate':APP_FILES+SUFFIX}

def host_alias_contract(cfg):
 need(cfg['dual_root']==EXPECTED and cfg['canonical_candidate']==EXPECTED['shell_candidate'],'exact observed roots and original stage suffix')
 need(cfg['test_v2_install_result']['sha256']=='e0d7608edc950b3b6b8450ea70fe29af2ebd4acd93fc49c590c669814c2cc015','actual v2 installation result')
 installed=json.loads(checked(cfg['test_v2_install_result']));need(installed['passed'] is True,'v2 install passed')
 need(cfg['alias_observation_result']['sha256']=='f31a80530725e1606cd268757222c28f952a52e57d3790fdeac37488feadb5a2'
      and cfg['alias_observation']['sha256']=='3bab0d545022bf552faf06fb36a53998d77a0b6ecc52a0315d774e32d4063ee3','actual Java alias observation pins')
 prior=json.loads(checked(cfg['alias_observation_result']));value=json.loads(checked(cfg['alias_observation']))
 need(prior['evidence_complete'] is True and prior['passed'] is False and prior['java_observation']==cfg['alias_observation']
      and prior['probe_entry_excluded_by_observation'] is True and prior.get('unknown_cleanup_latch') is None,'complete actual pre-load refusal')
 need(value['observation_schema']=='hepta.numeric.instrumentation-observation.v2' and value['preflight_only'] is True
      and value['passed'] is False and value['uid']==10481 and value['phase']=='canonical:native_dir'
      and value['error']=='java.lang.IllegalStateException: numeric instrumentation: canonical absolute path','observed original canonical rejection')
 for k in ('probe_load_attempted','probe_loaded','native_entered','native_returned'):need(value[k] is False,'original load boundary excluded')
 checks=value['canonical_checks'];need(len(checks)==4 and [x['role'] for x in checks]==['target_apk','test_apk','target_files_dir','native_dir'],'original ordered alias observations')
 for x in checks[:2]:need(x['absolute'] is True and x['equal'] is True and x['input']==x['canonical'],'original APK canonical identity')
 need(checks[2]['input']==SHELL_FILES and checks[2]['canonical']==APP_FILES and checks[2]['equal'] is False,'actual platform root mapping')
 need(checks[3]['input']==EXPECTED['shell_candidate']+'/native' and checks[3]['canonical']==EXPECTED['app_candidate']+'/native'
      and checks[3]['absolute'] is True and checks[3]['equal'] is False,'actual App native root mapping')

def parse_metadata(raw,paths,rows=None):
 lines=raw.decode('utf-8','strict').splitlines();need(len(lines)==len(paths),'complete alias metadata')
 parsed=[]
 for i,(line,path) in enumerate(zip(lines,paths)):
  fields=line.split('|');need(len(fields)==8 and fields[0]==path,'exact alias path order')
  nums=[int(x,16 if j==6 else 10) for j,x in enumerate(fields[1:])]
  dev,ino,size,uid,mode,nlink,type_mode=nums
  need(dev>0 and ino>0 and size>=0 and uid==10481 and nlink>0,'owned alias filesystem identity')
  if rows is not None:
   need(size==rows[i]['bytes'] and mode==444 and nlink==1 and stat.S_ISREG(type_mode),'unchanged 0444 regular staged file')
  else:
   need(stat.S_ISDIR(type_mode) and (i==0 or mode==700),'owned directory; candidate dirs remain0700')
  parsed.append({'path':path,'device':dev,'inode':ino,'bytes':size,'uid':uid,'mode':mode,'nlink':nlink,'type_mode':type_mode})
 return parsed

def same_objects(left,right):
 need(len(left)==len(right),'complete paired alias identities')
 for a,b in zip(left,right):need({k:v for k,v in a.items()if k!='path'}=={k:v for k,v in b.items()if k!='path'},'alias refers to a different filesystem object')

def verify_aliases(phone,cfg,contract,label):
 roots=cfg['dual_root'];rows=contract['six_vendor_libraries']+sum(contract['custom_libraries_by_mode'].values(),[])+contract['fixtures']
 need(len(rows)==12,'exact twelve unchanged staged inputs')
 fmt='%n|%d|%i|%s|%u|%a|%h|%f';all_files=[];all_dirs=[]
 for side in ('shell','app'):
  candidate=roots[side+'_candidate'];paths=[candidate+'/'+x['relative_path']for x in rows]
  raw,_=phone.runas(label+'-'+side+'-file-stat',['stat','-c',fmt]+paths)
  all_files.append(parse_metadata(raw,paths,rows))
  dirs=[roots[side+'_files'],candidate,candidate+'/native',candidate+'/dsp',candidate+'/fixtures']
  raw,_=phone.runas(label+'-'+side+'-directory-stat',['stat','-c',fmt]+dirs)
  all_dirs.append(parse_metadata(raw,dirs))
 same_objects(*all_files);same_objects(*all_dirs)
 # Original preflight retains shell SHA256 checks; also hash all App aliases.
 paths=[roots['app_candidate']+'/'+x['relative_path']for x in rows]
 raw,_=phone.runas(label+'-app-file-hashes',['sha256sum']+paths,timeout=45)
 lines=raw.decode('utf-8','strict').splitlines();need(len(lines)==12,'complete App-alias hashes')
 for line,row,path in zip(lines,rows,paths):need(line.split()==[row['sha256'],path],'App alias changed input content')
 value={'schema':'hepta.same-staged-files-dual-root.v1','prior_actual_app_canonical_observation':cfg['alias_observation'],
        'roots':roots,'same_device_inode_uid_mode_nlink_size':True,'twelve_app_alias_hashes_verified':True,
        'file_identities':all_files,'directory_identities':all_dirs,
        'measurement_scope':'run-as shell alias inode/content comparison; prior and fresh Java observations bind the App canonical root',
        'app_java_per_file_stat_claimed':False,'phone_files_written':False,'production_or_stage_paths_changed':False}
 path=phone.out/(label+'.json');put(path,encoded(value));return pin(path)

def bind_fresh_java_roots(value,cfg):
 checks={x['role']:x for x in value['canonical_checks']}
 if 'target_files_dir' in checks:
  x=checks['target_files_dir'];need(x['input']==SHELL_FILES and x['canonical']==APP_FILES,'fresh Java platform root changed')
 if value['passed']:
  for role in ('native_dir','dsp_dir','fixture','phone_reference','output_dir'):
   x=checks[role];need(x['absolute'] is True and x['equal'] is True and x['canonical']==x['input']
        and x['canonical'].startswith(cfg['dual_root']['app_candidate']+'/'),'fresh Java strict canonical child identity')
