"""Read-only official JSON metadata audit; no media, network, or model imports."""
import collections
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import time
import traceback
import zipfile
from fractions import Fraction

ROOT = Path(__file__).resolve().parent
ALIGNMENT = Path('/workspace/shared/b04_zenodo_alignment_acquisition_v1/lombardgrid_alignment.zip')
METADATA = Path('/workspace/shared/b04_zenodo_metadata_acquisition_v1/lombardgrid_json.zip')
PINS = {
    'alignment': (ALIGNMENT, 2532345, '2205fa509c74c9d5d74ece299af7da530d76f651e38391d2b364a7417b0d6309'),
    'metadata': (METADATA, 64938, '1de3299baaa6a13d8bcd458a688c94f2288a0ecca8b5a6817a055b393f5a98a6'),
}
SPLITS = {'train': ('s2', 's3', 's6', 's7'), 'dev': ('s4', 's8'), 'test': ('s5', 's10')}
FIELDS = {'SPKR', 'BLOCK', 'INDEX', 'SUBINDEX', 'COND', 'UTTERANCE', 'STATUS', 'TRANSCRIPTION'}
LIMITS = {'zip_bytes': 16777216, 'entries': 10000, 'alignment_inflated_bytes': 16777216,
          'alignment_member_bytes': 8192, 'metadata_member_bytes': 65536,
          'selected_alignment_reads': 1000, 'metadata_reads': 8, 'segments_per_record': 128,
          'number_token_characters': 40, 'output_file_bytes': 4194304,
          'output_total_bytes': 16777216, 'elapsed_seconds': 60}
START = time.monotonic()
WORK = {'metadata_members_read': 0, 'alignment_members_read': 0,
        'metadata_bytes_read': 0, 'alignment_bytes_read': 0, 'segments_inspected': 0,
        'media_reads': 0, 'network_requests': 0, 'model_calls': 0}
WRITTEN = []

class NumericToken(str):
    pass

def check_time():
    if time.monotonic() - START > LIMITS['elapsed_seconds']:
        raise TimeoutError('metadata audit wall budget expired')

def sha(body):
    return hashlib.sha256(body).hexdigest()

def identity(path):
    body = path.read_bytes()
    return {'path': str(path), 'bytes': len(body), 'sha256': sha(body)}

def pin_inputs():
    result = {}
    for key, (path, size, digest) in PINS.items():
        row = identity(path)
        assert row['bytes'] == size and row['sha256'] == digest, key
        result[key] = row
    result['auditor'] = identity(Path(__file__).resolve())
    return result

