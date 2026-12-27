"""Saved-record checks for one already-completed MCP transaction; no numerical execution."""
import hashlib
import json
import re

TOOL = 'weight_gzip_f64_value_transaction'
GZIP_TOOLS = {'weight_gzip_f64_patch', 'weight_gzip_f64_subject',
              'weight_gzip_f64_validate', 'weight_gzip_f64_restore', TOOL}
IMPLEMENTATION = '9573c412241ad341b166d24a754659de182bcd1bbcbedba56a6bd9a10309e27a'
OWNER = '3629d72928a694f8aa023acfda5544583db9a959c62144bb0ec50b3c389b9adb'
R3 = '90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff'
R1 = 'fcfcab250494f24bdbf63d086aa6b8246ac35e13f4978cfb432eb033feb29348'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'duplicate JSON key')
        result[key] = value
    return result


def parse(raw):
    def invalid(value):
        raise ValueError('non-finite JSON constant: ' + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)


def count(value, expected, label):
    require(type(value) is int and value == expected, label)


def completed_original(protocol, request_raw, outcome_raw, original_gzip, restored_gzip):
    record, outcome = parse(request_raw), parse(outcome_raw)
    require(record['schema'] == 'hepta.weight.gzip-f64-real24-transaction-request.v1', 'original request schema')
    require(record['request'] == protocol['transaction_request'] and
            record['roots'] == protocol['ordered_owner_roots'] and record['state'] == protocol['owner_state'] and
            record['owner'] == OWNER and record['implementation'] == IMPLEMENTATION and
            record['kernel'] == protocol['kernel_identity'], 'same complete request/roots/state/owner')
    require(hashlib.sha256(request_raw).hexdigest() == outcome['request_digest'], 'original request record digest')
    require(outcome['schema'] == 'hepta.weight.gzip-f64-real24-transaction-outcome.v1' and
            outcome['transaction_request_id'] == record['request']['request_id'] and
            outcome['saved_value_status'] == 'KNOWN_STRICT_COMMON_LAW_ROOT_LOSS', 'original completed loss outcome')
    require(outcome['complete_original_gzip_restored'] is True and outcome['failed_candidate_preserved'] is True and
            outcome['one_retained_owner_transaction'] is True, 'completed original restoration')
    require(original_gzip == restored_gzip and hashlib.sha256(restored_gzip).hexdigest() == R3 and
            outcome['source_gzip_sha256'] == R3, 'complete restored gzip equals original bytes')
    for key in ('production_eligible', 'model_quality_admitted', 'NDU_quality_admitted',
                'source_modified', 'incumbent_pointer_modified'):
        require(outcome[key] is False, 'original research-only flag: ' + key)
    count(outcome['new_native_value_calls'], 0, 'original no new value calls')
    count(outcome['new_Actor_DP_training_or_candidate_selection_calls'], 0, 'original no new model calls')
    count(outcome['native_forward_source_generation'], 0, 'original forward source generation')
    count(outcome['native_inverse_source_generation'], 1, 'original inverse source generation')
    subject = outcome['forward_subject']
    require(subject['owner_sha256'] == OWNER and subject['kernel'] == protocol['kernel_identity'] and
            subject['source_sha256'] == R3 and subject['target_sha256'] == R1 and
            subject['artifact_id'] == protocol['forward_artifact_id'], 'same complete forward subject')
    count(subject['generation'], 1, 'original published generation')
    validation = outcome['validation_outcome']
    require(validation['accepted_research_evidence'] is False and validation['recovery_complete'] is True
            and validation['gate']['passed'] is False, 'rejected value gate and completed inverse')
    evidence = validation['gate']['evidence']
    require(evidence['completed_saved_value_evidence'] is True and evidence['value_rejection'] is True and
            evidence['fresh_native_or_reference_value_validation'] is False and
            evidence['reason'] == 'six_strict_common_law_root_losses', 'prior known value rejection, not a new evaluation')
    prior = evidence['previous_original46686']
    require(prior['original46686_admitted'] is False and len(prior['old_failed_indices']) == 23 and
            len(prior['new_failed_indices']) == 4 and prior['structural_and_value_rejections_are_separate'] is True,
            'retain both original structural refusals')
    roots = evidence['strict_negative_root_bounds']
    require(len(roots) == 6 and all(x['strict_loss_enclosure'] is True for x in roots), 'six original negative bounds')
    require(outcome['restored_artifact_id'] == protocol['restored_artifact_id'], 'same restored artifact')
    return record, outcome


def tool_payload(result):
    require(result.get('isError') is None or result.get('isError') is False, 'MCP tool error')
    content = result.get('content')
    require(type(content) is list and len(content) == 1 and type(content[0]) is dict and
            content[0].get('type') == 'text' and type(content[0].get('text')) is str, 'one complete text tool result')
    value = parse(content[0]['text'])
    require(type(value) is dict, 'tool result object')
    if result.get('structuredContent') is not None:
        require(result['structuredContent'] == value, 'structured and text tool result agree')
    return value


