"""Derive name-collision diagnostics only from the retained audit JSON."""
import collections
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PINS = {
    'ROW_MATCHES_V1.json': 'a3e7ac8c1c017b3d22658b859f641762eaa962f91a08d8de55349760f644baf8',
    'ALIGNMENT_RECORDS_V1.json': 'b748f03dabf3eb7ef0be631655d25d3f4e3597d3e7efaef490cc91144863b430',
}
inputs, loaded = [], {}
for name, digest in PINS.items():
    body = (ROOT / 'results' / name).read_bytes()
    assert len(body) <= 4194304 and hashlib.sha256(body).hexdigest() == digest
    inputs.append({'name': name, 'bytes': len(body), 'sha256': digest})
    loaded[name] = json.loads(body)
rows = loaded['ROW_MATCHES_V1.json']['rows']
records = loaded['ALIGNMENT_RECORDS_V1.json']['rows']
assert len(rows) == 800 and len(records) == 788
owners = collections.defaultdict(list)
for row in rows:
    owners[row['expected_member']].append(row)

def ref(row):
    return {'speaker': row['raw']['SPKR'], 'row_index_zero_based': row['row_index_zero_based'],
            'STATUS': row['raw']['STATUS'], 'UTTERANCE': row['raw']['UTTERANCE'],
            'TRANSCRIPTION': row['raw']['TRANSCRIPTION'], 'COND': row['raw']['COND']}

diagnostics = []
for row in rows:
    candidate = row['transcription_name_diagnostic_only']
    if candidate is None:
        continue
    owner_rows = owners.get(candidate['name'], [])
    other_owners = [x for x in owner_rows if (x['metadata_member'], x['row_index_zero_based']) != (row['metadata_member'], row['row_index_zero_based'])]
    diagnostics.append({'source_row': ref(row), 'candidate_member': candidate['name'],
                        'candidate_exists': candidate['exists'], 'same_as_prompt_member': candidate['same_as_expected'],
                        'prompt_name_owners': [ref(x) for x in owner_rows],
                        'other_prompt_name_owners': [ref(x) for x in other_owners],
                        'binding_was_changed': False})
result = {
    'schema': 'b04.alignment.filename.ambiguity.v1',
    'status': 'READONLY_METADATA_DERIVATION', 'inputs': inputs,
    'six_character_WRONG_transcriptions': len(diagnostics),
    'transcription_candidates_exist': sum(x['candidate_exists'] for x in diagnostics),
    'candidates_same_as_original_prompt': sum(x['same_as_prompt_member'] for x in diagnostics),
    'candidates_owned_by_another_prompt_row': sum(bool(x['other_prompt_name_owners']) for x in diagnostics),
    'candidates_without_original_prompt_owner': sum(not x['prompt_name_owners'] for x in diagnostics),
    'diagnostics': diagnostics,
    'segment_count_min': min(x['segment_count'] for x in records),
    'segment_count_max': max(x['segment_count'] for x in records),
    'first_phone_counts': dict(collections.Counter(x['segments'][0]['phone'] for x in records)),
    'last_phone_counts': dict(collections.Counter(x['segments'][-1]['phone'] for x in records)),
    'number_literal_style_counts': dict(collections.Counter('decimal_or_exponent' if any(c in s[k] for c in '.eE') else 'integer' for x in records for s in x['segments'] for k in ('duration_literal', 'offset_literal'))),
    'physical_take_resolution': None, 'time_units': None, 'new_zip_body_reads': 0,
    'media_reads': 0, 'model_calls': 0, 'scientific_calls': 0,
}
for item in inputs:
    body = (ROOT / 'results' / item['name']).read_bytes()
    assert len(body) == item['bytes'] and hashlib.sha256(body).hexdigest() == item['sha256']
body = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
assert len(body) <= 262144
path = ROOT / 'results' / 'FILENAME_AMBIGUITIES_V1.json'
with path.open('xb') as handle:
    handle.write(body)
    handle.flush()
    os.fsync(handle.fileno())
print(json.dumps({'path': str(path), 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest(),
                  'other_prompt_owners': result['candidates_owned_by_another_prompt_row'],
                  'new_candidates': result['candidates_without_original_prompt_owner']}))
