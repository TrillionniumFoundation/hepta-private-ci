"""Read-only root recount of retained H3 text and restoration evidence."""
from pathlib import Path
from collections import Counter
import hashlib
import json
import re
import time
import unicodedata

ROOT = Path('/tmp/wsp601614-H3-retained-v1/artifacts')
AUDIT = Path('/tmp/wsp601614-H3-independent-audit-v1/RESULT.json')
OUT = Path('/tmp/wsp601614-root-v98-theory/H3_ROOT_RECOUNT.json')


def normalize(value, first):
    value = unicodedata.normalize('NFKD', value)
    value = ''.join(ch for ch in value if not unicodedata.combining(ch))
    value = value.strip().lower()
    if first:
        value = value.split('\n', 1)[0].strip()
    return re.sub(r'[.,;:!?"“”‘’]+$', '', value).strip().strip('\'"')


def main():
    start_cpu, start_wall = time.process_time(), time.monotonic()
    audit_bytes = AUDIT.read_bytes()
    assert len(audit_bytes) == 104774
    assert hashlib.sha256(audit_bytes).hexdigest() == '1855c44c0606908825630b1054a533da1e64f64ec417753d8cf9187d08947769'
    audited = json.loads(audit_bytes)
    assert audited['complete'] and audited['failure'] is None
    pins, decoded = {}, []
    for i in range(5):
        name = f'GENERATIONS_{i}.jsonl'
        raw = (ROOT/name).read_bytes()
        pin = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
        expected = audited['input_pins'][name]
        assert all(expected[k] == v for k, v in pin.items()), name
        pins[name] = pin
        assert raw.endswith(b'\n') and len(raw.splitlines()) <= 128
        decoded.extend(json.loads(line) for line in raw.splitlines())
    assert len(decoded) == 608
    seen, counts, by_key = set(), Counter(), {}
    for row in decoded:
        key = (row['condition'], row['template'], row['m49'])
        assert key not in seen
        seen.add(key)
        by_key[key] = row
        first, full = normalize(row['decoded_raw'], True), normalize(row['decoded_raw'], False)
        answers = {normalize(a, True) for a in row['answers']}
        full_answers = {normalize(a, False) for a in row['answers']}
        strict = first in answers
        complete = full in full_answers
        prefix = bool(first) and any(first == a or first.startswith(a+' ') or first.startswith(a+',') for a in answers)
        assert strict == row['strict_firstline_exact']
        assert complete == row['strict_fullgeneration_exact']
        assert prefix == row['correct']
        assert first == row['normalized'] and full == row['full_normalized']
        for label, value in [('rows', 1), ('strict_firstline_exact', strict), ('strict_fullgeneration_exact', complete), ('author_prefix', prefix)]:
            counts[(row['condition'], row['template'], label)] += int(value)
    table = {}
    for arm, fmt, _ in counts:
        key = arm+'/'+fmt
        table[key] = {name: counts[(arm, fmt, name)] for name in ('rows', 'strict_firstline_exact', 'strict_fullgeneration_exact', 'author_prefix')}
        assert table[key]['rows'] == 32
        assert all(table[key][name] == audited['strict_scores'][key][name] for name in ('rows', 'strict_firstline_exact', 'strict_fullgeneration_exact'))
        assert table[key]['author_prefix'] == audited['author_prefix_scores'][key]['correct']
    for (arm, fmt, m49), row in by_key.items():
        if arm == 'restored':
            old = by_key[('parent', fmt, m49)]
            for name in ('generated_suffix_ids', 'decoded_raw', 'normalized', 'full_normalized', 'strict_firstline_exact', 'strict_fullgeneration_exact', 'correct'):
                assert old[name] == row[name]
    restorations = [json.loads(line) for line in (ROOT/'RESTORATIONS.jsonl').read_bytes().splitlines()]
    assert len(restorations) == 4
    arms = [r for r in restorations if r['event'] == 'ARM_RESTORATION']
    final = [r for r in restorations if r['event'] == 'FINAL_BEHAVIOR_RESTORATION']
    assert {r['endpoint'] for r in arms} == {'parent', 'E3', 'Adam_C82'} and len(arms) == 3
    assert len(final) == 1 and final[0]['all_32_generation_token_lists_and_strings_identical']
    assert all(r['completed'] and r['support_bytes_equal_original'] and r['whole_identity_objects_equal'] and not r['assignment_errors'] for r in restorations)
    primary = {arm: sum(table[arm+'/'+f]['strict_firstline_exact'] for f in ('capital_field', 'capital_instruction')) for arm in ('parent', 'E3', 'Adam_C82')}
    assert primary == {'parent': 28, 'E3': 31, 'Adam_C82': 26}
    costs = json.loads((ROOT/'COSTS.json').read_bytes())
    assert costs['operations'] == audited['operations']
    assert costs['operations']['model_forward_returned'] == 224
    assert costs['operations']['backwards'] == costs['operations']['optimizer_steps'] == 0
    result = {'schema': 'root-H3-retained-recount-v1', 'complete': True,
              'audit_sha256': hashlib.sha256(audit_bytes).hexdigest(), 'generation_pins': pins,
              'rows_recounted': 608, 'full_table': table, 'primary': primary,
              'primary_denominator': 64, 'entities': 32, 'restored_rows_equal': 32,
              'full_arm_restoration_records': 3, 'final_behavior_restoration_records': 1,
              'initial_root_recount_failure_retained': 'ROOT_RECOUNT_H3_V1_FAILURE.json',
              'new_model_or_tokenizer_calls': 0,
              'sample_scope': 'same fixed32 H2 cohort; descriptive H3 repeat; no independent population confirmation',
              'worker_wall_seconds': costs['worker_wall_seconds'],
              'worker_own_cpu_seconds': costs['worker_own_cpu_seconds'],
              'public_payload_download_bytes': costs['downloads']['completed_bytes'],
              'own_cpu_seconds': time.process_time()-start_cpu, 'wall_seconds': time.monotonic()-start_wall}
    OUT.write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)+'\n')
    raw = OUT.read_bytes()
    print(json.dumps({'path': str(OUT), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(), 'primary': primary}))


if __name__ == '__main__':
    main()
