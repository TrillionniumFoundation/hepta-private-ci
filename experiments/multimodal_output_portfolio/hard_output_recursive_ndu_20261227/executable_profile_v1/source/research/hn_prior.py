"""Strict saved C + independent C-readback admission; no producer replay."""
import json
from pathlib import Path
from actor72_io import read, write, save, identity, record, manifest, verify_archive
from a72_composed_original import normal_originals, G_OUTPUT, G_FRAMES
from ca_contract import ROOT as AUDIT_ROOT, C_OUTPUT, C_SOURCE, C_COMMIT
from ca_admission import admit as admit_original_C


def admit(source, output, gate):
    source, output = Path(source), Path(output)
    output.mkdir(parents=False, exist_ok=False)
    fixed_raw = read(source / 'bindings/PRIOR_FIXED.json', 1 << 20)
    fixed = json.loads(fixed_raw)
    write(output / 'PRIOR_FIXED.original.json', fixed_raw)
    checks = []
    def check(label, passed):
        checks.append({'check': label, 'passed': bool(passed)})
        if not passed:
            save(output / 'FAILED_ADMISSION_CHECKS.json', checks)
            raise ValueError('Prior admission: ' + label)
    old_input = json.loads(read(source / 'bindings/ORIGINAL_C_AUDIT_INPUT.json', 65536))
    # This exact, previously executed read-only function validates the full C
    # archives, original normal streams, source, known G failure and saved
    # successful consumer predicate. It calls no model/codec/target evaluator.
    original = admit_original_C(old_input, output / 'original_C', check, gate)
    gate()
    a = fixed['C_readonly']
    normal = normal_originals(a['normal'], output / 'audit_normal', 'C_READONLY',
                              a['job'], 'succeeded', 0, under=AUDIT_ROOT)
    check('fixed read-only normal request', identity(normal['raws']['request']) == a['request_identity'])
    check('complete original read-only normal streams', len(normal['streams']['stdout']) == 982
          and normal['streams']['stderr'] == b'')
    request = normal['request']
    check('read-only fixed resources', request['host'] == 'rog'
          and request['timeout_seconds'] == 240 and request['cpu_quota_percent'] == 100
          and request['memory_max_bytes'] == 2 << 30 and request['nice'] == 15)
    audit_out = AUDIT_ROOT / 'first_readback_v1'
    checked_archive = verify_archive(audit_out, Path(a['archive']['path']),
        {k:a['archive'][k] for k in ('bytes','sha256')}, 128 << 20)
    check('whole independent C read-only archive and members', checked_archive['members'] == 53
          and checked_archive['manifest'] == a['manifest'])
    def keep(name, cap=16 << 20, expected=None):
        raw = read(audit_out / name, cap, expected)
        write(output / 'C_readonly_originals' / name, raw)
        return json.loads(raw)
    result = keep('READBACK_RESULT.json', expected=a['result'])
    process = keep('PROCESS.json')
    receipt_raw = read(Path(a['receipt']['path']), 1 << 20,
                       {k:a['receipt'][k] for k in ('bytes','sha256')})
    write(output / 'C_READONLY_RECEIPT.original.json', receipt_raw)
    receipt = json.loads(receipt_raw)
    check('actual independent read-only complete outcome', result['passed'] is True
          and result['schema'] == 'ndu.actor72.independent-C-readonly.result.v1'
          and result['checks_passed'] == 858 and result['saved_returns_verified'] is True
          and result['audit_normal_job_id'] == a['job']
          and result['audit_source_manifest_sha256'] == a['source_manifest_sha256']
          and result['audit_input_sha256'] == a['input_sha256']
          and result['original_source_manifest_sha256'] == C_SOURCE
          and result['original_source_commit'] == C_COMMIT
          and result['original_G_status'] == 'FAILED'
          and result['original_G_relabelled_success'] is False)
    check('actual independent read-only finalization', process['status'] == 'PASSED'
          and process['error'] is None and process['finalization_errors'] == []
          and process['new_scientific_calls'] == 0 and receipt['passed'] is True
          and receipt['error'] is None and receipt['finalization_errors'] == []
          and receipt['archive']['verification'] == checked_archive
          and json.loads(normal['streams']['stdout']) == receipt)
    af = manifest(AUDIT_ROOT / 'source', 'SOURCE_MANIFEST.json', a['source_manifest_sha256'])
    check('read-only before/after exact source', keep('SOURCE_BEFORE.json') ==
          {'files':af,'manifest_sha256':a['source_manifest_sha256']}
          and keep('SOURCE_AFTER.json') == {'files':af,'unchanged':True})
    saved_checks = keep('CHECKS.json')
    check('complete saved 858 independent checks', saved_checks['passed'] is True
          and len(saved_checks['checks']) == 858
          and all(r['passed'] is True for r in saved_checks['checks']))
    captures = keep('CAPTURE_IDENTITIES.json', expected=result['reports']['CAPTURE_IDENTITIES.json'])
    for name, expected in result['reports'].items():
        check('read-only report complete identity:' + name, record(audit_out / name, 128 << 20) == expected)
    # Validate all source graphs before restoring actual classes. No new cache
    # preparation/log calls are substituted for the old complete return.
    from n4_return_reader import read_captures
    from a72g_typed import decode_capture
    from actor72_support import digest, same_words
    from actor72_hard_cache import HardCache, nonactor_identity, PATHS
    from hn_recording import inert
    import natural400_adaptive_actor_core as core
    gate()
    names = ('consumer_000041', 'consumer_000072')
    restored = {}
    for name, cap in read_captures(C_OUTPUT / 'science/records', names):
        wanted = captures[name]; m = cap['manifest']
        check('C complete capture frame:' + name,
              m['frame']['manifest_sha256'] == wanted['manifest_sha256']
              and m['frame']['sha256'] == wanted['frame_sha256']
              and m['capture_sequence'] == wanted['capture_sequence'])
        value = decode_capture(cap)
        check('C complete inert graph:' + name, digest(value) == wanted['graph_value_digest'])
        restored[name] = value
    cache_return, evaluation_return = (restored[n] for n in names)
    check('actual final C cache and evaluation operations', cache_return['operation'] == 'prepare_hard_cache'
          and evaluation_return['operation'] == 'evaluate_actor72'
          and cache_return['phase'] == evaluation_return['phase'] == 'returned')
    old_value = cache_return['value']
    check('fixed old final identities', old_value['identity'] == result['saved_cache_identity']
          and evaluation_return['value']['identity'] == result['saved_evaluation_identity'])
    prior = C_OUTPUT / 'science/prior_generation'
    g_caps = json.loads(read(prior / 'READONLY_CAPTURE_IDENTITIES.json', 2 << 20))
    g_kernel_raw = read(G_OUTPUT / 'science/KERNEL_RESULT.original.json', 1 << 20)
    check('original G kernel copied by admitted C',
          g_kernel_raw == read(prior / 'ORIGINAL_G_KERNEL_RESULT.original.json', 1 << 20))
    g_kernel = json.loads(g_kernel_raw)
    g_names = tuple(g_kernel['capture_names'][k] for k in ('dynamic_tree','static_tree','static_scores'))
    check('fixed original G whole record file before typed restoration',
          record(G_OUTPUT / 'science/records/RETURNS.frames', 128 << 20) == G_FRAMES)
    g_values = {}
    for name, cap in read_captures(G_OUTPUT / 'science/records', g_names):
        check('admitted original G complete capture:' + name,
              cap['manifest']['frame']['manifest_sha256'] == g_caps[name]['manifest_sha256'])
        g_values[name] = decode_capture(cap, actual_actor24_classes=name != g_names[2])
    check('original G whole record file unchanged after restoration',
          record(G_OUTPUT / 'science/records/RETURNS.frames', 128 << 20) == G_FRAMES)
    tree, static, static_scores = (g_values[n] for n in g_names)
    tree.validate(); static.validate()
    cache = HardCache(tree, {k:v for k,v in old_value.items() if k not in ('schema','identity')},
                      old_value['identity']).validate()
    check('same source cache owner and complete N2 dynamic paths', tree.static is False
          and len(tree.packets) == 2 and set(tree.nodes) == set(PATHS)
          and tree.owner.identity == evaluation_return['value']['actor_owner_identity']
          and tree.owner.identity == g_kernel['owner_identity'])
    check('same physical owner and input static comparator', type(static) is core.Tree
          and static.static is True and set(static.nodes) == {()}
          and static.owner.identity == tree.owner.identity
          and static.input_tape.identity == tree.input_tape.identity
          and static.kernel.source_id == tree.kernel.source_id
          and nonactor_identity(static.owner) == cache.records['nonactor_identity']
          and digest(inert(static.packets)) == digest(inert(tree.packets)))
    same_words(static.qualification_initial_fee, cache.records['extra_fee'], 'Same initial-law fee')
    same_words(static.input_tape.output, cache.records['encoded'], 'Same N2 encoded words')
    for left, right in zip(static.nodes[()].state.arrays(), tree.nodes[()].state.arrays()):
        same_words(left, right, 'Same static/dynamic root state')
    check('static scores bound to the actual static tree',
          static_scores['tree_binding']['core_tree_identity'] == static.identity
          and static_scores['tree_binding']['owner_identity'] == tree.owner.identity
          and static_scores['c0_backup_performed'] is False)
    rows = static_scores['exact_hard_scores'][()]
    check('saved static gross is the same same-owner root gross',
          tuple(r['gross_quality'] for r in rows) == cache.records['gross_exact'][()])
    admission_raw = read(prior / 'ACTUAL_HARD_ADMISSION.json', 1 << 20)
    check('complete original cache admission bytes', identity(admission_raw)['sha256'] == cache.records['admission_sha256'])
    gate()
    summary = {'schema':'ndu.actor72.hard-ndu.prior-admission.v1','passed':True,
               'C_status':'succeeded','original_G_status':'FAILED','C_readonly_job':a['job'],
               'C_readonly_result':a['result'],'C_readonly_archive':checked_archive,
               'original_C_archives':original['archives'],'cache_identity':cache.identity,
               'physical_owner_identity':tree.owner.identity,'nonactor_identity':cache.records['nonactor_identity'],
               'tree_identity':tree.identity,'static_tree_identity':static.identity,
               'G_capture_names':dict(zip(('dynamic_tree','static_tree','static_scores'),g_names)),
               'C_capture_names':list(names),'source_admission_checks':len(checks),
               'new_generation_scoring_target_codec_calls':0,'new_cache_preparation_calls':0}
    save(output / 'CHECKS.json', checks); save(output / 'RESULT.json', summary)
    return cache, static, rows, evaluation_return['value'], summary
