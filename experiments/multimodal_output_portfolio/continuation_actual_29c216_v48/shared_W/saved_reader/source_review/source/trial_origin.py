"""Saved dependency, candidate and restored-input joins; no live imports."""
from pathlib import PurePosixPath
import base64
import struct
from reader_io import require, pin, same, canonical
from inert_json import parse_json
from normal import unwrap
from project_relations import descriptor, COLUMNS, PARAMETER, POINT, FORWARD, REPLAY, PACKETS
from saved_words import WordArray, promote_f32_unit_words

PROJECT_READER = '1e83a5965799f04ea44dc6c584caee02cc87f73de956c8fce7d62439567b9801'


def normal_complete(raws):
    """Full historical normal relation, without repeating its archived work."""
    q, s, t, l = (unwrap(raws[k]) for k in ('request','start','status','logs'))
    original_start = parse_json(raws['start'])
    if set(original_start) == {'request','response'}:
        require(same(original_start['request'],q), 'Prior START wrapper exact preserved request')
    job = s['job']; jid = job['id']
    require(jid == t['job_id'] == l['job_id'] and s['launch']['ok'] is True
            and s['audit_recorded'] is True and job['launch_error'] is None
            and job['launch_state'] == 'launched' and job['env_keys'] == [], 'Prior actual launch')
    for k in ('host','cwd','executable','args','idempotency_key'):
        require(job[k] == q[k], 'Prior exact launched ' + k)
    require(t['state'] == 'succeeded' and type(t['exit_code']) is int and t['exit_code'] == 0
            and all(t[k] is True for k in ('output_complete','output_durable',
                'terminal_publication_confirmed','audit_recorded'))
            and all(t[k] is False for k in ('automatic_retry','timed_out','cancelled'))
            and l['audit_recorded'] is True, 'Prior authoritative completed normal')
    streams = {}
    for k in ('stdout','stderr'):
        p = l[k]; raw = bytes.fromhex(p['bytes_hex'])
        require(type(p['size']) is int and len(raw) == p['size'] == p['next_offset']
                and p['offset'] == 0 and p['eof'] is True
                and t['log_bytes'][k] == {'seen':len(raw),'stored':len(raw)}
                and t['log_errors'][k] is None and t['log_synced'][k] is True
                and t['log_truncated'][k] is False, 'Prior complete original ' + k)
        if 'text' in p: require(raw.decode('utf8') == p['text'], 'Prior stream text/bytes')
        streams[k] = raw
    return q, jid, streams


