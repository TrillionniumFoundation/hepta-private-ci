"""One offline review of saved V2 outputs: no model/tokenizer/network execution.

Primary scoring is the two exact pinned author functions. Secondary exact-match
descriptions never replace the frozen primary metric. No torch import occurs.
"""
from __future__ import annotations
import ast
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import time
from typing import Sequence
import unicodedata
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / 'artifacts'
OUT = ROOT / 'analysis'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, allow_nan=False,
                       sort_keys=True, separators=(',', ':')) + '\n').encode()


def read_json(path):
    return json.loads(path.read_bytes())


def json_lines(path):
    raw = path.read_bytes()
    assert not raw or raw.endswith(b'\n'), ('incomplete_jsonl', path.name)
    return [json.loads(line) for line in raw.splitlines()]


def normalize_full_generation(text):
    """Author Unicode/case/end-punctuation rules, without first-line truncation.

    Internal whitespace/newlines are retained. This is an explicitly secondary
    descriptive rule, fixed here before examining its aggregate scores.
    """
    text = unicodedata.normalize('NFKD', text)
    text = ''.join(c for c in text if not unicodedata.combining(c))
    text = text.strip().lower()
    text = re.sub(r'[\.\,\;\:\!\?\"“”‘’]+$', '', text).strip()
    return text.strip('\'"')


