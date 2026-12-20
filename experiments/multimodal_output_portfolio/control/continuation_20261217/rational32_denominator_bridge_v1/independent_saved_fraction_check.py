"""Independent saved-data arithmetic only; no imported archive code or model calls."""
import hashlib
import io
import json
import lzma
import math
import os
import stat
import zipfile
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).parent
ARCHIVE = ROOT.parent / 'originals_59_failed_prefix.zip.xz'
CHECKS = []


def check(name, condition):
    CHECKS.append({'name': name, 'passed': bool(condition)})
    if not condition:
        raise AssertionError(name)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def gitsha(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode('ascii') + b'\0' + raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False) + '\n').encode('utf-8')


def rat(value):
    check('rational_pair_shape', isinstance(value, list) and len(value) == 2 and all(isinstance(x, str) for x in value))
    n, d = map(int, value)
    check('positive_rational_denominator', d > 0)
    return Fraction(n, d)


def pair(value):
    return [str(value.numerator), str(value.denominator)]


def lcm_of(values):
    return math.lcm(*(v.denominator for v in values))


def mark(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def main():
    identities = json.loads((ROOT / 'input_identities.json').read_bytes())
    inputs = {}
    for name, expected in identities.items():
        raw = (ROOT / name).read_bytes()
        check('input_identity:' + name, len(raw) == expected['bytes'] and sha(raw) == expected['sha256'] and gitsha(raw) == expected['git_blob'])
        if name.endswith('.json'):
            inputs[name] = json.loads(raw)
    authors = inputs['data.json']
    floor = inputs['floor.json']
    quality = inputs['quality.json']
    decision = inputs['decision.json']
    fd = os.open(ARCHIVE, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as handle:
        before = os.fstat(handle.fileno())
        check('archive_regular_single_link', stat.S_ISREG(before.st_mode) and before.st_nlink == 1)
        packed = handle.read(3961185)
        after = os.fstat(handle.fileno())
    check('archive_stable', mark(before) == mark(after))
    check('archive_bytes_sha', len(packed) == 3961184 and sha(packed) == '27a5632dddea320ed38e48bc64d1fa57162f48482e750319930e97e25a82b130')
    decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=64 << 20)
    raw_zip = decoder.decompress(packed, max_length=23360176)
    check('single_xz_stream_no_tail', decoder.eof and not decoder.unused_data)
    check('raw_zip_bytes_sha', len(raw_zip) == 23360175 and sha(raw_zip) == 'ea21a3415ab3f1cc78d07f63101a8b8bb55ff1d90848827b5dfaca737b10dc67')
    trees = {}
    sources = []
    with zipfile.ZipFile(io.BytesIO(raw_zip)) as archive:
        infos = archive.infolist()
        check('unique_59_members', len(infos) == len({i.filename for i in infos}) == 59)
        check('zip_all_crc', archive.testzip() is None)
        manifest_raw = archive.read('ARTIFACT_MANIFEST.json')
        check('manifest_identity', len(manifest_raw) == 7950 and gitsha(manifest_raw) == '517e156e99424ebc154893fcdf105968db73d5c2')
        manifest = json.loads(manifest_raw)
        check('failure_preserved', manifest['complete'] is False and manifest['manifest_excludes_itself'] is True)
        entries = {r['name']: r for r in manifest['files']}
        check('manifest_exact_namespace', set(entries) | {'ARTIFACT_MANIFEST.json'} == {i.filename for i in infos} and len(entries) == 58)
        check('original_total_bytes', sum(i.file_size for i in infos) == 23352245)
        for info in infos:
            if info.filename == 'ARTIFACT_MANIFEST.json':
                continue
            raw = archive.read(info)
            row = entries[info.filename]
            check('member_identity:' + info.filename, len(raw) == row['bytes'] and sha(raw) == row['sha256'])
        for variant in ('train_baseline', 'train_candidate'):
            for c in range(8):
                name = f'{variant}/tree_{c:02d}.json'
                raw = archive.read(name)
                tree = json.loads(raw)
                trees[variant, c] = tree
                sources.append({'member': name, 'bytes': len(raw), 'sha256': sha(raw), 'git_blob': gitsha(raw)})
                a = next(r for r in authors['sources'] if r['member'] == name)
                check('author_tree_pin:' + name, a['bytes'] == len(raw) and a['sha256'] == sha(raw))
                if variant == 'train_baseline':
                    copied = json.loads(raw)
                    copied['payload_storage']['bundle']['name'] = f'candidate_train/tree_{c:02d}.payloads.bin'
                    prior = canonical(copied)
                    expected = floor['rows'][c]['tree_identity']
                    check('prior_Q3_full_record_identity:' + str(c), len(prior) == expected['bytes'] and sha(prior) == expected['sha256'])
    root_results = []
    rounding = []
    denominator_rows = []
    all_values = {}
    alias_registrations = 0
    root_hashes = {}
    for variant in ('train_baseline', 'train_candidate'):
        roots = []
        for c in range(8):
            t = trees[variant, c]
            vid = floor['rows'][c]['video_id']
            check('context_identity', vid == t['video_id'])
            leaves, nodes, branches = t['leaves'], t['policy_nodes'], t['first_branches']
            check('tree_shape', len(leaves) == 73 and len(nodes) == 9 and len(branches) == 8 and len(t['payloads']) == 76 and t['integer_total'] == 1024)
            check('positive_leaf_law', all(type(x['count']) is int and x['count'] > 0 for x in leaves) and sum(x['count'] for x in leaves) == 1024)
            check('policy_menus', all(n['legal_actions'] == list(range(5)) and all(type(p) is int and p > 0 for p in n['integer_counts']) and sum(n['integer_counts']) == 16 for n in nodes))
            check('public_root_match', t['initial_public_sha256'] == nodes[0]['public_history_sha256'])
            roots.append(nodes[0]['public_history_sha256'])
            root_counts = nodes[0]['integer_counts']
            check('root_STOP_law', leaves[0]['path'] == ['STOP'] and leaves[0]['count'] == root_counts[4] * 64)
            branch_indices = []
            for j, branch in enumerate(branches):
                first, innovation = divmod(j, 2)[0], (-1, 1)[j % 2]
                counts = nodes[j + 1]['integer_counts']
                check('branch_node_identity', branch['first_action'] == first and branch['public_key'] == nodes[j + 1]['public_history_sha256'] and branch['legal_actions'] == list(range(5)))
                ids = [branch['stop_leaf']] + [i for two in branch['refine_leaves'] for i in two]
                check('branch_partition', len(ids) == len(set(ids)) == 9 and len(branch['refine_leaves']) == 4)
                stop = leaves[branch['stop_leaf']]
                check('h1_STOP_law', stop['path'] == [first, innovation, 'STOP'] and stop['count'] == 2 * root_counts[first] * counts[4])
                for second, indices in enumerate(branch['refine_leaves']):
                    check('chance_pair_shape', len(indices) == 2)
                    for s, idx in zip((-1, 1), indices):
                        check('h2_path_law', leaves[idx]['path'] == [first, innovation, second, s] and leaves[idx]['count'] == root_counts[first] * counts[second])
                check('branch_mass', sum(leaves[i]['count'] for i in ids) == 32 * root_counts[first])
                branch_indices.append(ids)
            check('all_leaves_partition', sorted([0] + [i for ids in branch_indices for i in ids]) == list(range(73)))
            for mode in range(4):
                kappa = rat(floor['rows'][c]['policy_law_quality_floor'][mode])
                terminal = [rat(t['payloads'][leaf['payload_ids'][mode]]['quality']) for leaf in leaves]
                check('quality_domain', all(0 <= q <= 1 for q in terminal) and 0 <= kappa <= 1)
                root_mean = sum((leaf['count'] * v for leaf, v in zip(leaves, terminal)), Fraction()) / 1024
                suffix = []
                h1_actions = []
                alias = {}
                for j, (branch, ids) in enumerate(zip(branches, branch_indices)):
                    # Independent conditional expectation from saved leaf masses.
                    mass = sum(leaves[i]['count'] for i in ids)
                    value = sum((leaves[i]['count'] * terminal[i] for i in ids), Fraction()) / mass
                    actions = [sum((terminal[i] for i in pair_ids), Fraction()) / 2 for pair_ids in branch['refine_leaves']] + [terminal[branch['stop_leaf']]]
                    check('h1_tower', value == sum((p * v for p, v in zip(nodes[j + 1]['integer_counts'], actions)), Fraction()) / 16)
                    suffix.append(value)
                    h1_actions.extend(actions)
                    key = branch['public_key']
                    check('public_successor_alias_consistency', key not in alias or alias[key] == value)
                    alias[key] = value
                    alias_registrations += 1
                root_actions = [(suffix[2 * a] + suffix[2 * a + 1]) / 2 for a in range(4)] + [terminal[0]]
                check('root_tower', root_mean == sum((p * v for p, v in zip(root_counts, root_actions)), Fraction()) / 16)
                values = terminal + [root_mean] + suffix + root_actions + h1_actions
                check('127_saved_values', len(values) == 127)
                signed = [v - kappa for v in values] + [Fraction(), (root_mean - kappa) / 8]
                all_values[variant, c, mode] = (values + [kappa], signed, terminal + [kappa])
                qctx = quality['baseline' if variant == 'train_baseline' else 'candidate']['contexts'][c]
                check('saved_quality_root_equal', qctx['video_id'] == vid and root_mean == rat(qctx['policy_weighted_quality'][mode]))
                root_row = {'kappa': pair(kappa), 'modality': mode, 'root_quality': pair(root_mean), 'slack': pair(root_mean - kappa), 'variant': variant, 'video_id': vid}
                root_results.append(root_row)
                check('author_root_equal', root_row == authors['root_means'][(0 if variant == 'train_baseline' else 32) + 4 * c + mode])
                if variant == 'train_candidate':
                    row = decision['conditional32_floor']['rows'][4 * c + mode]
                    check('recovery_original_floor_row', row['video_id'] == vid and row['modality'] == mode and rat(row['floor']) == kappa and rat(row['candidate']) == root_mean and rat(row['difference']) == root_mean - kappa and row['passed'] == (root_mean >= kappa))
                exact_signed = [v - kappa for v in terminal]
                rounded = [Fraction((v.numerator * (1 << 32)) // v.denominator, 1 << 32) for v in exact_signed]
                rounded_root = sum((leaf['count'] * v for leaf, v in zip(leaves, rounded)), Fraction()) / 1024
                rounding_row = {'changed_terminal_occurrences': sum(x != y for x, y in zip(exact_signed, rounded)), 'exact_signed_root': pair(root_mean - kappa), 'exact_tie_rejected_after_terminal_floor': root_mean == kappa and rounded_root < 0, 'floor_Q32_signed_terminal_mean': pair(rounded_root), 'modality': mode, 'variant': variant, 'video_id': vid}
                rounding.append(rounding_row)
                check('author_downward_counterexample_equal', rounding_row == authors['rounding_countercheck']['rows'][(0 if variant == 'train_baseline' else 32) + 4 * c + mode])
        root_hashes[variant] = len(set(roots))
        check('eight_distinct_roots', len(set(roots)) == 8)
    for c in range(8):
        for mode in range(4):
            old, new = all_values['train_baseline', c, mode], all_values['train_candidate', c, mode]
            direct = lcm_of(old[0] + new[0])
            signed = lcm_of(old[1] + new[1])
            terminal_base = lcm_of(old[2] + new[2])
            kappa = rat(floor['rows'][c]['policy_law_quality_floor'][mode])
            row = {'extra_uniform_root_sufficient_D': str(terminal_base * 8192), 'fixed_H2_all_D16_catalog_sufficient_D': str(terminal_base * 1024), 'kappa': pair(kappa), 'kappa_Q32_exact': (kappa * (1 << 32)).denominator == 1, 'largest_bit_length': max(direct, signed, terminal_base * 8192).bit_length(), 'modality': mode, 'saved_direct_min_D': str(direct), 'saved_signed_min_D': str(signed), 'terminal_and_kappa_min_D': str(terminal_base), 'video_id': floor['rows'][c]['video_id']}
            denominator_rows.append(row)
            check('author_all_denominator_row_equal', row == authors['rows'][4 * c + mode])
            check('denominator_cap', max(direct, signed, terminal_base * 8192) <= 1 << 96)
    fields = ('saved_direct_min_D', 'saved_signed_min_D', 'terminal_and_kappa_min_D', 'fixed_H2_all_D16_catalog_sufficient_D', 'extra_uniform_root_sufficient_D')
    aggregates = {}
    for key in fields:
        values = [int(r[key]) for r in denominator_rows]
        total = math.lcm(*values)
        aggregates[key] = {'D': str(total), 'bits': total.bit_length(), 'maxRowBits': max(values).bit_length()}
        check('author_aggregate_equal:' + key, aggregates[key] == authors['denominator_aggregates'][key])
    check('alias_registration_count', alias_registrations == 512 == authors['alias_checks'])
    check('Q32_exact_floor_count', sum(r['kappa_Q32_exact'] for r in denominator_rows) == 8 == authors['Q32_exact_kappa_rows'])
    rejection_counts = {v: sum(r['exact_tie_rejected_after_terminal_floor'] for r in rounding if r['variant'] == v) for v in ('train_baseline', 'train_candidate')}
    check('old24_current16_rounding_rejections', rejection_counts == {'train_baseline': 24, 'train_candidate': 16})
    current = root_results[32:]
    check('current_24ties_8positive', sum(rat(r['slack']) == 0 for r in current) == 24 and sum(rat(r['slack']) > 0 for r in current) == 8)
    D, S, IMAX = 1 << 96, 1 << 16, (1 << 127) - 1
    E = S * D
    N = E - S * (-D)
    check('max_domain_exact_arithmetic', E == 1 << 112 and N == 1 << 113 and max(E, N) < IMAX)
    check('fixed_D_not_average_closed', Fraction(0 + 1, 2).denominator != 1)
    result = {'schema': 'hepta.rational32.independent-saved-fraction-peer.v1', 'passed': True, 'scope': 'Exact saved rational/count/path/identity recomputation; no media scoring, model, actor, solver, exp/log, AST, H, CI, or ref operations.', 'checks': len(CHECKS), 'inputs': identities, 'archive': {'xz_sha256': sha(packed), 'zip_sha256': sha(raw_zip), 'all_members': 59, 'original_failed_complete': False}, 'sources': sources, 'denominator_aggregates': aggregates, 'rows': denominator_rows, 'root_means': root_results, 'rounding_counterexamples': rounding, 'rounding_rejection_counts': rejection_counts, 'distinct_public_roots': root_hashes, 'alias_scalar_registrations': alias_registrations, 'integer_domain_boundary': {'S': str(S), 'D_max': str(D), 'max_term_or_prefix_absolute': str(E), 'max_margin_numerator_absolute': str(N), 'i128_max': str(IMAX)}, 'mathematical_limits': ['No enumeration of all D16 policies: B*1024 or B*8192 is sufficient only for the stated fixed finite catalogs and genuine conditional kernels.', 'Hashes and saved rational quality are bindings, not proof of terminal truth or public measurability.', 'The original failed job remains failed; COMMIT is the distinct completed recovery decision.', 'No Rust implementation or production owner permission is certified.']}
    (ROOT / 'independent_report.json').write_bytes(canonical(result))


try:
    main()
finally:
    (ROOT / 'independent_checks.json').write_bytes(canonical({'checks': CHECKS, 'passed': bool(CHECKS) and all(x['passed'] for x in CHECKS)}))
print(json.dumps({'passed': True, 'checks': len(CHECKS)}, separators=(',', ':')))