def root_review(ret, binding, arm, save):
    v = ret.one('sw.root_review.original'); descriptor(v['raw'],v['source'])
    require(v['source'] == binding['root_review'], 'Exact saved root review')
    review = parse_json(v['raw'])
    required = ('source_review_passed','actual_normal_request_and_resources_admitted',
        'both_old_F_normals_full_archives_and_caches_admitted',
        'same_point_normal_full_archive_and_selected_scalar_graph_admitted',
        'same_key_attempts_reconciled','full_prior_exposure_disclosed',
        'old_F_new_R_sources_and_exact_cache_transition_admitted',
        'new_cached_projection_normal_full_archive_tickets_and_W_admitted',
        'actual_native_compatibility_and_current_NDU_environment_admitted',
        'old_three_exports_after_new72seal_authorized')
    require(review['schema'] == 'ndu.shared-W.step-root-review.v1' and review['stage'] == 'trial'
            and review['source_manifest_sha256'] == arm['source']
            and all(review[k] is True for k in required)
            and review['global_first_run_assertion'] is None and review['new_targets_authorized'] is False
            and review['input_identity'] == pin(canonical({k:v for k,v in binding.items()
                if k != 'root_review'}))['sha256'], 'Root actual origin authorization with honest scope')
    origins = review['actual_origin_records']
    require(1 <= len(origins) <= 96 and sum(x['bytes'] for x in origins) <= 64 << 20,
            'Original bounded origin set')
    wanted = {'READER_'+k+'.original.json' for k in ('REQUEST','START','STATUS','LOGS','RESULT','RECEIPT')}
    wanted |= {'PROJECT_'+k+'.original.json' for k in ('REQUEST','START','STATUS','LOGS')}
    wanted.add('PROJECT_READER_INPUT.original.json'); selected = {}
    for seq, source in zip(ret.series('sw.root_review.origin_original',len(origins)),origins):
        v = ret.value(seq); require(v['source'] == source, 'Exact ordered root origin descriptor')
        descriptor(v['raw'],source); name = PurePosixPath(source['path']).name
        if name in wanted:
            require(name not in selected, 'Unique upstream origin basename')
            selected[name] = v['raw']; save('upstream/'+name,v['raw'])
    require(set(selected) == wanted, 'Complete actual PROJECT admission dependency')
    q,jid,streams = normal_complete({k:selected['READER_'+k.upper()+'.original.json']
                                     for k in ('request','start','status','logs')})
    rr = parse_json(selected['READER_RESULT.original.json'])
    receipt = parse_json(selected['READER_RECEIPT.original.json'])
    rin = parse_json(selected['PROJECT_READER_INPUT.original.json'])
    require(rr['schema'] == 'ndu.shared-W.independent-saved-project-reader.v1'
            and rr['passed_before_archive'] is True and rr['reader_source'] == PROJECT_READER
            and rr['producer_source'] == arm['source'] and rr['arm'] == arm['name']
            and rr['project_status'] == 'CANDIDATE' and rr['eligible_for_root_trial_review'] is True
            and rr['all_saved_graphs_checked'] is True
            and rr['full_originals_and_declared_saved_causal_joins_checked'] is True
            and rr['input'] == pin(selected['PROJECT_READER_INPUT.original.json'])
            and rr['original_archive'] == rin['archive'] and rr['original_binding'] == rin['binding']
            and rr['W'] == rin['expected_candidate']['W']
            and rr['tickets'] == rin['expected_candidate']['tickets'], 'Actual independent PROJECT reader result')
    require(receipt['passed'] is True and receipt['error'] is None and receipt['closing_errors'] == []
            and receipt['new_scientific_calls'] == 0 and receipt['archive']['passed'] is True,
            'Complete successful PROJECT reader receipt')
    stdout = parse_json(streams['stdout'])
    require(stdout['passed'] is True and stdout['new_scientific_calls'] == 0
            and stdout['archive'] == {k:receipt['archive'][k] for k in ('path','bytes','sha256','member_count')},
            'PROJECT reader complete stdout/receipt')
    require(q['args'][q['args'].index('--source-sha')+1] == PROJECT_READER
            and q['args'][q['args'].index('--input-sha')+1] == rr['input']['sha256'],
            'Actual PROJECT reader exact executable source and input')
    p_raw = {k:selected['PROJECT_'+k.upper()+'.original.json'] for k in ('request','start','status','logs')}
    pq,pjid,pstreams = normal_complete(p_raw)
    for k,raw in p_raw.items():
        original = rin['normal_originals'][k]
        preserved = base64.b64decode(original['base64'],validate=True)
        require(pin(preserved) == {x:original[x] for x in ('bytes','sha256')}
                and same(unwrap(raw),unwrap(preserved)), 'Original PROJECT normal parameters/envelopes')
    pr = parse_json(pstreams['stdout'])
    require(pr['passed'] is True and pr['stage'] == 'project' and pr['error'] is None
            and pr['preservation_errors'] == [] and pr['archive']['passed'] is True
            and {k:pr['archive'][k] for k in ('bytes','sha256')} == rr['original_archive']
            and pq['idempotency_key'] == arm['key']+'-project', 'Actual producer PROJECT normal/receipt')
    return dict(rr,admitted_project_result_pin=rin['result']), {'actual_origin_records':len(origins),'project_job':pjid,'project_reader_job':jid,
        'project_reader_source':PROJECT_READER,'prior_dependency_archives_reaudited_here':False,
        'complete_upstream_normal_and_saved_reader_results_checked':True}


