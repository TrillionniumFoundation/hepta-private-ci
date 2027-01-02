"""HOST-only admission of original030 general or recovered-readonly releases.

No phone action is performed here. The existing general branch is unchanged.
Readonly admission requires the original recovery, two current inner censuses,
and the original outer release. No positive readonly fixture has yet qualified
this candidate; the preserved Calculator observation remains a refusal.
"""
from pathlib import Path
import math,stat,types
from operator_common import checked,need,pin,sha
from recovery_protocol import decode

MAIN='ea52b9b2f5628439a23918e371bb3275d4bce68a83a4e161bd45e1213649176e'
READONLY={'path':'/home/qq/hepta-razr-d1b5e200-controller030-readonly-r1/source-r1/readonly_controller030.py','bytes':44910,'sha256':'959f7b34bc52ee3b7174318ad55e22d53bfab793e80810ba3834c4ffbe9b6acc'}
CONSUMER={'path':'/home/qq/hepta-razr-d1b5e200-controller030-r1/runtime/controller/ordinary_explicit_readonly.py','bytes':98293,'sha256':'0372346dcae938940c3fc1a146074f75d62a25a738a7e7feccc0eb824ecb1fc3'}
ROOT=Path(READONLY['path']).parent/'sessions'

def number(value):
 need(type(value)in(int,float)and math.isfinite(value)and value>=0,'bounded original clock')
 return value

def load(ref,name):
 raw=checked(ref);module=types.ModuleType(name);module.__file__=ref['path']
 exec(compile(raw,ref['path'],'exec'),module.__dict__)
 return module

def within(ref,directory):
 need(type(ref)is dict and Path(ref['path']).parent==directory,'same original evidence directory')
 return checked(ref)

def missing(meta):
 need(type(meta)is dict and meta.get('relative_path')=='files/explicit-readonly.active.v2.json'
  and meta.get('missing')is True and type(meta.get('exit_code'))is int and meta['exit_code']==40
  and meta.get('automatic_retry')is False,'original active journal absence')

def readonly_header(state):
 last=state.get('explicit_readonly_last_observation');intent=state.get('explicit_readonly_attempt')
 need(type(last)is dict and type(intent)is dict,'original readonly observation and intent')
 need(last.get('schema')=='hepta.explicit-readonly030.recovery-observation.v1'
  and last.get('phase')=='ORIGINAL_RECOVERY_AND_CURRENT_ABSENCE_VERIFIED','complete original readonly recovery phase')
 need(last.get('once_id')==intent.get('once_id') and last.get('task_id')==intent.get('bound',{}).get('task_id'),
  'same original readonly once and task')
 for key in ('start_observed','cleanup_known','original_recovery_verified','current_absence_verified','recovery_cleanup_verified'):
  need(last.get(key)is True,'readonly positive recovery proof: '+key)
 for key in ('original_cleanup_verified','normal_close_succeeded','business_goal_verified','model_inference_performed',
  'grants_action_authority','outer_release_is_inner_proof','normal_close_failure_rewritten','automatic_retry',
  'captured_initial_view_after_recovery_reclassified_as_business_success'):
  need(last.get(key)is False,'readonly original failure and authority preserved: '+key)
 for key in ('host_target_app_inputs','physical_input_count'):
  need(type(last.get(key))is int and last[key]==0,'readonly no input: '+key)
 return last,intent

def recovery_file(last,name,directory,task,request):
 meta=last['files'][name]
 need(meta.get('relative_path')=='files/explicit-readonly-v2/'+task+'/recovery-'+request+'/'+name
  and type(meta.get('exit_code'))is int and meta['exit_code']==0
  and meta.get('grants_action_authority')is False and 'missing'not in meta,'original App recovery file: '+name)
 record=meta['stat'];raw=within(meta['file'],directory)
 need(record.get('uid')==10481 and type(record.get('uid'))is int and record.get('links')==1
  and record.get('bytes')==len(raw) and record.get('mode')==stat.S_IFREG|0o600
  and record.get('before_after_fd_and_path_equal')is True,'original App private file identity: '+name)
 return raw