def unique_object(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError('duplicate JSON key: ' + key)
        result[key] = value
    return result

def loads(body, tokens=False):
    kw = {'object_pairs_hook': unique_object}
    if tokens:
        kw.update(parse_int=NumericToken, parse_float=NumericToken)
    return json.loads(body.decode('utf-8'), parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite JSON')), **kw)

def write(name, value):
    body = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    assert len(body) <= LIMITS['output_file_bytes']
    assert sum(x['bytes'] for x in WRITTEN) + len(body) <= LIMITS['output_total_bytes']
    path = ROOT / 'results' / name
    with path.open('xb') as handle:
        handle.write(body)
        handle.flush()
        os.fsync(handle.fileno())
    row = {'relative_path': 'results/' + name, 'bytes': len(body), 'sha256': sha(body)}
    WRITTEN.append(row)
    return row

def decimal_text(value):
    if value == 0:
        return '0'
    sign = '-' if value < 0 else ''
    numerator, denominator = abs(value.numerator), value.denominator
    a = b = 0
    while denominator % 2 == 0:
        denominator //= 2
        a += 1
    while denominator % 5 == 0:
        denominator //= 5
        b += 1
    assert denominator == 1
    scale = max(a, b)
    number = numerator * 2 ** (scale - a) * 5 ** (scale - b)
    digits = str(number).rjust(scale + 1, '0')
    return sign + (digits[:-scale] + '.' + digits[-scale:] if scale else digits)

def number(token):
    assert type(token) is NumericToken and len(token) <= LIMITS['number_token_characters']
    assert re.fullmatch(r'-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]{1,2})?', token)
    value = Fraction(token)
    assert abs(value) <= 1000000
    return value

def directory_rows(archive):
    infos = archive.infolist()
    assert len(infos) <= LIMITS['entries']
    assert len({x.filename for x in infos}) == len(infos)
    assert sum(x.file_size for x in infos) <= LIMITS['alignment_inflated_bytes']
    rows = []
    for info in infos:
        path = PurePosixPath(info.filename)
        assert not path.is_absolute() and '..' not in path.parts and '\\' not in info.filename
        assert not info.flag_bits & 1
        assert ((info.external_attr >> 16) & 0o170000) != 0o120000
        assert info.compress_type in (0, 8)
        if not info.is_dir():
            assert path.suffix == '.json' and info.file_size <= LIMITS['alignment_member_bytes']
        rows.append({'name': info.filename, 'bytes': info.file_size, 'compressed_bytes': info.compress_size,
                     'crc32': format(info.CRC, '08x'), 'directory': info.is_dir(),
                     'compression_method': info.compress_type, 'header_offset': info.header_offset})
    return rows

def metadata_rows():
    rows, members = [], []
    with zipfile.ZipFile(METADATA) as archive:
        for split, speakers in SPLITS.items():
            for speaker in speakers:
                check_time()
                name = 'lombardgrid/json/' + speaker + '.json'
                info = archive.getinfo(name)
                assert info.file_size <= LIMITS['metadata_member_bytes']
                body = archive.read(info)
                WORK['metadata_members_read'] += 1
                WORK['metadata_bytes_read'] += len(body)
                value = loads(body)
                assert type(value) is list and len(value) == 100
                members.append({'member': name, 'bytes': len(body), 'sha256': sha(body), 'crc32': format(info.CRC, '08x')})
                for index, row in enumerate(value):
                    assert type(row) is dict and set(row) == FIELDS
                    assert all(type(x) is str for x in row.values()) and row['SPKR'] == speaker
                    rows.append({'split': split, 'metadata_member': name, 'row_index_zero_based': index, 'raw': row})
    assert len(rows) == 800 and WORK['metadata_members_read'] == LIMITS['metadata_reads']
    assert len({tuple(x['raw'][k] for k in ('SPKR', 'BLOCK', 'INDEX', 'SUBINDEX')) for x in rows}) == 800
    assert len({tuple(x['raw'][k] for k in ('SPKR', 'COND', 'UTTERANCE')) for x in rows}) == 800
    return rows, members

def alignment_rows(archive, directory):
    selected = {x for speakers in SPLITS.values() for x in speakers}
    rows = {}
    phones = collections.Counter()
    time_values = []
    all_gaps = []
    for info in directory:
        if info['directory'] or PurePosixPath(info['name']).name.split('_')[0] not in selected:
            continue
        check_time()
        assert WORK['alignment_members_read'] < LIMITS['selected_alignment_reads']
        name = info['name']
        assert re.fullmatch(r'lombardgrid/alignment/s[0-9]+_[pl]_[a-z0-9]{6}\.json', name)
        body = archive.read(name)
        WORK['alignment_members_read'] += 1
        WORK['alignment_bytes_read'] += len(body)
        value = loads(body, True)
        stem = PurePosixPath(name).stem
        assert type(value) is dict and list(value) == [stem]
        segments = value[stem]
        assert type(segments) is list and 0 < len(segments) <= LIMITS['segments_per_record']
        raw_segments, gaps, ends, offsets = [], [], [], []
        for i, segment in enumerate(segments):
            assert type(segment) is dict and set(segment) == {'duration', 'offset', 'phone'}
            assert type(segment['phone']) is str and 0 < len(segment['phone']) <= 64
            offset, duration = number(segment['offset']), number(segment['duration'])
            WORK['segments_inspected'] += 1
            phones[segment['phone']] += 1
            time_values.extend((offset, duration))
            if i:
                gaps.append(offset - ends[-1])
            offsets.append(offset)
            ends.append(offset + duration)
            raw_segments.append({'offset_literal': str(segment['offset']), 'duration_literal': str(segment['duration']), 'phone': segment['phone']})
        all_gaps.extend(gaps)
        rows[name] = {'member': name, 'bytes': len(body), 'sha256': sha(body), 'crc32': info['crc32'],
                      'top_key': stem, 'segments': raw_segments, 'segment_count': len(segments),
                      'first_offset': decimal_text(offsets[0]), 'last_end': decimal_text(ends[-1]),
                      'duration_min': decimal_text(min(number(x['duration']) for x in segments)),
                      'all_offsets_nonnegative': all(x >= 0 for x in offsets),
                      'all_durations_positive': all(number(x['duration']) > 0 for x in segments),
                      'offsets_strictly_increasing': all(b > a for a, b in zip(offsets, offsets[1:])),
                      'exact_decimal_gap_counts': {'zero': sum(x == 0 for x in gaps), 'positive': sum(x > 0 for x in gaps), 'negative': sum(x < 0 for x in gaps)},
                      'nonzero_gaps': [{'after_segment': i, 'gap': decimal_text(x)} for i, x in enumerate(gaps) if x],
                      'explicit_time_units': None, 'explicit_time_origin': None, 'media_sync_verified': False}
    metrics = {'phone_counts': dict(sorted(phones.items())), 'time_values_on_exact_0_01_grid': sum((x * 100).denominator == 1 for x in time_values),
               'time_values_total': len(time_values), 'gap_counts': {'zero': sum(x == 0 for x in all_gaps), 'positive': sum(x > 0 for x in all_gaps), 'negative': sum(x < 0 for x in all_gaps)},
               'max_absolute_gap': decimal_text(max(map(abs, all_gaps), default=Fraction(0)))}
    return rows, metrics

def link_rows(rows, alignments):
    linked = []
    for item in rows:
        raw = item['raw']
        expected = 'lombardgrid/alignment/' + '_'.join(raw[k] for k in ('SPKR', 'COND', 'UTTERANCE')) + '.json'
        trans_candidate = None
        if raw['STATUS'] == 'WRONG' and re.fullmatch('[a-z0-9]{6}', raw['TRANSCRIPTION']):
            alternative = 'lombardgrid/alignment/' + '_'.join((raw['SPKR'], raw['COND'], raw['TRANSCRIPTION'])) + '.json'
            trans_candidate = {'name': alternative, 'exists': alternative in alignments,
                               'same_as_expected': alternative == expected, 'used_for_match': False}
        linked.append({**item, 'expected_member': expected, 'exact_literal_match': expected in alignments,
                       'alignment_sha256': alignments[expected]['sha256'] if expected in alignments else None,
                       'transcription_name_diagnostic_only': trans_candidate,
                       'physical_media_identity_verified': False})
    return linked

def main():
    before = pin_inputs()
    rows, metadata_members = metadata_rows()
    with zipfile.ZipFile(ALIGNMENT) as archive:
        directory = directory_rows(archive)
        alignments, metrics = alignment_rows(archive, directory)
    linked = link_rows(rows, alignments)
    expected = {x['expected_member'] for x in linked}
    pairs = collections.defaultdict(list)
    for row in linked:
        pairs[(row['raw']['SPKR'], row['raw']['UTTERANCE'])].append(row)
    pair_counts = collections.Counter()
    for values in pairs.values():
        if len(values) == 2 and {x['raw']['COND'] for x in values} == {'p', 'l'}:
            pair_counts['exact_p_l_pairs'] += 1
            pair_counts['both_exact_alignment'] += all(x['exact_literal_match'] for x in values)
            pair_counts['both_CORRECT_and_exact_alignment'] += all(x['exact_literal_match'] and x['raw']['STATUS'] == 'CORRECT' for x in values)
    counters = {}
    for group, predicate in [(s, lambda x, s=s: x['raw']['SPKR'] == s) for ss in SPLITS.values() for s in ss] + [(s, lambda x, s=s: x['split'] == s) for s in SPLITS]:
        group_rows = [x for x in linked if predicate(x)]
        counters[group] = {'records': len(group_rows), 'matched': sum(x['exact_literal_match'] for x in group_rows),
                           'missing': sum(not x['exact_literal_match'] for x in group_rows),
                           'status_by_match': dict(collections.Counter(x['raw']['STATUS'] + ('_matched' if x['exact_literal_match'] else '_missing') for x in group_rows))}
    summary = {'schema': 'b04.alignment.metadata.audit.v1', 'status': 'COMPLETED_METADATA_ONLY',
               'rows': len(rows), 'selected_alignment_members': len(alignments), 'by_group': counters,
               'exact_matched_rows': sum(x['exact_literal_match'] for x in linked),
               'missing_rows': [x for x in linked if not x['exact_literal_match']],
               'extra_selected_alignment_members': sorted(set(alignments) - expected),
               'wrong_rows_with_exact_alignment': [x for x in linked if x['raw']['STATUS'] == 'WRONG' and x['exact_literal_match']],
               'pair_counts': dict(pair_counts), 'time_and_phone_metrics': metrics,
               'first_offset_counts': dict(collections.Counter(x['first_offset'] for x in alignments.values())),
               'last_end_min': decimal_text(min(Fraction(x['last_end']) for x in alignments.values())),
               'last_end_max': decimal_text(max(Fraction(x['last_end']) for x in alignments.values())),
               'shape_checks': {key: sum(x[key] for x in alignments.values()) for key in ('all_offsets_nonnegative', 'all_durations_positive', 'offsets_strictly_increasing')},
               'all_selected_top_keys_equal_member_stem': True, 'json_fields': ['duration', 'offset', 'phone'],
               'explicit_time_units': None, 'explicit_time_origin': None, 'physical_audio_video_sync': None,
               'full_archive_body_crc_scope': 'selected bodies only; count in work; all archive bytes SHA/MD5 and all central entries read',
               'row_selection_changed': False, 'normalization_or_transcription_replacement': False,
               'training_or_scientific_evaluation': False, 'limits': LIMITS, 'work': dict(WORK)}
    write('ZIP_DIRECTORY_V1.json', {'schema': 'b04.alignment.directory.v1', 'rows': directory})
    write('ALIGNMENT_RECORDS_V1.json', {'schema': 'b04.alignment.records.v1', 'rows': list(alignments.values())})
    write('ROW_MATCHES_V1.json', {'schema': 'b04.alignment.row.matches.v1', 'rows': linked})
    write('ALIGNMENT_SUMMARY_V1.json', summary)
    after = pin_inputs()
    assert before == after
    write('SOURCE_IDENTITIES_V1.json', {'before': before, 'after': after, 'equal': True, 'metadata_members': metadata_members})
    check_time()
    receipt = {'schema': 'b04.alignment.audit.run.v1', 'status': 'COMPLETED_METADATA_ONLY',
               'elapsed_seconds': time.monotonic() - START, 'work': dict(WORK),
               'retained_outputs_before_this_receipt': list(WRITTEN), 'limits': LIMITS,
               'no_files_extracted': True, 'actual_model_execution': False}
    write('AUDIT_RUN_RECEIPT_V1.json', receipt)
    check_time()
    print(json.dumps({'status': receipt['status'], 'exact_matched_rows': summary['exact_matched_rows'],
                      'missing_rows': len(summary['missing_rows']), 'elapsed_seconds': receipt['elapsed_seconds'], 'work': WORK}))

if __name__ == '__main__':
    try:
        main()
    except BaseException as primary:
        saved_tb = primary.__traceback__
        try:
            write('FAILURE_V1.json', {'type': type(primary).__name__, 'message': str(primary),
                                     'traceback': traceback.format_exc(), 'work': WORK})
        except BaseException:
            pass
        raise primary.with_traceback(saved_tb)
