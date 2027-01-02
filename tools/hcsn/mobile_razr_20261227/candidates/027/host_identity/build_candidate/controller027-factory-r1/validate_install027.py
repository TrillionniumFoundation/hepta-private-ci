#!/usr/bin/python3
"""Verify captured normal027 installation files on HOST; never call ADB.
Historical install evidence does not replace current controller/epoch/VD guards.
"""
import hashlib
import json
from pathlib import Path
import re
import stat
import types

INSTALLER_PIN=(28569,'2ed5ab9215e0fe8c92e4d031135c4b724b432be3757460cd4fd3443a0d9c6d5e')

def need(ok,message):
    if not ok:raise ValueError('INSTALL027_EVIDENCE_'+message)

def sha(raw):return hashlib.sha256(raw).hexdigest()
def encoded(value):return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()

def parse(raw):
    def pairs(items):
        value={}
        for key,item in items:need(key not in value,'DUPLICATE_JSON_KEY');value[key]=item
        return value
    return json.loads(raw.decode('utf-8','strict'),object_pairs_hook=pairs,
        parse_constant=lambda _:need(False,'NONFINITE_JSON'))

def read_file(path,maximum=512*1024*1024):
    path=Path(path);a=path.lstat()
    need(path.is_absolute() and path.resolve(strict=True)==path and stat.S_ISREG(a.st_mode)
        and a.st_nlink==1 and 0<=a.st_size<=maximum,'CANONICAL_BOUNDED_FILE')
    raw=path.read_bytes();b=path.lstat()
    need(len(raw)==a.st_size and all(getattr(a,k)==getattr(b,k)
        for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'CHANGED_DURING_READ')
    return raw

def reference(path,maximum=512*1024*1024):
    raw=read_file(path,maximum);return {'path':str(path),'bytes':len(raw),'sha256':sha(raw)}

class Inputs:
    def __init__(self):self.observed={}
    def read(self,pin,maximum=512*1024*1024):
        need(type(pin) is dict and set(pin)=={'path','bytes','sha256'}
            and type(pin['bytes']) is int and pin['bytes']>=0 and type(pin['sha256']) is str
            and re.fullmatch('[0-9a-f]{64}',pin['sha256']) is not None,'CLOSED_FILE_PIN')
        raw=read_file(pin['path'],maximum)
        need((len(raw),sha(raw))==(pin['bytes'],pin['sha256']),'FILE_PIN_MISMATCH')
        if pin['path'] in self.observed:need(self.observed[pin['path']]==pin,'REBOUND_FILE')
        self.observed[pin['path']]=dict(pin);return raw
    def json(self,pin,maximum=32*1024*1024):return parse(self.read(pin,maximum))
    def recheck(self):
        for pin in tuple(self.observed.values()):self.read(pin)

def verified_install(result_pin,binding_pin,installer_pin,inputs):
    need((installer_pin.get('bytes'),installer_pin.get('sha256'))==INSTALLER_PIN,'FROZEN_NORMAL_INSTALLER')
    source=inputs.read(installer_pin,131072)
    module=types.ModuleType('verified_normal027_install_metadata');module.__file__=installer_pin['path']
    exec(compile(source,installer_pin['path'],'exec'),module.__dict__)
    binding=inputs.json(binding_pin);result=inputs.json(result_pin)
    need(binding['installer']==installer_pin and binding['schema']==module.UPGRADE_SCHEMA,'INSTALLER_BINDING')
    parent=inputs.json(binding['parent_install_binding'])
    need((binding['parent_install_binding']['bytes'],binding['parent_install_binding']['sha256'])==
        (module.PARENT_INSTALL_BYTES,module.PARENT_INSTALL_SHA),'ORIGINAL026_BINDING')
    signing=inputs.json(binding['signature_input']);signed=inputs.json(binding['signature_result'])
    build=inputs.json(signing['evidence']['actual027_build'])
    identity=module.require_upgrade_metadata(binding,parent,signing,signed,build)
    need(result['schema']=='hepta.hcsn.package-upgrade-result.v1' and result['passed'] is True
        and result['installed'] is True and result['install_attempted'] is True and result['mode']=='install-once'
        and result['install_outcome']=='PACKAGE_IDENTITY_OBSERVED' and result['preflight_passed'] is True
        and 'error' not in result and result['binding']==binding_pin and result['signed_apk']==binding['signed_apk'],
        'ACTUAL_NORMAL_INSTALL_NOT_SUCCESSFUL')
    for name in ('automatic_retry','runtime_migrated','runtime_migration_attempted','business_phone_qualified',
                 'in_memory_model_slot_directly_observed','package_data_cleared','old_llm_retirement_device_e2e'):
        need(result[name] is False,'UNEXPECTED_INSTALL_CLAIM_'+name)
    for name in ('android_inputs','activity_launches','task_deletions','old_model_files_deleted'):
        need(type(result[name]) is int and result[name]==0,'OUT_OF_SCOPE_OPERATION_'+name)
    for name in ('main_screen_observation_preserved','other_preferences_preserved',
                 'accessibility_settings_preserved','runtime_config_preserved'):
        need(result[name] is True,'PRESERVATION_NOT_OBSERVED_'+name)
    need(type(result['started_unix_ns']) is int and type(result['finished_unix_ns']) is int
        and result['started_unix_ns']<result['finished_unix_ns'],'INSTALL_OBSERVATION_ORDER')
    for phase,version,name,apk_sha in (
        ('identity_before',568766026,'0.568766026.0-hcsn-local-bg',module.OLD_APK_SHA),
        ('identity_after',568766027,'0.568766027.0-hcsn-local-bg',binding['signed_apk']['sha256'])):
        value=result[phase]
        need(value['serial']==identity['serial'] and value['boot_id']==identity['boot_id']
            and value['version_code']==version and value['version_name']==name and value['sha256']==apk_sha,
            'OBSERVED_PACKAGE_IDENTITY_'+phase)
    host=result['host_validation'];lineage=host['upgrade_lineage']
    need(host['phone_operations']==0 and lineage['schema']=='hepta.027.normal-upgrade-host-lineage.v1'
        and lineage['signed_input_sha256']==binding['signature_input']['sha256']
        and lineage['signed_apk']==binding['signed_apk'] and lineage['unsigned_apk']==signing['unsigned_apk']
        and lineage['all_logical_payload_bytes_unchanged'] is True
        and lineage['repair_install_exception'] is False and lineage['original_live_idle_guard_required'] is True,
        'ORIGINAL_HOST_PRODUCT_LINEAGE')
    commands=result['commands'];need(type(commands) is list and commands,'COMPLETE_INSTALL_COMMANDS')
    indexed={};streams={}
    for command in commands:
        label=command['label'];need(type(label) is str and label not in indexed,'UNIQUE_COMMAND_LABEL')
        need(command.get('timed_out',False) is False and type(command.get('returncode')) is int,'COMPLETE_COMMAND_RESULT')
        indexed[label]=command
        streams[label]=(inputs.read(command['stdout'],4194304),inputs.read(command['stderr'],1048576))
    def success(label):
        need(label in indexed and indexed[label]['returncode']==0,'SUCCESSFUL_COMMAND_'+label)
        return streams[label][0]
    need(sum(label=='install-once' for label in indexed)==1
        and re.search(rb'(?m)^Success\s*$',success('install-once')) is not None,'SINGLE_INSTALL_SUCCESS')
    for phase in ('identity-before','identity-preinstall','identity-after'):
        for user,uid in module.USERS.items():
            need(success(phase+'-uid-u'+str(user)).strip()==str(uid).encode(),'SAME_USER_UID_'+phase)
    for user in module.USERS:
        for index,relative in enumerate(module.PREFERENCES):
            labels=[phase+'-u'+str(user)+'-'+str(index) for phase in
                ('preferences-before','preferences-preinstall','preferences-after-install')]
            rows=[(indexed[x]['returncode'],streams[x][0]) for x in labels]
            need(rows[0]==rows[1]==rows[2] and rows[0][0] in (0,40)
                and (rows[0][0]!=40 or rows[0][1]==b''),'EXACT_PREFERENCE_BYTES_PRESERVED')
            if user==0 and index==0:
                need(rows[0][0]==0 and len(rows[0][1])==738 and sha(rows[0][1])==module.CONFIG_SHA,'ORIGINAL_RUNTIME_BYTES')
        for setting in ('enabled-accessibility-services','accessibility-enabled'):
            need(success('accessibility-before-u'+str(user)+'-'+setting).strip()==
                success('accessibility-after-install-u'+str(user)+'-'+setting).strip(),'ACCESSIBILITY_PRESERVED')
        for phase in ('pending-before','pending-preinstall','pending-after'):success(phase+'-u'+str(user))
    censuses=[]
    for name in ('census_before','census_preinstall','census_final'):
        census=inputs.json(result[name])
        need(census['schema']=='hepta.package-upgrade.readonly-census.v1'
            and census['users']=={str(k):v for k,v in module.USERS.items()}
            and census['no_extra_virtual_displays'] is True and census['phone_input'] is False
            and census['in_memory_model_slot_directly_observed'] is False,'ORIGINAL_CENSUS_'+name)
        for side in ('active_before','active_after'):
            need(set(census[side])=={'0','10'} and all(row['markers_absent'] is True
                and row['java_model_slot_observed'] is False for row in census[side].values()),'ORIGINAL_ACTIVE_ABSENT_'+name)
        need(census['workers']['owned_helper'] is None and not census['workers']['busy'],'BUSY_WORKER_IN_CENSUS')
        censuses.append(census['completed_host_monotonic'])
    need(all(type(x) in (int,float) for x in censuses) and censuses[0]<censuses[1]<censuses[2],
        'THREE_ORDERED_ORIGINAL_CENSUSES')
    intent_pin=reference(module.RELEASE/'INSTALL-EXECUTION-INTENT.json',1048576);intent=inputs.json(intent_pin)
    need(intent['schema']=='hepta.hcsn.install-once.v1' and intent['signed_apk']==binding['signed_apk']
        and intent['source_apk_sha256']==module.OLD_APK_SHA and intent['serial']==identity['serial']
        and intent['boot_id']==identity['boot_id'] and intent['maximum_install_invocations']==1
        and intent['automatic_retry'] is False and intent['runtime_config_preserved'] is True,
        'ORIGINAL_PERSISTED_INSTALL_ONCE_INTENT')
    inputs.read(binding['signed_apk']);inputs.recheck()
    return {'schema':'hepta.027.actual-normal-install-evidence.v1','passed':True,
        'install_result':result_pin,'install_binding':binding_pin,'installer':installer_pin,
        'signature_input':binding['signature_input'],'signature_result':binding['signature_result'],
        'signed_apk':binding['signed_apk'],'unsigned_apk':signing['unsigned_apk'],
        'build_result':signing['evidence']['actual027_build'],'execution_intent':intent_pin,
        'three_original_live_censuses_verified':True,'original_runtime_and_preferences_preserved':True,
        'same_user_uids_observed':True,'single_install_success_observed':True,
        'factory_phone_operations':0,'current_device_observed_by_factory':False,
        'htp_execution_inferred':False,'business_success_inferred':False,
        'current_controller_identity_lock_epoch_vd_guards_still_required':True}
