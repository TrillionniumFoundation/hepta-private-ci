"""Read-only diagnosis of fixed GitHub run artifacts; no CI/test execution."""
from pathlib import Path
import hashlib
import json
import zipfile

p=Path(__file__).resolve().parent
run=json.loads((p/'run.json').read_text())
artifacts=json.loads((p/'artifacts.json').read_text())['artifacts']
sha='59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88'
assert run['id']==43729710156 and run['head_sha']==sha and run['run_attempt']==1
selection=[('protocol-contract',132859243682,14170447697),('cross-arch-cost (x64)',132859243670,14167774072),('cross-arch-cost (arm64)',132859243865,14168246168)]
observations=[]
for name,job_id,artifact_id in selection:
    meta=next(a for a in artifacts if a['id']==artifact_id)
    assert meta['workflow_run']['id']==run['id'] and meta['workflow_run']['head_sha']==sha
    archive=p/f'artifact-{artifact_id}.zip'
    raw_archive=archive.read_bytes()
    assert len(raw_archive)==meta['size_in_bytes']
    assert 'sha256:'+hashlib.sha256(raw_archive).hexdigest()==meta['digest']
    with zipfile.ZipFile(archive) as z:
        manifest=json.loads(z.read('from-zero-native/manifest.json'))
        child=json.loads(z.read('from-zero-native-host/child-result.json'))
        controller=json.loads(z.read('from-zero-native-host/controller-result.json'))
        raw=z.read('from-zero-native/confirmation/report.json')
        report=json.loads(raw)
        report_sha=hashlib.sha256(raw).hexdigest()
        stage=manifest['terminal']['acceptance_stages']['confirmation_report']
        assert stage['retained_report']['sha256']==stage['before_validation']['sha256']==report_sha
        assert manifest['confirmation_observation']['sha256']==report_sha
        assert manifest['source_before']['commit']==manifest['source_after']['commit']==sha
        assert manifest['failures']==['CONFIRMATION_TARGET']
        assert manifest['all_named_tests_passed'] and all(r['passed'] and r['process']['exit_code']==0 and not r['process']['timed_out'] for r in manifest['runs'])
        assert report['finite_target_met'] is False and report['invariant_target_met'] is True and report['same_packet_sequence_in_both_runs'] is True
        phases=[]
        for ph,summary in zip(report['phases'],manifest['confirmation_observation']['phases'],strict=True):
            phases.append({
                'mode':ph['mode'],'workers':ph['workers'],'requested_window_ns':ph['requested_window_ns'],
                'client_confirmed_transactions':ph['client_confirmed_transactions'],
                'client_confirmed_before_original_window_end':ph['client_confirmed_before_original_window_end'],
                'finite_business_target_met':ph['finite_business_target_met'],
                'invariant_target_met':ph['invariant_target_met'],'no_attack_accepted':ph['no_attack_accepted'],
                'independent_client_confirmation_present':ph['independent_client_confirmation'] is not None,
                'observed_success_latency_ns':summary['business']['observed_success_latency_ns'],
                'business_start_delay_ns':summary['business']['business_start_delay_ns'],
                'unconfirmed_latency_lower_bound_ns':summary['business']['unconfirmed_latency_lower_bound_ns'],
                'verification_errors':ph['verification_errors'],
            })
        observations.append({
            'job_name':name,'job_id':job_id,'job_url':f"https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/{run['id']}/job/{job_id}",
            'artifact_id':artifact_id,'artifact_name':meta['name'],'archive_bytes':len(raw_archive),'archive_sha256':meta['digest'][7:],
            'confirmation_report_sha256':report_sha,'confirmation_report_bytes':len(raw),
            'actual_failure':'CONFIRMATION_TARGET','all_named_tests_passed':True,'named_tests_count':len(manifest['runs']),
            'native_execution_completed':manifest['terminal']['native_execution_completed'],
            'acceptance_stages':{k:{'status':v['status'],'error':v['error']} for k,v in manifest['terminal']['acceptance_stages'].items()},
            'host_errors':child['host_errors'],'native_child_exit':child['native_child_exit'],
            'systemd_run_exit':controller['systemd_run_exit'],'final_host_errors':controller['final_host_errors'],
            'host_limits':controller['parent_lease']['parent_identity']['limits'],
            'report_top_level_flags':{k:report[k] for k in ('finite_target_met','invariant_target_met','same_packet_sequence_in_both_runs','public_network_ready','work_profile_qualified','production_activation')},
            'phases':phases,
        })
result={
    'run_id':run['id'],'run_attempt':run['run_attempt'],'source_commit':sha,'source_tree':run['head_commit']['tree_id'],
    'run_url':run['html_url'],'run_created_at_utc':run['created_at'],'run_conclusion':run['conclusion'],
    'method':'Read original job logs plus three GitHub artifacts with verified SHA-256; inspect source files at the same commit, verifying Git blob IDs.',
    'observations':observations,
    'verdict':'The three jobs fail at the same deliberate fail-closed business-confirmation acceptance predicate, backed by a measured finite-window confirmation shortfall under pressure. No compiler, format, named-native-test or Host setup failure is indicated by these artifacts. Detailed runtime bottleneck attribution remains unresolved.',
    'no_ci_rerun':True,'no_gate_changes':True,
}
(p/'findings.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
print(json.dumps({'run_id':run['id'],'source_commit':sha,'job_failures':[{k:o[k] for k in ('job_name','actual_failure','named_tests_count')} for o in observations],'verified_compressed_bytes':sum(o['archive_bytes'] for o in observations)},indent=2))
