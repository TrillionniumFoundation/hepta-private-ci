"""One fixed admitted W/head, exposure control and unchanged ordinary regression."""
from pathlib import Path
import ds_contract as K


def ordinary_capture_class():
    import ow_contract
    class FixedOwnerCapture(ow_contract.capture_class()):
        def qualify_fixed_owner(self):
            expected = ow_contract.counts(0, 0)
            del expected['projection_shared_J_vjp']
            del expected['proposal_returns']
            if set(self.returned) - set(expected) or set(self.durable) - set(expected):
                raise ValueError('All unchanged ordinary operation categories explicitly accounted')
            return self.require_counts(expected)
    return FixedOwnerCapture


def graph_counts(rows):
    names = ('nodes', 'signal_parents', 'flow_action_contexts', 'physical_branches',
             'q_steps', 'active_candidates', 'resets', 'roots', 'common_actuators')
    dynamic = {name: sum(row.generation_index['counts'][name] for row in rows) for name in names}
    limits = {'nodes': 422, 'signal_parents': 10, 'flow_action_contexts': 26,
              'physical_branches': 416, 'q_steps': 6656, 'active_candidates': 1664,
              'resets': 4, 'roots': 2, 'common_actuators': 8}
    K.need(len(rows) == 2 and all(0 <= dynamic[k] <= v for k, v in limits.items()),
           'Complete graph counts inside the separately declared exposure envelope')
    K.need(dynamic['q_steps'] == 16 * dynamic['physical_branches']
           and dynamic['active_candidates'] == 4 * dynamic['physical_branches']
           and dynamic['roots'] == 2 and dynamic['common_actuators'] == 8,
           'Every branch charges the full 16 steps and four modalities')
    return {'dynamic': dynamic, 'ordinary': {'nodes': 18, 'q_steps': 256, 'active_candidates': 16,
                'payloads': 72, 'roots': 2, 'common_actuators': 8},
            'combined_nodes': dynamic['nodes'] + 18, 'combined_q_steps': dynamic['q_steps'] + 256,
            'combined_active_candidates': dynamic['active_candidates'] + 16,
            'combined_payloads': 4 * dynamic['nodes'] + 72,
            'combined_roots': 4, 'combined_common_actuators': 16,
            'maximum_combined': {'nodes': 440, 'q_steps': 6912, 'active_candidates': 1680, 'payloads': 1760},
            'selected_policy_tariffs_distinct_from_all_offline_execution': True}


