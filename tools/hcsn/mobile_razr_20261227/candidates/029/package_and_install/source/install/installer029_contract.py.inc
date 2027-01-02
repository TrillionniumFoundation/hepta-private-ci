def require_native_cleanup_known():
 parent=NPU_UNKNOWN_CLEANUP.parent
 need(parent.is_dir() and parent.resolve()==parent,'native qualification root changed')
 try:NPU_UNKNOWN_CLEANUP.lstat()
 except FileNotFoundError:return
 need(False,'INSTRUMENTATION_UNKNOWN_CLEANUP_REQUIRES_ORIGINAL_OWNER_RESOLUTION')

def require_upgrade_metadata(binding,parent,signing,signed,build):
 need(type(binding) is dict and set(binding)==UPGRADE_KEYS and binding['schema']==UPGRADE_SCHEMA,'closed ordinary029 binding required')
 need(parent['schema']=='hepta.hcsn.ordinary-package-upgrade028-binding.v1'
      and parent['installer']['bytes']==34876 and parent['installer']['sha256']==PARENT_INSTALLER_SHA
      and parent['signed_apk']['sha256']==OLD_APK_SHA,'actual installed028 lineage required')
 need(type(parent['serial']) is str and re.fullmatch('[A-Za-z0-9._:-]+',parent['serial'])
      and type(parent['boot_id']) is str and re.fullmatch('[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}',parent['boot_id']),
      'original private device identity required')
 need(binding['serial']==parent['serial'] and binding['boot_id']==parent['boot_id']
      and binding['certificate_sha256']==parent['certificate_sha256']==CERT,'same device boot and certificate required')
 need(binding['dependencies']==parent['dependencies'] and binding['tools']==parent['tools'],'original guards/tools changed')
 need(binding['runtime_config']==RUNTIME_SNAPSHOT,'actual E1 GPU runtime snapshot required')
 need(binding['evidence']==signing['evidence'] and binding['build_result']==signing['evidence']['actual029_build'],'signing evidence closure differs')
 need(binding['signature_input']['path']==str(RELEASE/'SIGNING-INPUT.json')
      and binding['signature_result']['path']==str(RELEASE/'sign-r1/RESULT.json')
      and binding['signed_apk']['path']==str(RELEASE/'sign-r1/hepta-local-0.568766029.0-hcsn-local-bg.apk')
      and binding['signed_apk']['bytes']==110207648 and binding['signed_apk']['sha256']==SIGNED029_SHA,'actual signed029 required')
 need(signing['version_code']==568766029 and signing['version_name']=='0.568766029.0-hcsn-local-bg'
      and signing['certificate_sha256']==CERT and signing['qualification_ready'] is True
      and signing['application_id']==PKG and signing['schema']=='hepta.hcsn029.functional-android-signing-input.v1'
      and signing['output_dir']==str(RELEASE/'sign-r1') and signing['package_scope']==FUNCTIONAL_SCOPE
      and signing['source_restoration_claimed'] is False,'actual029 functional signing identity required')
 for k in ('aapt2','java','apksigner'):need(binding['tools'][k]==signing['tools'][k],'signing tool differs')
 need(signed['schema']=='hepta.hcsn029.functional-signed-apk.v1' and signed['passed'] is True and signed['signed'] is True
      and signed['signer_invocations']==1 and signed['input_sha256']==binding['signature_input']['sha256']
      and signed['actual_signed_apk']==binding['signed_apk'] and signed['certificate_sha256']==CERT
      and signed['original_payload_unchanged'] is True and signed['no_internet_permission'] is True
      and signed['phone_operations']==0 and signed['automatic_retry'] is False and signed['package_scope']==FUNCTIONAL_SCOPE,
      'actual single same-certificate029 signing required')
 need(build['schema']=='hepta.029.functional-flight-async-build.v1' and build['passed'] is True
      and build['version_code']==568766029 and build['version_name']=='0.568766029.0-hcsn-local-bg'
      and build['package_scope']==FUNCTIONAL_SCOPE and build['unsigned_apk_built'] is True
      and build['minimum_android_api']==31 and build['target_android_api']==35
      and build['signed'] is False and build['installed'] is False and build['phone_operations']==0
      and build['original_inputs_unchanged'] is True and build['business_phone_qualified'] is False
      and build['main028_class_preserved'] is True and build['prepared_input_overlays_preserved'] is True
      and build['prepared_input_overlay_count']==8 and build['source_restoration_claimed'] is False,'actual functional029 HOST build required')
 need({k:build['apk'][k] for k in ('path','bytes','sha256')}==metadata_pin(signing['unsigned_apk'])
      and build['apk']['signed'] is False,'exact unsigned APK linkage required')
 return {'serial':parent['serial'],'boot_id':parent['boot_id']}