def main():
    start_wall, start_cpu = time.perf_counter(), time.process_time()
    result = read_json(ART / 'RESULT.json')
    runtime = read_json(ART / 'RUNTIME.json')
    costs = read_json(ART / 'COSTS.json')
    protocol = read_json(ART / 'PROTOCOL.json')
    split = read_json(ROOT / 'review_sources/CAPITAL_SPLIT_FROZEN.json')
    source = ROOT / 'review_sources/author/wsp/common.py'
    text = source.read_text()
    assert sha(source.read_bytes()) == 'cec3da158c1e73fb9688c2aa313e82f991f992d9ec52e2bd25e33df2d984db88'
    tree = ast.parse(text)
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef)
             and n.name in {'normalize', 'is_correct'}]
    assert {n.name for n in nodes} == {'normalize', 'is_correct'} and len(nodes) == 2
    pins = {n.name: sha(ast.get_source_segment(text, n).encode()) for n in nodes}
    assert all(runtime['author_functions'][name] == value for name, value in pins.items())
    env = {'re': re, 'unicodedata': unicodedata, 'Sequence': Sequence}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(source), 'exec'), env)
    normalize, is_correct = env['normalize'], env['is_correct']
    template_node = next(n for n in tree.body if isinstance(n, ast.Assign)
                         and any(isinstance(t, ast.Name) and t.id == 'TEMPLATES' for t in n.targets))
    templates = ast.literal_eval(template_node.value)
    assert list(templates) == protocol['templates'] == ['train', 'qa', 'arrow', 'word_answer']

    rows = []
    fragment_counts = {}
    for i in range(4):
        name = f'GENERATIONS_{i:02d}.jsonl'
        fragment = json_lines(ART / name)
        fragment_counts[name] = len(fragment)
        rows.extend(fragment)
    expected_groups = {(c, t, 'test'): 114 for c in ('base0', 'base16shot', 'edited0') for t in templates}
    expected_groups.update({('edited0', 'train', 'train'): 16,
                            ('edited0', 'train', 'dev'): 30,
                            ('restored_base0', 'train', 'test'): 114})
    grouped = defaultdict(list)
    unique = {}
    audited = []
    max_new_tokens = read_json(ART / 'DECODE_LENGTH.json')['max_new_tokens']
    assert max_new_tokens == 8
    for row in rows:
        group = (row['condition'], row['template'], row['split'])
        assert group in expected_groups
        identity = group + (row['row'],)
        assert identity not in unique
        unique[identity] = row
        wanted_input, wanted_answers = split[row['split']][row['row']]
        assert row['input'] == wanted_input and row['answers'] == wanted_answers
        assert row['batch_start'] == (row['row'] // 32) * 32
        query, demo = templates[row['template']]
        prefix = ''.join(demo.format(x=x, y=ys[0]) for x, ys in split['train']) if row['condition'] == 'base16shot' else ''
        assert row['prompt'] == prefix + query.format(x=wanted_input)
        assert len(row['input_ids']) == len(row['attention_mask']) <= 2048
        assert set(row['attention_mask']) <= {0, 1} and row['attention_mask'] == sorted(row['attention_mask'])
        assert 1 <= len(row['generated_suffix_ids']) <= max_new_tokens
        assert all(type(x) is int and 0 <= x < 151936 for x in row['input_ids'] + row['generated_suffix_ids'])
        normalized = normalize(row['decoded_raw'])
        primary = bool(is_correct(row['decoded_raw'], row['answers']))
        assert normalized == row['normalized'] and type(row['correct']) is bool and primary == row['correct']
        aliases = [normalize(x) for x in row['answers']]
        first_line_exact = normalized in aliases
        full_text = normalize_full_generation(row['decoded_raw'])
        full_exact = full_text in [normalize_full_generation(x) for x in row['answers']]
        assert not first_line_exact or primary
        assert not full_exact or first_line_exact
        audit = {'condition': group[0], 'template': group[1], 'split': group[2], 'row': row['row'],
                 'input': row['input'], 'primary': primary,
                 'strict_author_normalized_first_line_exact_alias': first_line_exact,
                 'strict_full_generation_normalized_exact_alias': full_exact,
                 'author_normalized': normalized, 'full_generation_normalized': full_text,
                 'normalized_accepted_aliases': aliases}
        audited.append(audit)
        grouped[group].append((row, audit))
    assert len(rows) == len(unique) == 1528 and set(grouped) == set(expected_groups)
    summaries = []
    for group, expected_n in sorted(expected_groups.items()):
        pairs = grouped[group]
        assert len(pairs) == expected_n and {r['row'] for r, _ in pairs} == set(range(expected_n))
        primary = sum(a['primary'] for _, a in pairs)
        first_exact = sum(a['strict_author_normalized_first_line_exact_alias'] for _, a in pairs)
        full_exact = sum(a['strict_full_generation_normalized_exact_alias'] for _, a in pairs)
        metric = result['metrics']['/'.join(group)]
        assert (metric['correct'], metric['rows'], metric['accuracy']) == (primary, expected_n, primary / expected_n)
        summaries.append({'condition': group[0], 'template': group[1], 'split': group[2], 'rows': expected_n,
                          'primary_correct': primary, 'strict_author_first_line_exact_correct': first_exact,
                          'strict_full_generation_exact_correct': full_exact,
                          'primary_prefix_only_correct': primary - first_exact,
                          'first_line_exact_but_full_generation_not_exact': first_exact - full_exact,
                          'padded_prompt_token_slots': sum(len(r['input_ids']) for r, _ in pairs),
                          'nonpadding_prompt_tokens': sum(sum(r['attention_mask']) for r, _ in pairs),
                          'generated_suffix_slots_including_special_or_padding': sum(len(r['generated_suffix_ids']) for r, _ in pairs)})

    pair_summaries = {}
    for template in templates:
        baseline = {r['row']: r for r, _ in grouped[('base0', template, 'test')]}
        icl = {r['row']: r for r, _ in grouped[('base16shot', template, 'test')]}
        edited = {r['row']: r for r, _ in grouped[('edited0', template, 'test')]}
        gains = [i for i in range(114) if edited[i]['correct'] and not baseline[i]['correct']]
        regressions = [i for i in range(114) if baseline[i]['correct'] and not edited[i]['correct']]
        exact_agreement = [i for i in range(114) if normalize(edited[i]['decoded_raw']) == normalize(icl[i]['decoded_raw'])]
        reference = result['metrics']['paired_formats'][template]
        assert gains == reference['edited_gain_vs_base0_rows'] and regressions == reference['edited_regression_vs_base0_rows']
        assert len(exact_agreement) == reference['edited_normalized_agreement_with_base16shot']
        both_correct_different = [i for i in range(114) if edited[i]['correct'] and icl[i]['correct'] and i not in exact_agreement]
        examples = [{'row': i, 'input': edited[i]['input'], 'answers': edited[i]['answers'],
                     'edited_raw': edited[i]['decoded_raw'], 'base16shot_raw': icl[i]['decoded_raw'],
                     'edited_normalized': normalize(edited[i]['decoded_raw']),
                     'base16shot_normalized': normalize(icl[i]['decoded_raw'])}
                    for i in both_correct_different[:3]]
        pair_summaries[template] = {'rows': 114, 'author_normalized_output_agreement': len(exact_agreement),
            'full_generation_normalized_output_agreement': sum(normalize_full_generation(edited[i]['decoded_raw']) == normalize_full_generation(icl[i]['decoded_raw']) for i in range(114)),
            'both_primary_correct': sum(edited[i]['correct'] and icl[i]['correct'] for i in range(114)),
            'both_primary_correct_but_author_normalized_outputs_differ': len(both_correct_different),
            'gain_rows_vs_base0': gains, 'regression_rows_vs_base0': regressions,
            'examples_selection': 'first three saved row indices where both primary-correct but normalized outputs differ',
            'examples': examples}

    baseline = {r['row']: r for r, _ in grouped[('base0', 'train', 'test')]}
    restored = {r['row']: r for r, _ in grouped[('restored_base0', 'train', 'test')]}
    restore_fields = ('answers', 'input', 'prompt', 'input_ids', 'attention_mask',
                      'generated_suffix_ids', 'decoded_raw', 'normalized', 'correct')
    assert all(all(baseline[i][k] == restored[i][k] for k in restore_fields) for i in range(114))

    model_bytes = {stage: (ART / f'MODEL_{stage}.json').read_bytes() for stage in ('BEFORE', 'EDITED', 'RESTORED', 'FINAL')}
    assert model_bytes['BEFORE'] == model_bytes['RESTORED'] == model_bytes['FINAL']
    models = {stage: json.loads(raw) for stage, raw in model_bytes.items()}
    for model in models.values():
        assert len(model['parameters']) == 290
        assert len({x['name'] for x in model['parameters']}) == 290
        assert sum(x['numel'] for x in model['parameters']) == model['unique_numel'] == 494032768
        assert sum(x['bytes'] for x in model['parameters']) == model['unique_raw_bytes'] == 1976131072
        assert all(x['dtype'] == 'torch.float32' and x['bytes'] == x['numel'] * 4 and math.prod(x['shape']) == x['numel'] for x in model['parameters'])
        assert sha(encoded(model['parameters'])) == model['canonical_parameter_manifest_sha256']
        assert model['aliases'] == models['BEFORE']['aliases']
    before = {x['name']: x for x in models['BEFORE']['parameters']}
    edited = {x['name']: x for x in models['EDITED']['parameters']}
    targets = [f'model.layers.14.mlp.{projection}_proj.weight' for projection in ('gate', 'up', 'down')]
    changed = sorted(name for name in before if before[name]['sha256'] != edited[name]['sha256'])
    assert changed == sorted(targets)
    for name in before:
        if name in targets:
            assert edited[name]['non_edit_bytes_sha256'] == before[name]['sha256']
        else:
            assert edited[name] == before[name]
    edit_rows = json_lines(ART / 'EDIT.jsonl')
    assert len(edit_rows) == 5 and edit_rows[-1]['event'] == 'FINAL_MANIFEST'
    final_edit = edit_rows[-1]
    assert final_edit['delta_words'] == 2688 and final_edit['new_parameters'] == 0 and not final_edit['architecture_changed']
    assert final_edit['stages'] == [{k: v for k, v in x.items() if k != 'event'} for x in edit_rows[:4]]
    raw_slices = (ART / 'EDIT_SLICES.bin').read_bytes()
    assert len(raw_slices) == 43008
    buffers = {}
    for index, row in enumerate(edit_rows[:4]):
        stage = ('before', 'delta', 'edited', 'restored')[index]
        assert row['event'] == 'SLICE_STAGE' and row['stage'] == stage and row['offset'] == index * 10752 and row['bytes'] == 10752
        assert [s['name'] for s in row['slices']] == targets
        for j, item in enumerate(row['slices']):
            assert item['offset'] == index * 10752 + j * 3584 and item['bytes'] == 3584
            body = raw_slices[item['offset']:item['offset'] + item['bytes']]
            assert sha(body) == item['sha256']
            buffers[(stage, item['name'])] = body
    with zipfile.ZipFile(ROOT / 'review_sources/author/runs/capital_fable_s2/delta.pt') as z:
        storage = {x.filename: z.read(x) for x in z.infolist() if re.search(r'/data/[0-9]+$', x.filename)}
    slice_report = []
    for name in targets:
        indices = [i * 4864 + 4234 for i in range(896)] if 'down_proj' in name else [4234 * 896 + i for i in range(896)]
        assert final_edit['original_indices'][name] == indices
        assert buffers['before', name] == buffers['restored', name]
        a = struct.unpack('<896f', buffers['before', name])
        delta = struct.unpack('<896f', buffers['delta', name])
        b = struct.unpack('<896f', buffers['edited', name])
        assert all(math.isfinite(v) for v in a + delta + b)
        reconstructed = b''.join(struct.pack('<f', x + y) for x, y in zip(a, delta))
        assert reconstructed == buffers['edited', name]
        delta_matches = [member for member, raw in storage.items() if raw == buffers['delta', name]]
        index_matches = [member for member, raw in storage.items() if raw == struct.pack('<896q', *indices)]
        assert delta_matches and index_matches
        changed_words = sum(buffers['before', name][4*i:4*i+4] != buffers['edited', name][4*i:4*i+4] for i in range(896))
        slice_report.append({'name': name, 'words': 896, 'changed_stored_words': changed_words,
                             'nonzero_delta_words': sum(v != 0 for v in delta),
                             'max_abs_delta': max(map(abs, delta)), 'delta_l2': math.sqrt(sum(v*v for v in delta)),
                             'stored_f32_addition_reconstructs_edited_words': True,
                             'restored_words_equal_before': True,
                             'author_pt_matching_delta_storage_members': delta_matches,
                             'author_pt_matching_index_storage_members': index_matches})

    forward_rows = json_lines(ART / 'FORWARDS.jsonl')
    assert len(forward_rows) == 960
    begins = {}
    for index in range(480):
        begin, end = forward_rows[2*index:2*index+2]
        assert begin['event'] == 'BEGIN' and end['event'] == 'RETURN'
        assert begin['ordinal'] == end['ordinal'] == index + 1 and begin['phase'] == end['phase']
        assert begin['batch_rows'] == begin['input_shape'][0]
        assert math.prod(begin['input_shape']) == begin['input_token_slots']
        begins[index + 1] = begin
    seen_batches = {}
    generation_ordinals = set()
    for row in rows:
        identity = (row['condition'], row['template'], row['split'], row['batch_start'])
        interval = (row['forward_first_ordinal'], row['forward_last_ordinal'])
        assert seen_batches.setdefault(identity, interval) == interval
        first, last = interval
        assert last - first + 1 == max_new_tokens
        phase = '/'.join(identity[:3]) + '/batch' + str(identity[3] // 32)
        assert all(begins[i]['phase'] == phase for i in range(first, last+1))
        assert begins[first]['input_shape'][1] == len(row['input_ids'])
        generation_ordinals.update(range(first, last+1))
    assert len(seen_batches) == 54 and len(generation_ordinals) == 432
    assert all('wikitext' in begins[i]['phase'] for i in set(begins) - generation_ordinals)
    observed_ops = {'model_forward_started': len(begins), 'model_forward_returned': len(begins),
        'input_token_slots_in_forward_calls': sum(x['input_token_slots'] for x in begins.values()),
        'attention_mask_slots_observed': sum(x['attention_mask_slots'] for x in begins.values()),
        'sequence_rows_in_forward_calls': sum(x['batch_rows'] for x in begins.values()),
        'generate_calls_returned': len(seen_batches), 'generation_sequences_durably_saved': len(rows)}
    assert all(result['operations'][k] == costs['operations'][k] == v for k, v in observed_ops.items())
    assert sum(len(x['input_ids']) for x in rows) + 7 * len(rows) + 48 * 512 == observed_ops['input_token_slots_in_forward_calls']

    wiki = json_lines(ART / 'WIKITEXT.jsonl')
    losses = [x for x in wiki if x['event'] == 'LOSS']
    frozen_windows = [x for x in wiki if x['event'] == 'FROZEN_WINDOWS']
    assert len(losses) == 48 and len(frozen_windows) == 1 and len(frozen_windows[0]['tokens']) == 12288
    ppl_checks = {}
    for condition in ('base', 'edited'):
        local = sorted((x for x in losses if x['condition'] == condition), key=lambda x: x['window'])
        assert [x['window'] for x in local] == list(range(24))
        assert all(x['tokens'] == 512 and x['causal_scored_tokens'] == 511 for x in local)
        metric = result['metrics'][condition + '/wikitext']
        assert [x['loss'] for x in local] == metric['losses']
        assert all(struct.pack('<f', x['loss']).hex() == x['loss_original_bytes_hex'] for x in local)
        total = sum(x['loss'] for x in local)
        assert total == metric['sum_loss']
        mean_raw = struct.pack('<f', total / 24)
        assert mean_raw.hex() == metric['mean_tensor_f32_hex']
        assert struct.pack('<f', metric['perplexity']).hex() == metric['ppl_tensor_f32_hex']
        mean = struct.unpack('<f', mean_raw)[0]
        ppl_checks[condition] = {'windows': 24, 'loss_words_and_order_match': True,
            'mean_f32_bits_match': True, 'reported_perplexity': metric['perplexity'],
            'local_libm_exp_then_f32_matches_reported_bits': struct.pack('<f', math.exp(mean)).hex() == metric['ppl_tensor_f32_hex']}

    report = {'schema': 'icl-v2-independent-saved-output-review-v1', 'passed': True,
        'scope': 'Frozen author primary scores independently recomputed from saved rows; two secondary exact-match descriptions. No new model/tokenizer runs.',
        'primary_author_source_sha256': sha(source.read_bytes()), 'primary_function_sha256': pins,
        'primary_rule': 'Author normalize: NFKD, remove combining marks, trim/lowercase, first line only, trim listed trailing punctuation and quote edges. Accept any supplied alias by equality or alias followed by space/comma prefix.',
        'secondary_first_line_rule': 'Author normalize(generation) must equal normalize(one supplied alias); no prefix acceptance.',
        'secondary_full_generation_rule': 'Same Unicode/case/end-punctuation/quote rules but no first-line truncation; retain internal whitespace/newlines; the entire result must equal one fully normalized alias.',
        'secondary_status': 'Descriptive post-replay audit; not a replacement primary endpoint, model selection criterion, or unseen evaluation.',
        'generation_rows': len(rows), 'groups': len(summaries), 'fragment_counts': fragment_counts,
        'all_row_primary_and_normalization_fields_recomputed_equal': True,
        'all_inputs_answers_and_prompts_match_frozen_split_and_author_templates': True,
        'group_metrics': summaries, 'paired_output_analysis': pair_summaries,
        'model_identity': {'unique_parameters': 494032768, 'unique_f32_raw_bytes': 1976131072,
            'unique_parameter_records': 290, 'aliases_unchanged': True,
            'model_before_restored_final_files_byte_identical': True,
            'model_file_sha256': {k: sha(v) for k, v in model_bytes.items()},
            'changed_tensor_names': changed, 'unchanged_other_tensor_records': 287,
            'edited_three_tensor_non_edit_bytes_hashes_match_original': True,
            'local_review_limit': 'Full model files are cloud-computed per-tensor hash manifests, not a local 1.98 GB checkpoint. Actual slice buffers are independently reviewed byte-for-byte.'},
        'slice_review': slice_report,
        'restored_114_rows_match_including_output_token_ids': True,
        'forward_log_review': observed_ops,
        'forward_host_timing_is_not_gpu_synchronized': True,
        'wikitext_review': ppl_checks,
        'new_model_forwards': 0, 'new_backward_calls': 0, 'new_optimizer_steps': 0,
        'new_tokenizer_calls': 0, 'network_calls': 0,
        'review_wall_seconds': time.perf_counter() - start_wall,
        'review_cpu_seconds': time.process_time() - start_cpu,
        'script_sha256': sha(Path(__file__).read_bytes()),
        'inputs': [{'path': str(p.relative_to(ROOT)), 'bytes': p.stat().st_size, 'sha256': sha(p.read_bytes())}
                   for p in sorted(ART.iterdir()) if p.is_file()]}
    with (OUT / 'INDEPENDENT_GENERATION_AUDIT.jsonl').open('xb') as f:
        for row in audited:
            f.write(encoded(row))
    with (OUT / 'INDEPENDENT_REVIEW_RESULT.json').open('xb') as f:
        f.write(encoded(report))
    print(json.dumps({'passed': True, 'rows': len(rows), 'groups': len(summaries),
                      'result_sha256': sha((OUT / 'INDEPENDENT_REVIEW_RESULT.json').read_bytes()),
                      'slice_changed_words': [x['changed_stored_words'] for x in slice_report],
                      'group_metrics': summaries, 'paired_output_analysis': pair_summaries}, ensure_ascii=False))


if __name__ == '__main__':
    main()
