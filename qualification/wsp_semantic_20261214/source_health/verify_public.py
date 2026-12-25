"""Verify the public aggregate contract; no private input or network required."""
from pathlib import Path
import hashlib
import json


def main():
    root = Path(__file__).resolve().parent
    manifest = json.loads((root/'manifest.json').read_text())
    names = (root/'PUBLISH_FILES.txt').read_text().splitlines()
    assert len(names) == len(set(names))
    assert all('/' not in name and name and not name.startswith('.') for name in names)
    assert set(manifest['files']) == set(names)-{'manifest.json', 'verification.json'}
    for name, expected in manifest['files'].items():
        raw = (root/name).read_bytes()
        assert len(raw) == expected['bytes'] and hashlib.sha256(raw).hexdigest() == expected['sha256'], name
    result = json.loads((root/'result.json').read_text())
    clock = json.loads((root/'clock_result.json').read_text())
    offline = json.loads((root/'offline_contract_result.json').read_text())
    receipts = json.loads((root/'execution_receipts.json').read_text())
    predicate = json.loads((root/'restart_predicate_review.json').read_text())
    assert result['read_only'] and result['native_calls'] == result['network_requests_by_this_audit'] == result['production_writes'] == result['orders_sent'] == 0
    assert result['feed']['data_state'] == 'CAPTURE_UNAVAILABLE' and result['feed']['quote_fresh_now'] is False
    assert result['feed']['counts'] == {'FAILURE': 254, 'QUOTE': 0}
    assert all(not item['lexists'] for item in result['socket_metadata'])
    assert result['matching_proc_net_unix_entries'] == 0
    diagnostic = result['feed']['single_common_tool_diagnostic']
    assert diagnostic['exit_code'] == 4 and diagnostic['reason_code'] == 'SOCKET_CONNECT_FAILED' and diagnostic['stdout_chars'] == 0
    assert result['source_health']['latest_source_quote_ms'] == clock['latest_valid_quote']['observed_at_ms'] == 1793768352990
    assert result['source_health']['usable'] == 0 and result['source_health']['unusable'] == 24
    assert result['source_health']['cached_result_may_grant_ready'] is False
    assert clock['authenticated_endpoints'] == clock['source_files_at_start'] == 3244
    assert clock['full_chains_verified'] + clock['ended_older_files_bounded_without_full_reparse'] == 3244
    assert clock['full_chains_verified'] == 1905 and not clock['source_errors'] and not clock['new_paths_during_scan']
    assert clock['datasets_scanned'] == 116 and not clock['dataset_errors']
    assert 'source_path' not in clock['latest_valid_quote']
    for horizon, label in clock['last_existing_observed_label_by_horizon'].items():
        assert label['anchor_ms'] + int(horizon)*1000 <= label['outcome_observed_at_ms'] <= label['anchor_ms']+int(horizon)*1000+5000
        assert label['outcome_observed_at_ms'] <= label['outcome_available_at_ms']
        assert label['outcome_observed_at_ms'] <= clock['latest_valid_quote']['observed_at_ms']
    cache = result['complete_driver_quote_metadata_clock_check']
    assert len(cache['driver_caches']) == 3
    assert all(row['walk_complete'] and row['quote_object_count'] == 60 for row in cache['driver_caches'])
    assert max(row['all_quote_metadata_maxima']['observed_at_ms'] for row in cache['driver_caches']) < clock['latest_valid_quote']['observed_at_ms']
    assert result['configured_completed_history_source_count'] == result['actual_trainer_completed_history_source_count'] == 0
    bins = result['execution_release_identity']['selected_binaries']
    assert [row['matches_manifest'] for row in bins] == [True, False]
    assert bins[0]['actual']['sha256'] == bins[0]['manifest_sha256']
    assert bins[1]['actual']['sha256'] != bins[1]['manifest_sha256']
    assert predicate['inspected_source_commit'] == result['execution_release_identity']['manifest_declared_source_sha']
    assert len(predicate['direct_error_branches']) == 6
    assert offline['passed'] and offline['test_count'] == len(offline['tests']) == 32
    assert all(t['passed'] for t in offline['tests'])
    assert offline['observed_source_status_sha256'] == result['source_health']['status_sha256']
    for name, source in offline['source_definitions'].items():
        assert result['source_files'][name]['sha256'] == source['sha256']
    assert len(receipts['completed_jobs']) == 6
    for job in receipts['completed_jobs']:
        assert job['exit_code'] == 0 and job['state'] == 'succeeded' and job['output_complete'] and job['output_durable'] and job['terminal_publication_confirmed']
    retired = receipts['original_discovery_identity_retirement']
    assert retired['future_original_launch_fenced'] and retired['original_request_must_not_be_replayed']
    assert retired['historical_execution_outcome'] == 'unknown' and retired['current_process_quiescence_verified'] is False
    assert result['conclusion']['outage_repaired'] is False and result['conclusion']['new_independent_efficacy_samples_obtained'] == 0
    assert result['prior_root_historical_source_observation']['new_requests_in_this_audit'] == 0
    # Aggregate reports may contain source receipt hashes and last clock bounds,
    # but never raw prices, account/order records, model activations or weights.
    forbidden = {'bid', 'ask', 'mid', 'account_id', 'order_id', 'orders', 'positions', 'token', 'password', 'activations', 'weight_values'}
    def inspect(value):
        if isinstance(value, dict):
            assert not forbidden.intersection(value)
            for child in value.values(): inspect(child)
        elif isinstance(value, list):
            for child in value: inspect(child)
    for value in (result, clock, receipts, predicate, offline): inspect(value)
    verified = {'schema': 'hepta.wsp.source-health-public-verification.v1', 'verified': True,
                'public_files': len(names), 'manifest_sha256': hashlib.sha256((root/'manifest.json').read_bytes()).hexdigest(),
                'scope': 'Hash/whitelist, aggregate clocks, explicit lineage mismatch, pinned offline checks and terminal receipts; no new runtime or market recovery.'}
    (root/'verification.json').write_text(json.dumps(verified, indent=2)+'\n')
    print(json.dumps(verified, indent=2))


if __name__ == '__main__':
    main()