def owned_ids(journal,wrapper):
 result=set();last=journal.get('last_response')or{}
 for value in (last.get('public_task_location')or{},last.get('public_profile_recent_history')or{}):
  for key in ('observed_owned_task_ids','owned_task_ids'):
   rows=value.get(key,[])
   need(type(rows)is list and all(type(x)is int and x>0 for x in rows),'original owned task IDs')
   result.update(rows)
 for row in (last.get('profile_cleanup')or{}).get('owned_tasks',[]):
  need(type(row)is dict,'original owned task record')
  for key in ('task_id','parent_task_id'):
   if key in row:result.add(wrapper.integer(row[key],1))
 return sorted(result)

def inner_absence(last,directory,journal,consumer,owned,proof_end):
 current=decode(within(last['current_absence'],directory))
 need(current.get('schema')=='hepta.ordinary-explicit-readonly-consumer.v1.current-absence'
  and current.get('current_absence_verified')is True,'original independent inner absence')
 for key in ('historical_cleanup_rewritten','original_lease_extended','automatic_resume','grants_action_authority'):
  need(current.get(key)is False,'inner absence cannot extend or replace original authority')
 missing(current['active_journal_absence'])
 need(type(current.get('read_commands'))is int and 0<current['read_commands']<=36,'original bounded inner census')
 samples=current['samples'];need(type(samples)is list and len(samples)==2,'exactly two current inner censuses')
 previous=proof_end
 for index,sample in enumerate(samples,1):
  begin=number(sample['started_elapsed_ms']);end=number(sample['finished_elapsed_ms'])
  need(previous<=begin<=end,'ordered inner absence after original recovery');previous=end
  for key in ('display_manager_absent','window_manager_display_absent','owned_leaf_root_live_and_recents_absent',
   'personal_same_package_tasks_not_global_blockers'):
   need(sample.get(key)is True,'complete current inner absence: '+key)
  refs=sample['raw_files'];names={'windows','window-details','activities','displays','recents','processes'}
  need(type(refs)is dict and set(refs)==names,'complete six original census streams')
  raw={}
  for name in sorted(names):
   need(Path(refs[name]['path']).name=='inner-current-'+str(index)+'-'+name+'.txt','original census stream name')
   raw[name]=within(refs[name],directory)
  need(sample['window_states']==consumer.window_state_absence(raw['window-details'],journal['display_id'],set(owned)),
   'recomputed original window absence')
  need(sample['processes']==consumer.process_match_absence(raw['processes'],journal),'recomputed original creator absence')
 return current

def outer_absence(state,release_path):
 directory=release_path.parent
 terminal=decode(checked(pin(directory/'terminal.json')))
 need(terminal.get('generation')==state['generation'] and terminal.get('display_id')==state['display_id']
  and terminal.get('status')=='release_requested' and terminal.get('release_verified')is False
  and terminal.get('requires_independent_owned_display_and_task_absence')is True,'original outer terminal protocol')
 record=decode(checked(pin(directory/'OWNED-RELEASE-QUIESCENCE.json')))
 need(record.get('schema')=='hepta.ordinary-owned-release-quiescence.v1'
  and record.get('generation')==state['generation'] and record.get('display_id')==state['display_id']
  and record.get('deadline_extended')is False and record.get('request_repeated')is False
  and record.get('current_absence_verified')is True,'original outer quiescence')
 deadline=number(record['deadline_host_monotonic']);samples=record['samples']
 need(type(samples)is list and 2<=len(samples)<=128,'bounded original outer sample sequence')
 previous=-1;count=0
 for index,sample in enumerate(samples,1):
  when=number(sample['observed_host_monotonic'])
  need(sample.get('wave')==index and previous<=when<deadline,'original outer wave and deadline');previous=when
  absent=all(sample.get(k)is True for k in ('display_absent','task_and_recents_absent','helper_process_absent'))
  need(all(type(sample.get(k))is bool for k in ('display_absent','task_and_recents_absent','helper_process_absent')),
   'complete original outer absence flags')
  count=count+1 if absent else 0
  need(type(sample.get('consecutive_absence'))is int and sample['consecutive_absence']==count and count<=2,
   'original consecutive outer absence count')
 need(count==2,'two final consecutive outer absence censuses')

