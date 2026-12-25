"""Check frozen bytes and retained computations, without data imports or a model."""
from pathlib import Path, PurePosixPath
from fractions import Fraction
import ast
import gzip
import hashlib
import io
import json
import math
import struct
import zipfile

ROOT = Path(__file__).resolve().parent
CHECKS = 0


def check(condition, message):
    global CHECKS
    CHECKS += 1
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def path_from(value):
    path = PurePosixPath(value)
    check(not path.is_absolute() and bool(path.parts) and all(part not in ('', '.', '..') for part in path.parts),
          'unsafe relative path')
    return Path(*path.parts)


def npy_words(raw):
    check(raw[:6] == b'\x93NUMPY' and raw[6:8] in (b'\x01\x00', b'\x02\x00', b'\x03\x00'), 'NPY format')
    header_end = 10 if raw[6] == 1 else 12
    size = int.from_bytes(raw[8:header_end], 'little')
    check(0 < size < 65536 and header_end + size <= len(raw), 'NPY header bound')
    header = ast.literal_eval(raw[header_end:header_end + size].decode('utf-8' if raw[6] == 3 else 'latin1').strip())
    check(set(header) == {'descr', 'fortran_order', 'shape'} and header['fortran_order'] is False, 'NPY header')
    check(isinstance(header['shape'], tuple) and all(type(value) is int and value >= 0 for value in header['shape']), 'NPY shape')
    payload = raw[header_end + size:]
    check(header['descr'] == '<f8' and len(payload) == math.prod(header['shape']) * 8, 'F64 parameter words')
    for value in struct.iter_unpack('<d', payload):
        check(math.isfinite(value[0]), 'finite parameter')
    return header['shape'], payload


