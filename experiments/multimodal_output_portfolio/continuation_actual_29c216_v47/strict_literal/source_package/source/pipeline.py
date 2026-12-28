"""One declared saved-byte pass, then one new mathematical endpoint value."""
from pathlib import Path
import shutil
import outer_contract as C
from rm_io import need, pin, parse, path
from saved_point import own_source, open_point
from extract_callbacks import extract_callbacks
from outer_records import canonical
from literal58 import extract_literal
from literal_words import encoded


def work(args, root, files, records, state):
    budget = files.budget
    need(root == C.SOURCE and path(args.output) == C.OUTPUT
         and path(args.binding) == C.REMOTE / 'BINDING.json', 'Fixed independent execution namespace')
    need(shutil.disk_usage(C.REMOTE).free >= 2 << 30, 'Two GiB free for complete bounded evidence and ZIP')
    files.json('REQUEST.json', {'source_sha': args.source_sha, 'binding': args.binding,
        'binding_sha': args.binding_sha, 'output': args.output})
    raw = files.take_path(Path(args.binding), 4 << 20)
    need(pin(raw)['sha256'] == args.binding_sha, 'Exact complete new mathematical request bytes')
    request = parse(raw)
    need(type(request) is dict and set(request) == {'schema', 'source_manifest_sha256',
        'kernel_manifest_sha256', 'point', 'root_review'}, 'Fixed closed input schema')
    need(request['schema'] == C.INPUT_SCHEMA and request['source_manifest_sha256'] == args.source_sha
         and request['kernel_manifest_sha256'] == C.KERNEL_SHA
         and request['point']['job_id'] == C.POINT_JOB, 'Fixed kernel/source and one actual old point')
    state['before'] = own_source(files, root, args.source_sha)
    files.json('SOURCE_BEFORE.json', state['before'])
    review_raw = files.take(request['root_review'], 1 << 20)
    review = parse(review_raw)
    unsigned = {k: v for k, v in request.items() if k != 'root_review'}
    need(review == {'schema': C.PROFILE + '.root-review',
        'source_manifest_sha256': args.source_sha, 'input_identity': pin(canonical(unsigned))['sha256'],
        'source_math_reviewed': True, 'new_interval_execution_authorized': True,
        'one_original_point_only': True, 'changes_old_acceptance_or_models': False},
        'Root fills an actual review of this exact new mathematical run')
    budget.work_check()
    archive, point_result, point_binding, admission, evidence = open_point(files, request['point'])
    state['archive'], state['evidence'] = archive, evidence
    callbacks, dataset, callback_summary = extract_callbacks(archive, point_result, point_binding, admission, evidence)
    files.json('generated/CALLBACK_SELECTION.json', callback_summary)
    raw_input, mapping = extract_literal(archive, point_result, point_binding, admission,
                                         evidence, native_callbacks=callbacks)
    mapping_desc = files.put('generated/LITERAL_SOURCE_MAP.json', encoded(mapping))
    strict_desc = files.put('generated/STRICT_INPUT.original.json', raw_input)
    selected = {'selected_graphs': [evidence.checked[k] for k in sorted(evidence.checked)],
        'new_numeric_evaluations': 0, 'mapping': mapping_desc, 'strict_input': strict_desc,
        'callback_graphs': callback_summary['origin']['saved_reader_result'],
        'target_release_body_materialized': False, 'all_original_graphs_redecoded': False}
    evidence.close(); state['evidence'] = None
    selected['archive_scope'] = archive.close(); state['archive'] = None
    files.json('SELECTED_READBACK.json', selected)
    files.unchanged()
    del callbacks, dataset, point_result, point_binding, admission, mapping
    budget.work_check()
    from strict_n2.evaluate import evaluate
    from strict_n2.records import encoded as math_encoded
    value = evaluate(raw_input, retain=records.retain, guard=budget.work_check)
    need(value['evaluation_completed'] is True and value['counts'] == C.LITERAL_COUNTS
         and value['a_definition'] == 'rn64_one_plus_rho'
         and value['terminal_mode'] == 'literal5' and value['support_size'] == 1
         and len(records.records) == 136, 'One complete predeclared literal5 evaluation')
    value_desc = files.put('generated/STRICT_RESULT.original.json', math_encoded(value))
    answer = {'schema': C.PROFILE + '.result', 'passed': True, 'input_sha256': args.binding_sha,
        'source_manifest_sha256': args.source_sha, 'strict_input': strict_desc,
        'strict_result': value_desc, 'source_mapping': mapping_desc,
        'new_mathematical_evaluations': 1, 'new_model_native_codec_target_calls': 0,
        'counts': value['counts'], 'math_records': len(records.records),
        'new_endpoint_or_improvement_claimed': False,
        'neural_IEEE_error_or_real_generator_gradient_claimed': False,
        'historical_F64_acceptance_changed': False, 'adoption_authorized': False}
    files.json('RESULT.json', answer)
    budget.work_check()
    return answer