def require_parent_install(binding,parent,installed,identity):
 need(binding['parent_install_result']==PARENT_INSTALL_RESULT and installed['binding']==binding['parent_install_binding'],
      'actual028 successful install record required')
 need(installed['schema']=='hepta.hcsn.package-upgrade-result.v1' and installed['passed'] is True
      and installed['installed'] is True and installed['install_attempted'] is True and installed['mode']=='install-once'
      and installed['install_outcome']=='PACKAGE_IDENTITY_OBSERVED' and installed['signed_apk']==parent['signed_apk'],
      'actual028 package installation did not complete')
 after=installed['identity_after']
 need(after['serial']==identity['serial'] and after['boot_id']==identity['boot_id']
      and after['sha256']==OLD_APK_SHA and after['version_code']==568766028
      and after['version_name']=='0.568766028.0-hcsn-local-bg','actual028 installed identity differs')
 for key in ('accessibility_settings_preserved','other_preferences_preserved','runtime_config_preserved','selection_preserved','main_screen_observation_preserved'):
  need(installed[key] is True,'parent installation did not preserve '+key)
 for key in ('android_inputs','activity_launches','task_deletions','old_model_files_deleted'):need(type(installed[key]) is int and installed[key]==0,'parent install exceeded scope')
 for key in ('runtime_migrated','runtime_migration_attempted','automatic_retry','package_data_cleared'):need(installed[key] is False,'parent install changed runtime or package data')
 return {'install_result':PARENT_INSTALL_RESULT,'historical_installed028_verified':True,'current_live_idle_verified':False}

def require_current_release(binding,identity,released,state,quiet):
 need(binding['current_release_state']==RELEASE_STATE and binding['current_release_result']==RELEASE_RESULT
      and binding['current_release_quiescence']==RELEASE_QUIESCENCE,'actual E1 release evidence required')
 need(released['schema']=='hepta.ordinary-owned-ui.v1.result' and released['command']=='release'
      and released['passed'] is True and released['owned_release_verified'] is True
      and released['operation_lock_acquired'] is True and released['state']==RELEASE_STATE
      and state['status']=='OWN_HELPER_DISPLAY_TASK_ABSENCE_VERIFIED' and state['released'] is True,'independent release absence required')
 current=released['installed_current']
 need(current['serial']==identity['serial'] and current['phone_boot']==identity['boot_id']
      and current['apk_sha256']==OLD_APK_SHA and current['version_code']==568766028
      and current['version_name']=='0.568766028.0-hcsn-local-bg' and current['uid']==USERS[0]
      and state['apk_sha256']==OLD_APK_SHA and state['phone_boot']==identity['boot_id'],'released actual028 identity differs')
 need(state['start_attempted'] is True and state['business_start_observed'] is True
      and state.get('business_task_id') is None and state['general_task_id']=='e0314979578040ad85d4a3004616ea81'
      and state['selection_mode']=='general' and state['target_package']=='ctrip.android.view' and state['target_user']==10
      and state['expected_profile']==GPU_RUNTIME['model_profile'] and state['expected_compute']=='gpu','actual E1 GPU/Ctrip scope required')
 business=released['business']
 need(business['domain']=='hepta.general-app-controller-state.v1' and business['task_id']==state['general_task_id']
      and business['owner_sha256']==state['instruction_sha256'] and business['phase']=='terminal'
      and business['start_observed'] is True and business['business_started'] is True and business['active'] is False
      and business['cleanup_known'] is True and business['goal_verified'] is False
      and business['error']=='HCSN_SEARCH_REQUEST_RETIRED_OR_CHANGED' and business['recovered_current_absence'] is False
      and business['target']['package']=='ctrip.android.view' and business['target']['user']==10
      and business['legacy_control_synthesized'] is False and business['tool_workflow_claimed_complete'] is False,
      'actual E1 business cleanup and original failure must remain explicit')
 need(released['app_cleanup_claimed'] is False and type(state['hepta_ui_inputs']) is int and state['hepta_ui_inputs']==1,
      'outer release must not relabel business cleanup or Start history')
 for k in ('main_screen_inputs','cover_screen_inputs','business_app_inputs','host_external_model_requests','direct_private_mutations'):need(released[k]==0,'release out-of-scope operation')
 for k in ('old_history_reconstructed','missing_history_declared_pass','automatic_retry','other_tasks_modified'):need(released[k] is False,'release changed history or scope')
 need(released['operation_lock_wait']['original_deadline_extended'] is False
      and released['operation_lock_wait']['phone_commands_retried'] is False,'release deadline/retry changed')
 need(quiet['schema']=='hepta.ordinary-owned-release-quiescence.v1'
      and quiet['generation']==state['generation'] and quiet['display_id']==state['display_id']
      and quiet['current_absence_verified'] is True and quiet['deadline_extended'] is False
      and quiet['request_repeated'] is False and len(quiet['samples'])>=2,'same independent release quiescence required')
 for row in quiet['samples'][-2:]:
  need(row['display_absent'] is True and row['task_and_recents_absent'] is True and row['helper_process_absent'] is True,'owned resources not absent')
 return {'release_result':binding['current_release_result'],'release_state':RELEASE_STATE,
  'quiescence':binding['current_release_quiescence'],'historical_owned_release_verified':True,
  'original_business_goal_verified':False,'original_business_error':business['error'],'current_live_idle_verified':False}