def initialized(result, version):
    require(result.get('protocolVersion') == version, 'same frozen MCP protocol version')
    require(type(result.get('capabilities')) is dict and type(result['capabilities'].get('tools')) is dict,
            'server advertises tools')
    # Implementation::from_build_env is compiled inside rmcp, not this binary.
    # Binary identity is independently pinned; this checks the actual SDK label.
    require(type(result.get('serverInfo')) is dict and result['serverInfo'].get('name') == 'rmcp' and
            result['serverInfo'].get('version') == '3.9.0', 'actual SDK-reported server label')
    return {'protocol_version': version, 'server_info': result['serverInfo']}


def catalog(result):
    tools = result.get('tools')
    require(type(tools) is list and 6 <= len(tools) <= 512 and result.get('nextCursor') is None,
            'one complete bounded tool catalog')
    names = [x.get('name') for x in tools]
    require(all(type(x) is str for x in names) and len(set(names)) == len(names), 'unique canonical tool names')
    require(set(x for x in names if x.startswith('weight_gzip_f64_')) == GZIP_TOOLS and
            'request_history' in names, 'five research gzip routes plus audit observer')
    value = next(x for x in tools if x['name'] == TOOL)
    schema = value['inputSchema']
    required = {'request_id', 'patch', 'value_contract_path', 'value_contract_sha256'}
    require(schema.get('type') == 'object' and schema.get('additionalProperties') is False and
            set(schema.get('required', [])) == required and set(schema.get('properties', {})) == required,
            'closed typed transaction schema')
    annotations = value.get('annotations', {})
    require(annotations.get('readOnlyHint') is False and annotations.get('idempotentHint') is True,
            'general mutation route not mislabeled read-only')
    return {'tool_count': len(tools), 'gzip_tool_names': sorted(GZIP_TOOLS),
            'general_route_read_only_hint': False, 'this_invocation_is_completed_reconciliation': True}


def transaction_response(result, protocol, original_outcome):
    wrapper = tool_payload(result)
    require(set(wrapper) == {'schema', 'route', 'result'} and
            wrapper['schema'] == 'hepta.weight.gzip-f64-mcp-response.research.v1', 'research MCP response wrapper')
    expected_route = {
        'adapter_source_sha256': protocol['adapter_source_sha256'], 'research_MCP_route_installed': True,
        'original_primitive_profile_owner_MCP_route_installed': False,
        'original_profile_is_qualification_snapshot': True, 'fixed_operator_installation': True,
        'kernel': protocol['kernel_identity'], 'production_eligible': False, 'new_model_quality_evaluation': False,
    }
    require(wrapper['route'] == expected_route, 'actual adapter/owner/kernel route identity')
    value = wrapper['result']
    require(set(value) == {'outcome', 'actual_native_patch_calls_this_invocation', 'journal_path',
                           'value_evidence_replayed_numerically'}, 'closed completed reconciliation result')
    require(value['outcome'] == original_outcome, 'entire saved outcome unchanged on real MCP wire')
    count(value['actual_native_patch_calls_this_invocation'], 0, 'completed request invokes no native patch')
    require(value['value_evidence_replayed_numerically'] is False and
            value['journal_path'] == protocol['transaction_journal'], 'no value replay and same journal path')
    return {'same_complete_saved_outcome': True, 'actual_native_patch_calls_this_invocation': 0,
            'value_evidence_replayed_numerically': False, 'route': wrapper['route'],
            'saved_value_status': original_outcome['saved_value_status'],
            'original46686_23_old_4_new_refusals_preserved': True,
            'complete_original_gzip_restored': True, 'model_quality_admitted': False,
            'NDU_quality_admitted': False, 'production_eligible': False}


def history(result):
    value = tool_payload(result)
    rows = value.get('requests')
    require(type(rows) is list and len(rows) == 1 and value.get('next_after_id') is None, 'one audited dispatch')
    row = rows[0]
    require(row['tool_name'] == TOOL and row['state'] == 'completed' and
            re.fullmatch('[0-9a-f]{64}', row['request_id']) is not None, 'same canonical completed tool')
    require(type(row['accepted_unix_ms']) is int and row['accepted_unix_ms'] >= 0 and
            type(row['elapsed_ms']) is int and row['elapsed_ms'] >= 0, 'actual audit timing metadata')
    require(value['status_semantics'] == 'native_request_dispatch_observation_not_side_effect_delivery_or_business_success'
            and value['session_scope'] == 'native_mcp_session_only'
            and value['ownership_scope'] == 'native_mcp_session_only', 'native-session audit semantics')
    for name in ('cross_session_resume', 'automatic_operation_retry',
                 'authenticated_chatgpt_caller_isolation', 'credential_metadata_resume'):
        require(value[name] is False, 'no added ownership/resume claim: ' + name)
    require(value['history_is_live'] is True, 'live native-session metadata response')
    return {'completed_tool': row, 'audit_enabled': True, 'tool_dispatches_observed': 1,
            'metadata_observer_does_not_audit_itself': True, 'authenticated_chatgpt_caller_isolation': False}