def main():
    manifest = json.loads((ROOT / 'MANIFEST.json').read_bytes())
    expected = set()
    published_bytes = 0
    for row in manifest['files']:
        check(row['path'] not in expected, 'unique publication file')
        expected.add(row['path'])
        raw = (ROOT / path_from(row['path'])).read_bytes()
        check(len(raw) == row['bytes'] and digest(raw) == row['sha256'], 'publication identity')
        check(len(raw) <= 512000, 'repository blob-size rule')
        published_bytes += len(raw)
    actual = {str(path.relative_to(ROOT)) for path in ROOT.rglob('*') if path.is_file()}
    check(actual == expected | {'MANIFEST.json'}, 'complete publication inventory')
    check(len(expected) == manifest['file_count'] and published_bytes == manifest['total_bytes'], 'publication totals')

    index = json.loads((ROOT / 'ORIGINALS_INDEX.json').read_bytes())
    originals = {}
    for row in index['files']:
        check(row['path'] not in originals, 'unique original path')
        path_from(row['path'])
        stored = (ROOT / path_from(row['storage'])).read_bytes()
        check(len(stored) == row['stored_bytes'] and digest(stored) == row['stored_sha256'], 'compressed identity')
        raw = gzip.decompress(stored)
        check(len(raw) == row['bytes'] and digest(raw) == row['sha256'], 'exact original identity')
        originals[row['path']] = raw
    check(len(originals) == index['original_count'] == 125, 'all originals')
    check(sum(map(len, originals.values())) == index['original_bytes'], 'all original bytes')
    remote_manifest = json.loads(originals['ORIGINALS.json'])
    check(digest(originals['ORIGINALS.json']) == index['remote_originals_manifest_sha256'], 'remote manifest binding')
    check(remote_manifest['file_count'] == 111 and len(remote_manifest['files']) == 111, 'remote original count')
    for row in remote_manifest['files']:
        raw = originals[row['path']]
        check(len(raw) == row['bytes'] and digest(raw) == row['sha256'], 'remote original readback')
    check(originals['author/LICENSE'] == (ROOT / 'AUTHOR_LICENSE.txt').read_bytes(), 'original author license')

    plan_raw = originals['REPLAY_PLAN.json']
    plan = json.loads(plan_raw)
    primary_raw = originals['replay/RESULT.json']
    primary = json.loads(primary_raw)
    audit_raw = originals['metric_audit/RESULT.json']
    audit = json.loads(audit_raw)
    summary = json.loads((ROOT / 'SUMMARY.json').read_bytes())
    check(digest(plan_raw) == summary['plan_sha256'] == primary['plan_sha256'] == audit['plan_sha256'], 'plan identity chain')
    check(digest(primary_raw) == summary['primary_result_sha256'] == audit['producer_result_sha256'], 'primary identity chain')
    check(digest(audit_raw) == summary['independent_result_sha256'], 'independent result identity')
    check(digest(originals['replay.py']) == primary['source_sha256'] == plan['source_sha256'], 'executed source')
    check(digest(originals['verify_replay.py']) == audit['source_sha256'] == plan['independent_checker_sha256'], 'independent source')
    check(primary['status'] == 'COMPLETE_FIXED_MENU' and audit['status'] == 'PASS', 'complete scientific results')
    check(primary['inputs_unchanged'] and audit['inputs_unchanged'] and not primary['changed_inputs'] and not audit['changed_inputs'], 'source preservation')
    check(audit['check_count'] == 406 and not audit['prediction_recomputed_from_features'], 'audit scope')
    check(primary['agent_calls'] == primary['gradient_steps'] == primary['numerical_optimizer_calls'] == primary['outer_test_rows'] == 0, 'scientific count scope')
    check(not primary['fresh_blind_evaluation'] and not primary['author_search_reproduced'] and not primary['author_pinned_environment'], 'research boundaries')
    missing_inputs = []
    external = index['excluded_external_originals']['external_public_assets_not_copied']
    for name, pin in plan['inputs'].items():
        if name in originals:
            raw = originals[name]
            check(len(raw) == pin['bytes'] and digest(raw) == pin['sha256'], 'retained sealed input')
        else:
            missing_inputs.append(name)
            check(name in external and external[name] == pin, 'explicit external input identity')

    journal_raw = originals['replay/CALLS.jsonl']
    journal = [json.loads(line) for line in journal_raw.splitlines()]
    check(len(journal) == primary['call_journal']['records'] == 78, 'complete journal')
    check(digest(journal_raw) == primary['call_journal']['sha256'], 'journal identity')
    menu = []
    for task in plan['tasks']:
        for fold in range(5):
            menu.extend([(task['name'], 'build', fold), (task['name'], 'forward', fold)])
        menu.extend([(task['name'], 'build', 5), (task['name'], 'forward', 5), (task['name'], 'forward', 6)])
    check(len(menu) == 39, 'fixed operation menu')
    counts = {'build': 0, 'forward': 0}
    row_counts = {'build': 0, 'forward': 0}
    for position, (task, kind, slot) in enumerate(menu):
        started, returned = journal[2 * position:2 * position + 2]
        check(started['sequence'] == 2 * position and returned['sequence'] == 2 * position + 1, 'journal sequence')
        check(started['phase'] == 'STARTED' and returned['phase'] == 'RETURNED', 'paired journal phases')
        expected_id = f'{task}/{kind}/{slot}'
        check(started['call_id'] == returned['call_id'] == expected_id, 'fixed call identity')
        check(started['kind'] == returned['kind'] == kind and started['task'] == returned['task'] == task, 'fixed call domain')
        check(returned['elapsed_seconds'] >= started['elapsed_seconds'], 'call time order')
        counts[kind] += 1
        row_counts[kind] += started['rows']
    check(counts == {'build': 18, 'forward': 21} and row_counts == {'build': 22495, 'forward': 13497}, 'complete observed calls and rows')

    parameter_count = 0
    logit_count = 0
    preprocessing_count = 0
    for actual_task, audited_task, planned_task, reported_task in zip(primary['tasks'], audit['tasks'], plan['tasks'], summary['tasks'], strict=True):
        name = planned_task['name']
        check(actual_task['name'] == audited_task['name'] == reported_task['name'] == name, 'all fixed task identities')
        check(actual_task['portable_author_checks_passed'] and actual_task['strict_checks_passed'], 'all task classifications')
        check(actual_task['preprocessing_equal'] and actual_task['preprocessing_canonical_equal'], 'preprocessing classification')
        check(actual_task['author_summary'] == json.loads(originals[planned_task['summary']]), 'original author summary')
        check(actual_task['author_evaluate']['network'] == reported_task['network'], 'published network size')
        check(len(actual_task['author_evaluate']['fold_auc']) == len(actual_task['author_summary']['fold_auc']) == len(audited_task['folds']) == 5, 'complete five folds')
        folded = []
        for fold, counts_record in enumerate(audited_task['folds']):
            positive = counts_record['positive_count']
            negative = counts_record['negative_count']
            concordance = counts_record['twice_concordance']
            check(positive > 0 and negative > 0 and 0 <= concordance <= 2 * positive * negative, 'valid retained AUC counts')
            exact = Fraction(concordance, 2 * positive * negative)
            check(exact == Fraction(counts_record['auc_exact']), 'exact retained fold AUC')
            check(float(exact) == actual_task['author_evaluate']['fold_auc'][fold] == actual_task['author_summary']['fold_auc'][fold], 'author fold agreement')
            folded.append(exact)
        check(sum(folded, Fraction()) / 5 == Fraction(audited_task['cv_auc_exact_mean']) == Fraction(reported_task['cv_auc_exact_mean']), 'exact mean-fold AUC')
        pooled_counts = audited_task['pooled_counts']
        pooled = Fraction(pooled_counts['twice_concordance'], 2 * pooled_counts['positive_count'] * pooled_counts['negative_count'])
        check(pooled == Fraction(audited_task['pooled_auc_exact']) == Fraction(reported_task['pooled_auc_exact']), 'retained pooled AUC')
        check(float(pooled) == actual_task['author_evaluate']['pooled_auc'] == actual_task['author_summary']['pooled_auc'], 'pooled author agreement')

        stored_network = zipfile.ZipFile(io.BytesIO(originals[planned_task['checkpoint']]))
        rebuilt_network = zipfile.ZipFile(io.BytesIO(originals[actual_task['rebuilt_checkpoint']['path']]))
        check(stored_network.testzip() is None and rebuilt_network.testzip() is None, 'checkpoint CRC')
        check(set(stored_network.namelist()) == set(rebuilt_network.namelist()), 'checkpoint array menu')
        for array_name in stored_network.namelist():
            if array_name == 'pre_json.npy':
                check(stored_network.read(array_name) == rebuilt_network.read(array_name), 'serialized preprocessing words')
                continue
            shape, old_words = npy_words(stored_network.read(array_name))
            new_shape, new_words = npy_words(rebuilt_network.read(array_name))
            check(shape == new_shape and old_words == new_words, 'original/rebuilt parameter words')
            parameter_count += len(old_words) // 8
        full_old = originals[f'replay/{name}/forward_05.f64le']
        full_new = originals[f'replay/{name}/forward_06.f64le']
        check(full_old == full_new and len(full_old) == planned_task['rows'] * 8, 'full-development score words')
        logit_count += len(full_old) // 8
        preprocessing_count += actual_task['author_evaluate']['network']['pre_values']
        for row in actual_task['forwards']:
            raw = originals[row['scores']['path']]
            check(len(raw) == row['scores']['bytes'] == row['rows'] * 8 and digest(raw) == row['scores']['sha256'], 'retained forward score vector')
        for row in actual_task['builds']:
            raw = originals[row['serialization']['path']]
            check(len(raw) == row['serialization']['bytes'] and digest(raw) == row['serialization']['sha256'], 'retained build checkpoint')
    check(parameter_count == 290 and logit_count == 4499 and preprocessing_count == 179, 'complete word accounting')
    check(primary['all_portable_author_checks_passed'] and primary['all_strict_checks_passed'] and audit['all_portable_author_checks_passed'] and audit['all_strict_checks_passed'], 'all aggregate classifications')
    return {'status': 'PASS', 'checks': CHECKS, 'original_count': len(originals),
            'original_bytes': index['original_bytes'], 'parameter_values': parameter_count,
            'full_development_logits': logit_count, 'preprocessing_values': preprocessing_count,
            'journal_records': len(journal), 'missing_external_input_files': missing_inputs,
            'new_author_builds': 0, 'new_model_forwards': 0, 'new_optimizer_calls': 0,
            'external_labels_rechecked': False, 'predictions_recomputed': False}


if __name__ == '__main__':
    print(json.dumps(main(), sort_keys=True))