def candidate(ret,binding,point,result,arm,upstream):
    spec = binding['stage_input']; p = ret.one('sw.trial.project_RESULT.original')
    require(p['source'] == spec['project_result'], 'Actual PROJECT result input')
    descriptor(p['raw'],p['source']); project = parse_json(p['raw'])
    require(pin(p['raw']) == upstream['admitted_project_result_pin'],
            'This complete PROJECT result was covered by its independent reader')
    require(project['schema'] == arm['profile'] and project['passed'] is True
            and project['stage'] == 'project' and project['status'] == 'CANDIDATE'
            and project['source_manifest_sha256'] == arm['source']
            and project['point_run_identity'] == point['run_identity']
            and project['forward_source_manifest_sha256'] == FORWARD
            and project['replay_source_manifest_sha256'] == REPLAY
            and project['new_linear_calls'] == project['new_pool_calls'] == 8
            and project['new_foundation_calls'] == project['new_autograd_calls'] == 0,
            'The admitted actual candidate stage, not a new old-F ticket')
    w = ret.one('sw.trial.actual_W.original'); descriptor(w['raw'],w['source'])
    require(w['source'] == spec['trial_W'] == project['trial_W_file']
            and pin(w['raw']) == project['proposal']['trial_W_words'] == result['trial_W_words'] == upstream['W']
            and len(w['raw']) == 1572864 and project['proposal']['old_W_words'] ==
                {k:point['shared_projection'][k] for k in ('bytes','sha256')}, 'Full actual candidate W and old W')
    tickets = []; seqs = ret.series('sw.trial.new_ticket.original',2)
    embedding_seqs = ret.series('sw.trial.fresh_embedding',2)
    for row,seq in enumerate(seqs):
        v=ret.value(seq); require(v['source'] == spec['tickets'][row] == project['ticket_files'][row],
                                 'Ordered actual candidate ticket descriptor')
        descriptor(v['raw'],v['source']); t=parse_json(v['raw'])
        require(pin(v['raw']) == upstream['tickets'][row]
                and t['schema'] == 'ndu.cached-shared-W.value-ticket.v1' and t['profile'] == arm['profile']
                and t['source_manifest_sha256'] == arm['source'] and t['row'] == row
                and t['packet_identity'] == PACKETS[row] and t['parameter'] == PARAMETER
                and tuple(t['shape']) == (768,512) and t['new_run_identity'] == project['run_identity']
                and t['same_point_run_identity'] == point['run_identity']
                and t['proposal_receipt'] == project['proposal_receipt']
                and t['trial_W_words'] == pin(w['raw']) and t['old_W_words'] == project['proposal']['old_W_words']
                and t['ticket_sha256'] == pin(canonical({k:v for k,v in t.items() if k!='ticket_sha256'}))['sha256'],
                'New cached value ticket exact identity')
        old=next(x for x in point['row_column_tickets'] if x['row']==row and x['column']=='J')
        require(same(t['origin_value_ticket'],old['forward_value_ticket'])
                and t['origin_F_journal']==old['forward_journal']
                and t['old_F_ticket_reissued'] is False and t['new_full_encoder_run_claimed'] is False
                and [t[k] for k in ('new_foundation_calls','new_linear_calls','new_pool_calls','new_autograd_calls')]
                    == [0,4,4,0], 'Original F ancestry and honest newly executed cached path')
        pairs=tuple(bytes.fromhex(x) for x in t['raw_unit_pairs_f32le_hex'])
        require(len(pairs)==4 and all(len(x)==6144 for x in pairs), 'Full four raw/unit pairs')
        words=b''.join(promote_f32_unit_words(x[3072:]) for x in pairs)
        require(words==bytes.fromhex(t['embedding_f64le_hex']), 'Exact saved F32-to-F64 format promotion')
        fresh=ret.value(embedding_seqs[row])
        require(same(fresh['ticket'],t) and type(fresh['embedding']) is WordArray
                and fresh['embedding'].dtype=='<f8' and fresh['embedding'].shape==(1,4,768)
                and fresh['embedding'].raw==words and seq<embedding_seqs[row],
                'Actual newly supplied NDU embedding bytes')
        tickets.append(t)
    require(result['project_result']==spec['project_result'], 'Final endpoint names its actual PROJECT input')
    return project,tuple(tickets)


