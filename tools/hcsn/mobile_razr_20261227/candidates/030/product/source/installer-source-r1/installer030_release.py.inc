def require_current_release(binding,identity,released,state,quiet):
 need(binding['current_release_state']==RELEASE_STATE and binding['current_release_result']==RELEASE_RESULT
      and binding['current_release_quiescence']==RELEASE_QUIESCENCE,'actual readonly029 release evidence required')
 need(released['schema']=='hepta.ordinary-explicit-readonly029-owned-ui.v1.result' and released['command']=='release'
      and released['passed'] is True and released['owned_release_verified'] is True
      and released['operation_lock_acquired'] is True and released['state']==RELEASE_STATE
      and state['schema']=='hepta.ordinary-explicit-readonly029-owned-ui.v1'
      and state['status']=='OWN_HELPER_DISPLAY_TASK_ABSENCE_VERIFIED' and state['released'] is True,
      'independent current readonly release absence required')
 current=released['installed_current']
 need(current['serial']==identity['serial'] and current['phone_boot']==identity['boot_id']
      and current['apk_sha256']==OLD_APK_SHA and current['version_code']==568766029
      and current['version_name']=='0.568766029.0-hcsn-local-bg' and current['uid']==USERS[0]
      and state['apk_sha256']==OLD_APK_SHA and state['phone_boot']==identity['boot_id'],'released actual029 identity differs')
 need(state['session_id']=='9d2282ef97af4652a7b01ca4e66f0b09'
      and state['generation']=='e4319ea8-9cde-45ac-9c21-19b87b6978a3' and state['display_id']==1053
      and state['instruction_sha256']=='f45072fc6996de5406747956d9bd23f72c84355d1784101e8dec57418cadf137'
      and state['readonly_entry_sha256']==RELEASE_DRIVER['sha256']
      and state['controller_protocol']=='hepta.explicit-readonly029.single-initial-view.cohort1.v1'
      and state['controller_evidence_route']=='hepta.explicit-readonly029.no-model-no-target-input.v1',
      'actual readonly029 owner and source binding required')
 need(state['start_attempted'] is False and state['business_start_observed'] is False
      and state['business_task_id'] is None and state['selection_mode']=='general'
      and state['target_package']=='com.motorola.cn.calculator' and state['target_user']==10
      and state['expected_profile']=='no-model-explicit-readonly' and state['expected_compute']=='none'
      and state['model_inference_authorized'] is False and state['target_app_input_authorized'] is False
      and type(state['hepta_ui_inputs']) is int and state['hepta_ui_inputs']==0 and state['used_inspections']==[]
      and state['physical_change_latched'] is False,'actual no-Start readonly scope required')
 need('business' not in released and released['app_cleanup_claimed'] is False
      and released['model_inference_authorized'] is False and released['business_goal_verified'] is False
      and released['target_app_inputs']==0 and released['physical_input_authorized'] is False
      and released['automatic_retry'] is False and released['other_tasks_modified'] is False,
      'readonly release cannot synthesize business/model success or input authority')
 need(released['operation_lock_wait']['original_deadline_extended'] is False
      and released['operation_lock_wait']['phone_commands_retried'] is False,'release deadline/retry changed')
 need(quiet['schema']=='hepta.ordinary-owned-release-quiescence.v1'
      and quiet['generation']==state['generation'] and quiet['display_id']==state['display_id']
      and quiet['current_absence_verified'] is True and quiet['deadline_extended'] is False
      and quiet['request_repeated'] is False and len(quiet['samples'])>=2,'same independent release quiescence required')
 for row in quiet['samples'][-2:]:
  need(row['display_absent'] is True and row['task_and_recents_absent'] is True and row['helper_process_absent'] is True,
       'owned resources not absent')
 return {'release_result':binding['current_release_result'],'release_state':RELEASE_STATE,
  'quiescence':binding['current_release_quiescence'],'historical_owned_release_verified':True,
  'original_business_goal_verified':False,'original_business_start_attempted':False,
  'model_inference_authorized':False,'current_live_idle_verified':False}

def require_accessibility_restoration(binding):
 need(binding['accessibility_restoration']==ACCESSIBILITY_RESTORATION
      and binding['accessibility_binding_gate']==ACCESSIBILITY_MODULE,'frozen actual accessibility inputs required')
 restored=decode(pinned(ACCESSIBILITY_RESTORATION))
 need(restored['schema']=='hepta.restore-requested-local-accessibility.v1' and restored['passed'] is True
      and restored['complete_idle_after'] is True and restored['preferences_preserved'] is True
      and restored['physical_observation_preserved'] is True and restored['other_services_removed'] is False
      and restored['settings_restored'] is True and restored['setting_write_attempted'] is True
      and restored['automatic_retry'] is False and restored['main_screen_inputs']==0 and restored['cover_screen_inputs']==0
      and restored['previous_helper_release']==RELEASE_STATE,'actual one-time root restoration required')
 need(restored['after']['preferences']==restored['before']['preferences']
      and restored['after']['preferences']['0:files/model/runtime-config.json']==CONFIG_SHA,'restoration changed runtime/preferences')
 for label,pin in [('accessibility-after',ACCESSIBILITY_MANAGER_FIXTURE),('services-after-0',ACCESSIBILITY_SERVICE_FIXTURE)]:
  rows=[r for r in restored['commands'] if r['label']==label]
  need(len(rows)==1 and rows[0]['returncode']==0 and rows[0]['stdout']==pin,'actual restored binding command linkage differs')
 api=module(ACCESSIBILITY_MODULE,'hepta030_historical_accessibility_parser')
 proof=api.require_connected(pinned(ACCESSIBILITY_MANAGER_FIXTURE).decode(),pinned(ACCESSIBILITY_SERVICE_FIXTURE).decode(),
       {'0:enabled_accessibility_services':restored['settings_after'],'0:accessibility_enabled':'1'})
 need(proof['passed'] is True and proof['owner_uid']==USERS[0]
      and proof['settings_only_evidence_accepted'] is False,'actual original restored binding required')
 return {'restoration_result':ACCESSIBILITY_RESTORATION,'source':ACCESSIBILITY_MODULE,
   'historical_connected_proof':proof,'fresh_preinstall_and_postinstall_binding_required':True,
   'current_phone_binding_verified':False,'service_settings_changed_here':False}

def accessibility_connected(self,label,expected_settings):
 api=module(self.b['accessibility_binding_gate'],'hepta030_live_accessibility_parser_'+label.replace('-','_'))
 current_settings=self.accessibility(label+'-settings')
 need(current_settings==expected_settings,'accessibility settings changed before binding observation')
 manager,_=self.call(label+'-manager',['dumpsys','accessibility'])
 service,_=self.call(label+'-service',['dumpsys','activity','services',PKG])
 result=api.require_connected(manager,service,current_settings)
 result['manager_dump']=reference(self.out/(label+'-manager.stdout'))
 result['activity_service_dump']=reference(self.out/(label+'-service.stdout'))
 result['fresh_phone_observation']=True
 pinned(self.b['accessibility_binding_gate']);self.lock_check()
 return result