def validate_readonly(state,cfg):
 last,intent=readonly_header(state)
 wrapper=load(READONLY,'readonly_release_original030');consumer=load(CONSUMER,'readonly_consumer_original030')
 wrapper.require_state(state,wrapper.read_policy(),READONLY['sha256'])
 need(consumer.require_intent(state)==intent,'exact original intent reconstruction')
 need(intent.get('dispatch_attempted')is True and intent.get('dispatch_outcome')=='INPUT_COMMAND_RETURNED_ZERO',
  'original readonly dispatch observed')
 release_path=Path(cfg['latest_release']['path'])
 need(release_path.name=='STATE-AFTER.json' and ROOT in release_path.parents,'original readonly session release path')
 session=release_path.parent.parent
 need(release_path.parent.name.endswith('-release'),'original ordinary readonly release entry')
 obs_ref=last['observation_ref'];directory=Path(obs_ref['path']).parent
 need(session in directory.parents and Path(obs_ref['path']).name=='OBSERVATION.json','same original session observation')
 original_last=decode(checked(obs_ref))
 need(original_last=={k:v for k,v in last.items()if k!='observation_ref'},'original readonly observation bytes')
 control=state['readonly_controls']['recover'];request=last['recovery_request_id']
 need(control.get('schema')=='hepta.explicit-readonly030.control-subject.v1' and control.get('action')=='recover'
  and control.get('once_id')==intent['once_id'] and control.get('task_id')==intent['bound']['task_id']
  and control.get('dispatch_attempted')is True and control.get('dispatch_outcome')=='INPUT_COMMAND_RETURNED_ZERO'
  and control.get('original_subject_is_not_cleanup_proof')is True and control.get('business_resume_authorized')is False
  and control.get('automatic_retry')is False,'same original recovery control only')
 names=('original-journal.json','RESULT.json','before-retire.json','absence-proof.json','checker-output.txt')
 raw={name:recovery_file(last,name,directory,control['task_id'],request)for name in names}
 need(raw['original-journal.json']==checked(control['journal_ref']) and sha(raw['original-journal.json'])==control['journal_sha256'],
  'exact original recovery journal')
 proof=decode(raw['absence-proof.json']);now=proof['finished_elapsed_ms']
 journal=consumer.lease(raw['original-journal.json'],intent,now)
 need(all(journal[key]==control[key]for key in ('task_id','generation','scope_sha256','target_sha256','expires_elapsed_ms','boot_count','display_id')),
  'original recovery control journal identity')
 validation=wrapper.validate_recovery(proof,decode(raw['RESULT.json']),decode(raw['before-retire.json']),
  raw['checker-output.txt'],journal,control['journal_sha256'],request,state,now)
 need(decode(within(last['recovery_validation'],directory))==validation,'recomputed original recovery proof')
 original_terminal=checked(control['terminal_ref']);current_terminal=checked(pin(directory/'original-failed-terminal.json'))
 need(current_terminal==original_terminal,'original failed normal terminal remains unchanged')
 terminal=decode(original_terminal)
 need(terminal.get('cleanup_known')is False and terminal.get('error')==last.get('original_failure'),
  'original normal failure is not recovery success')
 normal=decode(checked(last['original_normal_observation']))
 need(normal.get('once_id')==intent['once_id'] and normal.get('task_id')==control['task_id']
  and normal.get('cleanup_known')is False,'original failed normal observation')
 missing(last['active_absence'])
 inner_absence(last,directory,journal,consumer,owned_ids(journal,wrapper),now)
 outer_absence(state,release_path)
 return 'original030-readonly-recovery-and-outer-release'

def validate_latest_release(released,cfg):
 need(released['released']is True and released['status']=='OWN_HELPER_DISPLAY_TASK_ABSENCE_VERIFIED'
  and released['physical_change_latched']is False and released['apk_sha256']==MAIN
  and released['phone_boot']==cfg['phone_boot'],'latest actual030 released helper')
 if released.get('explicit_readonly_attempt')or released.get('explicit_readonly_last_observation'):
  need(not released.get('general_last_observation'),'readonly release cannot substitute a general observation')
  return validate_readonly(released,cfg)
 last=released['general_last_observation']
 need(last['active']is False and last['cleanup_known']is True,'latest actual030 business idle with known cleanup')
 return 'original030-general-release'