def restored(ret,binding,baseline,point,tickets):
    spec=binding['stage_input']
    env=ret.one('sw.ndu_environment.original'); descriptor(env['raw'],env['source'])
    require(env['source']==spec['current_environment'] and {k:env['source'][k] for k in ('bytes','sha256')}==
            {k:baseline['binding']['current_environment'][k] for k in ('bytes','sha256')},
            'Preserved exact original NDU environment, not the short fresh observation')
    require(parse_json(env['raw'])['schema']=='ndu.encoder-GC.current-environment.v1', 'Original environment ABI')
    meta=ret.one('encoder_gc.original_public_metadata')
    require(same(meta['new_observed_locations'],spec['observed']) and meta['historical_embedding_bodies_read'] is False,
            'Original observed-only restoration')
    observed=ret.series('encoder_gc.observed_file:return',8)
    for i,seq in enumerate(observed):
        raw=ret.value(seq); descriptor(raw,spec['observed'][i//4][i%4])
        require(pin(raw)['sha256']==tickets[i//4]['origin_value_ticket']['input_sha256'][i%4],
                'Same actual observed bytes behind old F and new embedding')
    public=ret.one('encoder_gc.actual_observed_public')
    require(public['public']['cohort_identity']==point['public_cohort']
            and tuple(p['identity'] for p in public['public']['packets'])==PACKETS
            and public['old_embedding_bodies_or_owner_kernel_container_reads']==0,
            'Exact two previously exposed packets')
    checkpoint=ret.one('encoder_gc.complete_unified_checkpoint')
    cpraw=ret.one('encoder_gc.checkpoint_file:return'); descriptor(cpraw,spec['checkpoint'])
    require(checkpoint['actual_file']==spec['checkpoint']
            and checkpoint['metadata']['sha256']==point['checkpoint_sha256']==spec['checkpoint']['sha256']
            and checkpoint['new_weight_initialization'] is False, 'Original complete restored checkpoint file')
    arrays=checkpoint['metadata']['arrays']; seqs=ret.series('encoder_gc.exact_saved_array:return',58)
    require(len(arrays)==58, 'Original complete 58 checkpoint array declarations')
    for seq,(name,p) in zip(seqs,arrays.items()):
        a=ret.value(seq)
        require(type(a) is WordArray and a.dtype==p['dtype'] and a.shape==tuple(p['shape'])
                and pin(a.raw)==p['raw_words'], 'Complete restored original array '+name)
    require(checkpoint['restored']['actuator']['identity']==baseline['fixed']['checkpoint_owner']
            and checkpoint['restored']['critic']['identity']==baseline['fixed']['control_owner'],
            'Same downstream actuator and critic owners')
    native=ret.one('sw.trial.native_compatibility.original'); descriptor(native['raw'],spec['native_compatibility'])
    nv=parse_json(native['raw'])
    require(nv['schema']=='ndu.encoder-GC.worker-admission.v1' and nv['passed'] is True
            and nv['full_originals_independently_admitted'] is True
            and same(nv['actual_binding'],spec['native_binding'])
            and same(spec['native_binding'],baseline['native']['actual_binding'])
            and nv['binary']==spec['native_binary'], 'Same qualified native implementation')
    for seq,p in zip(ret.series('sw.trial.worker_original',len(nv['originals'])),nv['originals']):
        v=ret.value(seq); require(v['source']==p,'Native qualification original order'); descriptor(v['raw'],p)
    binary=ret.one('sw.trial.actual_native_binary'); descriptor(binary['raw'],spec['native_binary'])
    require(binary['source']==spec['native_binary'] and pin(binary['raw'])==baseline['native']['actual_file'],
            'Complete actual native binary retained, never executed by this reader')
    return {'original_observed_bytes':8,'original_checkpoint_arrays':58,'old_embedding_bodies_used':0,
            'native_qualification_originals':len(nv['originals']),'live_environment_scan_performed_here':False}
