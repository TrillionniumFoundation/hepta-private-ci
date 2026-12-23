"""Validate saved small science artifacts; never executes model/source members."""
import io
import stat
import zipfile
from kaggle_contract import EVENT, need, pin
from kaggle_io import unique


def science_bundle(raw):
    need(type(raw) is bytes and 0 < len(raw) <= 2 << 20, 'SMALL_SCIENCE_BUNDLE')
    decoded = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        rows = archive.infolist()
        need(1 <= len(rows) <= 128 and len({r.filename for r in rows}) == len(rows), 'BUNDLE_MEMBER_AXIS')
        total = 0
        for row in rows:
            need('/' not in row.filename and '\\' not in row.filename
                 and row.filename not in ('', '.', '..') and row.compress_type == zipfile.ZIP_STORED
                 and 0 <= row.file_size <= 256 << 10 and not row.flag_bits & 1
                 and stat.S_ISREG(row.external_attr >> 16), 'BUNDLE_MEMBER_FORMAT')
            total += row.file_size; need(total <= 2 << 20, 'BUNDLE_EXPANDED_CAP')
            body = archive.read(row); need(len(body) == row.file_size, 'BUNDLE_COMPLETE_MEMBER')
            decoded[row.filename] = body
    need('RESULT.json' in decoded and 'OUTPUT_MANIFEST.json' in decoded, 'BUNDLE_TERMINAL_MEMBERS')
    manifest = unique(decoded['OUTPUT_MANIFEST.json'])
    need(manifest['schema'] == 'hepta-pocket72-cloud-output-v1'
         and type(manifest['files']) is list, 'SCIENTIFIC_MANIFEST_SCHEMA')
    expected = {row['name']: {k: row[k] for k in ('bytes', 'sha256')} for row in manifest['files']}
    need(len(expected) == len(manifest['files']) and set(expected) == set(decoded) - {'OUTPUT_MANIFEST.json'},
         'COMPLETE_SCIENTIFIC_MANIFEST_AXIS')
    need(all(pin(decoded[name]) == wanted for name, wanted in expected.items()), 'ALL_SCIENTIFIC_MEMBER_PINS')
    result = unique(decoded['RESULT.json'])
    need(result['schema'] == 'hepta-pocket72-private-t4-sixff-report-v1' and result['event'] == EVENT
         and result['scientific_attempt_reported'] is True and result['production_adoption'] is False
         and result['model_accuracy_claimed'] is False and result['WATCH226_used'] is False
         and result['training_or_parameter_edits'] == 0, 'SCIENTIFIC_REPORT_SCOPE')
    need(type(result['science_completed']) is bool
         and type(result['new_epoch_repeat_qualification_passed']) is bool, 'SCIENTIFIC_STATUS_TYPES')
    if result['science_completed']:
        need(result['failure'] is None, 'SUCCESS_HAS_NO_FAILURE')
        for key in ('full_model_started', 'full_model_returned', 'observers_completed',
                    'encoder_host_started', 'encoder_host_returned', 'scorer_host_started',
                    'scorer_host_returned', 'ACT_host_started', 'ACT_host_returned'):
            need(type(result['ledger'][key]) is int and result['ledger'][key] == 6, 'COMPLETE_SIX_CALL_LEDGER')
        need(result['result']['encoder_features_are_new_full_forward_outputs'] is True
             and result['new_epoch_repeat_qualification_passed']
             == result['result']['capture']['all_repeat_word_checks_passed'], 'REPEAT_RESULT_BINDING')
    else:
        need(result['failure'] is not None and result['new_epoch_repeat_qualification_passed'] is False,
             'NEGATIVE_SCIENTIFIC_ATTEMPT_PRESERVED')
    return {'bundle': pin(raw), 'manifest': pin(decoded['OUTPUT_MANIFEST.json']),
            'result': pin(decoded['RESULT.json']), 'members': len(decoded),
            'science_completed': result['science_completed'],
            'new_epoch_repeat_qualification_passed': result['new_epoch_repeat_qualification_passed'],
            'ledger': result['ledger'], 'production_adoption': False}