def run(root,binding,source_sha,*,store,clients,writer):
    import gc_contract as C
    import hq_live,ow_baseline,ow_inputs,ow_contract,ow_experiment
    import iw_projection
    import ds_endpoint,ds_sources
    import modal_native_adapter as native
    import qvi_batch as q
    import ndu_weighted_driver as driver
    from native_c0_client import NativeClient
    from ow_targets import Targets
    from iw_projection import pin

    parent=Path(root)/'dependencies/joint3e/dependencies/W'
    capture=ordinary_capture_class()(store);retain=capture.snapshot
    inputs=baseline=client=projection=current_summary=current_closed=None
    source_before=None;primary=None
    try:
        capture.set_phase('saved_b_after_admission')
        baseline,logical_old=ow_baseline.load(parent,binding,capture.gate)
        old,relocation=ds_sources.runtime_binding(binding,logical_old)
        C.keep(retain,'ds.private_legacy_source_binding',relocation)
        desc=writer.json('BASELINE_EXPORT.json',baseline)
        C.keep(retain,'ow.saved_B_after_admission',{'original':desc,
            'B_archive':baseline['B_archive'],'B_archive_report':baseline['B_archive_report'],
            'B_binding':baseline['B_binding'],'B_result':baseline['B_result'],
            'B_reader_result':baseline['B_reader_result'],'root_admission':baseline['root_admission'],
            'fixed_head_sha256':ow_contract.HEAD_SHA,'starting_W':ow_contract.START_W,
            'starting_value_words':ow_contract.START_WORDS,'new_scientific_calls':0})
        C.keep(retain,'ow.fixed_head.actual_owner',baseline['fixed_head'])
        C.keep(retain,'ow.original_reference',baseline['original_reference'])
        source_before=hq_live.source_snapshot(old['legacy_root'],parent/'dependencies/B',retain)
        inputs=ow_inputs.load(parent,binding,baseline,old,capture,writer)
        current_W=inputs['W'];K.need(pin(current_W)==ow_contract.START_W,'Exact admitted B shared owner')
        current_desc=writer.raw('owners/000.START_W.f32le',current_W)
        C.keep(retain,'ow.target_locations',{'actual':inputs['exports'],'body_reads_here':0})
        targets=Targets(inputs['paired'],inputs['public'],inputs['owner'].source_manifest_sha256,
            source_sha=source_sha,run_identity=store.run_identity,retain=retain)
        K.need(set(inputs['exports'])==set(targets.exports) and all(
            {k:inputs['exports'][name][k] for k in ('bytes','sha256')}==
            {k:targets.exports[name][k] for k in ('bytes','sha256')} for name in targets.exports),
            'Only target paths relocate; no new target body or objective')
        C.keep(retain,'hq.hard.target_export_relocation',{
            'original':targets.exports,'new':inputs['exports'],'body_reads_here':0})
        targets.exports=dict(inputs['exports'])
        capture.set_phase('fresh_native_session')
        K.need(not clients,'One newly owned worker only')
        client=NativeClient(inputs['native_binding'],retain=capture.native,before_compute=capture.gate)
        clients.append(client)
        adapter=native.ModalNativeAdapter(q,driver,client)
        K.need(native._CLIENTS.get(adapter) is client and client.sequence==1 and not client.contexts
            and not client.failed and not client.closed,'Fresh HELLO and no reused native tape')

        capture.set_phase('current_projection')
        projection=iw_projection.forward(inputs['caches'],current_W,iteration=0,endpoint='current',
            source_sha=source_sha,run_identity=store.run_identity,retain=retain,check=capture.gate,
            torch=inputs['torch'],np=inputs['np'],words=inputs['tensor_words'])
        iw_projection.same_projection(projection,inputs['old_tickets'])
        current=ds_endpoint.run(inputs,baseline,projection,source_sha=source_sha,
            capture=capture,store=store,writer=writer,adapter=adapter,client=client,targets=targets)
        K.need(projection.raw == current_W and len(projection.calls) == 16 and projection.parameter.grad is None
            and projection.parameter.detach().contiguous().view(inputs['torch'].uint8).numpy().tobytes() == current_W,
            'All W words unchanged; no shared-W backward or proposal')
        tickets = tuple(projection.tickets)
        projection.discard(); projection = None
        current_summary = {k:v for k,v in current['ordinary']['value'].items() if k != 'actual_columns'}
        current_summary['complete_return_receipt'] = current['ordinary']['receipt']
        K.need(tuple(current_summary['value_words']) == ow_contract.START_WORDS,
               'Whole unchanged B-after ordinary regression')
        capture.set_phase('complete_native_lifecycle')
        client.close()
        K.need(client.closed and not client.failed and client.sequence == 18 and len(client.contexts) == 8,
               'One fresh worker, eight actual ordinary LINEARIZE/VJP pairs and final QUIT')
        native_record = {'sessions':1, 'commands':18, 'contexts':8, 'LINEARIZE':8, 'VJP':8,
            'HELLO':1, 'QUIT':1, 'closed':True, 'failed':False, 'old_handles_reused':False,
            'ordinary_regression_reverse_retained':True, 'dynamic_exposure_reverse_calls':0}
        native_ack = C.keep(retain, 'ow.complete_native_lifecycle', native_record)
        target_record = targets.record()
        K.need(not target_record['failed'] and target_record['returns'] == 1
               and target_record['full_export_body_reads'] == 3, 'One original release for all comparison classes')
        ow_inputs.environment_after(inputs,binding,old,capture)
        ow_inputs.unchanged(inputs)
        source_after = hq_live.source_snapshot(old['legacy_root'],parent/'dependencies/B',retain)
        K.need(source_after['manifest_sha256'] == source_before['manifest_sha256']
            and source_after['complete_files'] == source_before['complete_files'] and all(
                source_after['loaded_original_module_paths'].get(k) == v
                for k,v in source_before['loaded_original_module_paths'].items()),
            'Original loaded numerical sources unchanged')
        counts = capture.qualify_fixed_owner()
        C.keep(retain, 'ds.complete_ordinary_counts', counts)
        combined = graph_counts(current['rows'])
        C.keep(retain, 'ds.complete_combined_counts', combined)
        K.need(all(row.closed and not any(h.context is not None for h in row.handles)
                   for row in current['rows']), 'All dynamic host-owned contexts released')
        current_closed = ow_experiment.read_prefix(store,capture,writer,'fixed_w_dynamic')
        result = {'schema':K.PROFILE+'.result', 'completed':True, 'source_manifest_sha256':source_sha,
            'parent_sources':ds_sources.parent_sources(), 'starting_W':ow_contract.START_W,
            'fixed_W':current_desc, 'fixed_head_sha256':ow_contract.HEAD_SHA,
            'projection_tickets':tickets, 'ordinary_endpoint':current_summary,
            'dynamic_dual_endpoint':current['value'], 'dynamic_dual_endpoint_receipt':current['receipt'],
            'comparison_values':current['values']['value'], 'comparison_value_receipt':current['values']['receipt'],
            'finite_qualification':current['witness']['value'], 'finite_qualification_receipt':current['witness']['receipt'],
            'complete_prefix':current_closed, 'ordinary_actual_counts':counts, 'combined_graph_counts':combined,
            'native_complete_lifecycle':native_record, 'native_lifecycle_receipt':native_ack,
            'target_cache':target_record, 'fixed_original_checkpoint':inputs['checkpoint'],
            'public_cohort':inputs['public']['cohort_identity'], 'B_original_archive':baseline['B_archive'],
            'B_independent_reader':baseline['B_reader_result'], 'B_root_admission':baseline['root_admission'],
            'proposal_count':0, 'accepted_updates':0, 'shared_W_VJP':0, 'joint_reverse_calls':0,
            'new_foundation_calls':0, 'fixed_head_parameter_updates':0,
            'offline_oracle_not_online_inference':True, 'continuous_simplex_optimum_claimed':False,
            'all_own_policy_values_and_nine_static_envelopes_saved':True,
            'full_independent_saved_reader_actual':None, 'external_adoption':False}
        C.keep(retain, 'ds.complete_loaded_result', result)
        return result
    except BaseException as error:
        primary = error
        C.failure(retain, 'ds.failed_prefix', error, {'endpoint_completed':current_summary is not None,
            'native_sequence':None if client is None else client.sequence,
            'native_contexts':None if client is None else len(client.contexts),
            'no_retry':True, 'no_external_adoption':True})
        raise
    finally:
        if projection is not None:
            projection.discard()
        cleanup = []
        if client is not None and not client.closed:
            try:
                client.abort()
            except BaseException as error:
                cleanup.append(error)
        if inputs is not None:
            try:
                ow_inputs.unchanged(inputs)
            except BaseException as error:
                cleanup.append(error)
        if cleanup:
            if primary is None:
                raise cleanup[0]
            for error in cleanup:
                primary.add_note('Dynamic fixed-owner close '+repr(error))
