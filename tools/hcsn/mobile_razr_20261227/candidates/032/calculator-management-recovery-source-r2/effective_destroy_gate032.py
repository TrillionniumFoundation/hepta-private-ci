"""Pure fixed VD1059 read consumer. No phone operations or release authority."""
import json
import re
import shlex
SERIAL='ZY22LS7WZT'
BOOT='bb5a93d4-42c9-4b5c-98fa-b56646967ade'
GEN='a267aa8b-6379-4a5f-a24a-a63fdb6e71cd'
NAME='hepta-bg-'+GEN
UNIQUE='virtual:com.android.shell,0,'+NAME+',1056'
DEX='/data/local/tmp/hepta-vd1059-remove-mode-r1/probe.dex'
CLASS='org.trillionnium.hepta.tools.Vd1059RemoveModeRead'
FIELDS={'displayId','displayGroupId','type','uniqueId','name','ownerUid','ownerPackageName','flags','removeMode'}
def need(v,s):
 if not v:raise RuntimeError('CALCULATOR032_WM_PROOF: '+s)
def closed_json(raw):
 def pairs(rows):
  d={}
  for k,v in rows:need(k not in d,'DUPLICATE_JSON');d[k]=v
  return d
 v=json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda x:need(False,'NONFINITE_JSON'))
 need(type(v)is dict,'ONE_JSON_OBJECT');return v
def getter_script(digest,deadline):
 need(type(digest)is str and re.fullmatch('[0-9a-f]{64}',digest),'DEX_SHA256')
 need(type(deadline)is int and 0<deadline<10**13,'ABSOLUTE_DEADLINE')
 return ('set -eu; [ "$(id -u)" = 0 ] || exit 71; [ "$(sha256sum '+shlex.quote(DEX)+' | cut -d " " -f 1)" = '+digest+
  ' ] || exit 72; unset LD_PRELOAD LD_AUDIT LD_LIBRARY_PATH; CLASSPATH='+shlex.quote(DEX)+' exec '+
  shlex.join(['/system/bin/app_process','/',CLASS,'--deadline-elapsed-ms',str(deadline),'--artifact-sha256',digest]))
def require_identity(v):
 need(type(v)is dict and v.get('serial')==SERIAL and v.get('boot_id')==BOOT,'HARDWARE_BOOT')
 need(all(type(v.get(k))is int for k in ('uid','pid','tid','start_ticks'))and v['uid']==0 and
  v['pid']>1 and v['tid']>1 and v['start_ticks']>0 and v['pid']not in(16335,16343,16344,23086,30011),'GETTER_IDENTITY')
def require_displays(rows):
 need(type(rows)is list and len(rows)==3,'THREE_IDENTITY_READS')
 for i,(did,gid,kind,unique)in enumerate([(0,0,1,'local:4630947043778501779'),(1,1,1,'local:4630947043778501780'),(1059,2,5,UNIQUE)]):
  r=rows[i];need(type(r)is dict and set(r)==FIELDS,'COMPLETE_DISPLAY_FIELDS')
  need(all(type(r[k])is int for k in ('displayId','displayGroupId','type','ownerUid','flags','removeMode')),'INTEGER_FIELDS')
  need((r['displayId'],r['displayGroupId'],r['type'],r['uniqueId'])==(did,gid,kind,unique),'EXACT_DISPLAY_ORDER_IDENTITY')
  if did==1059:need(r['ownerUid']==0 and r['ownerPackageName']=='com.android.shell'and r['name']==NAME
   and r['flags']==7040 and r['removeMode']==1,'ORIGINAL_VD1059')
def verify_receipt(v,dex,clock,deadline):
 need(v.get('schema')=='hepta.calculator032.vd1059-effective-remove-mode-readonly.v1'and v.get('passed')is True
  and v.get('release_proof')is False and v.get('phase')=='same_identity_effective_destroy_observed','READONLY_SUCCESS')
 need(v.get('effective_query_attempted')is True and v.get('effective_query_returned')is True,'ACTUAL_GETTER_RETURNED')
 for k in ('settings_writes','task_actions','signal_actions','virtual_displays_created','exit_code_requested'):
  need(type(v.get(k))is int and v[k]==0,'NO_MUTATION_'+k)
 for k,n in [('wm_destroy_constant',2),('wm_move_to_primary_constant',1),('effective_remove_content_mode',2)]:
  need(type(v.get(k))is int and v[k]==n,'WM_DESTROY_TWO_NOT_DISPLAYINFO_ONE')
 need(type(dex)is dict and set(dex)=={'path','bytes','sha256'}and type(dex['bytes'])is int and 0<dex['bytes']<=262144
  and re.fullmatch('[0-9a-f]{64}',dex['sha256']),'ACTUAL_PINNED_DEX')
 need(v.get('dex_path')==DEX and type(v.get('dex_bytes'))is int and v['dex_bytes']==dex['bytes']
  and v.get('dex_sha256')==dex['sha256'],'STAGED_DEX')
 need(type(clock)is int and clock>953613197 and type(deadline)is int and deadline==clock+4000,'ORIGINAL_EXPIRED_LEASE_FIXED_READ_BUDGET')
 need(all(type(v.get(k))is int for k in('started_elapsed_ms','finished_elapsed_ms','deadline_elapsed_ms'))
  and clock<=v['started_elapsed_ms']<=v['finished_elapsed_ms']<deadline==v['deadline_elapsed_ms'],'ABSOLUTE_CLOCK')
 require_identity(v.get('identity_before'));require_identity(v.get('identity_after'))
 need(v['identity_before']==v['identity_after'],'READER_IDENTITY_STABLE')
 require_displays(v.get('displays_before'));require_displays(v.get('displays_after'))
 need(v['displays_before']==v['displays_after'],'DISPLAY_IDENTITIES_STABLE')
 return {'effective_wm_destroy_observed':True,'display_id':1059,'unique_id':UNIQUE,'wm_mode':2,
  'display_info_remove_mode':1,'release_proof':False,'allows_signal_by_itself':False}
def verify_command(record,readref,wireless_adb,guard_prefix,dex,clock,deadline):
 # Dependencies below must come from the separately frozen operator, not record.
 need(type(record)is dict and set(record)=={'command','stdout','stderr','receipt'},'EXACT_RAW_REFS')
 c=closed_json(readref(record['command']));out=readref(record['stdout'])
 need(out==readref(record['receipt'])and readref(record['stderr'])==b'','ORIGINAL_STDOUT')
 need(c.get('exit_code')==0 and c.get('automatic_retry')is False,'COMPLETED_ONCE')
 need(type(wireless_adb)is list and wireless_adb[-2:]==['-s','192.168.0.3:45001']
  and SERIAL in guard_prefix and BOOT in guard_prefix,'FROZEN_HARDWARE_TRANSPORT')
 expected=wireless_adb+['shell','-T',guard_prefix+'exec '+shlex.join(['run-as','org.trillionnium.hepta.local','su','-c',getter_script(dex['sha256'],deadline)])]
 need(c.get('argv')==expected,'EXACT_GETTER_COMMAND_NO_SETTER')
 return verify_receipt(closed_json(out),dex,clock,deadline)