def configure_upgrade(binding):
 global SERIAL,BOOT,SELECTION_API
 need(type(binding) is dict and set(binding)==UPGRADE_KEYS,'closed ordinary029 binding required')
 parent_pin=metadata_pin(binding['parent_install_binding'])
 need(parent_pin==PARENT_INSTALL_BINDING,'fixed actual028 binding required')
 parent=decode(pinned(parent_pin));signing=decode(pinned(metadata_pin(binding['signature_input'])))
 signed=decode(pinned(metadata_pin(binding['signature_result'])));build=decode(pinned(metadata_pin(binding['build_result'])))
 identity=require_upgrade_metadata(binding,parent,signing,signed,build)
 parent_install=require_parent_install(binding,parent,decode(pinned(metadata_pin(binding['parent_install_result']))),identity)
 require_gpu_runtime(pinned(metadata_pin(binding['runtime_config'])))
 pinned(RELEASE_DRIVER)
 release_proof=require_current_release(binding,identity,decode(pinned(metadata_pin(binding['current_release_result']))),
  decode(pinned(metadata_pin(binding['current_release_state']))),decode(pinned(metadata_pin(binding['current_release_quiescence']))))
 gate_pin=metadata_pin(binding['functional_successor_gate'])
 need(gate_pin==FUNCTIONAL_GATE,'exact actual029 functional gate required')
 gate=module(gate_pin,'hepta029_installer_readonly_successor')
 proof=gate.verify_actual029({'build_result':binding['build_result'],'sign_result':binding['signature_result'],
  'signing_input':binding['signature_input'],'signed_apk':binding['signed_apk']})
 need(proof['passed'] is True and proof['phone_operations']==0 and proof['current_phone_idle_verified'] is False
      and proof['functional_scope']['scope']==FUNCTIONAL_SCOPE and proof['functional_scope']['business_phone_qualified'] is False,
      'HOST-only qualified functional proof required')
 for pin in binding['evidence'].values():pinned(pin)
 selection=original_selection_api(binding['dependencies']['ordinary_task_driver.py'])
 SERIAL=identity['serial'];BOOT=identity['boot_id'];SELECTION_API=selection
 return {'schema':'hepta.029.normal-functional-upgrade-host-lineage.v1','signed_input_sha256':binding['signature_input']['sha256'],
  'signed_apk':binding['signed_apk'],'runtime_config':binding['runtime_config'],'runtime_semantics':GPU_RUNTIME,
  'functional_successor':proof,'actual_parent_install':parent_install,'latest_owned_release':release_proof,
  'instrumentation_unknown_cleanup_latch':str(NPU_UNKNOWN_CLEANUP),'latch_must_be_absent_before_any_phone_command':True,
  'original_live_idle_guard_required':True,'current_live_idle_verified':False,'repair_install_exception':False,
  'historical_cleanup_rewritten':False,'phone_operations':0}
