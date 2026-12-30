"""CP37: saved-byte publication preparation only; no project imports or Git writes."""
from pathlib import Path, PurePosixPath
import hashlib
import io
import json
import os
import stat
import struct
import zipfile
from fractions import Fraction
from decimal import Decimal, localcontext

B = Path(__file__).resolve().parents[1]
O = Path(__file__).resolve().parent
PREFIX = 'experiments/multimodal_output_portfolio/continuation_actual_29c216_v54/checkpoint37/'
PARENT = 'b5e96fff3b202f5e9459698c5cf450a70fe1840f'
BASE_TREE = '955c017354e988cb92b2479885122ca4e942a33e'
PART = 450 * 1024
entries = []
known = {}
reuse = []
reads = {}
zip_checks = {}
coverage = []
manifest_checks = []
direct = {}


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def git(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode('ascii') + b'\0' + raw).hexdigest()


def token(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size,
            st.st_mtime_ns, st.st_ctime_ns]


def read(p):
    p = Path(p)
    if not p.is_absolute():
        p = B / p
    before = p.lstat()
    assert stat.S_ISREG(before.st_mode) and not p.is_symlink(), str(p)
    raw = p.read_bytes()
    after = p.lstat()
    assert token(before) == token(after) and len(raw) == after.st_size, str(p)
    old = reads.get(str(p))
    now = {'token': token(after), **pin(raw)}
    assert old is None or old == now, ('local changed during preparation', str(p))
    reads[str(p)] = now
    return raw


def write(p, raw):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        # A metadata-only preparation retry may retain byte-identical outputs.
        # It must never replace a prior body or touch any scientific namespace.
        assert read(p) == raw, ('different prior preparation output', str(p))
        return p
    with p.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    assert p.read_bytes() == raw
    return p


def obj(p, value):
    return write(p, (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode())


def load(p):
    return json.loads(read(p))


def receipt_sha(raw):
    value = json.loads(raw)
    if 'response' in value:
        request = value.get('request_metadata', value.get('request', {}))
        assert request.get('repository_full_name', 'TrillionniumFoundation/hepta-private-ci') == 'TrillionniumFoundation/hepta-private-ci'
        value = value['response']
    assert value.get('isError') is not True
    if 'structuredContent' in value:
        return value['structuredContent']['sha']
    assert 'sha' in value
    return value['sha']


def register_map(rel, fallbacks=(), receipt_names=None):
    p = B / rel
    value = load(p)
    items = next(value[k] for k in ('objects','files','items','entries') if k in value)
    pairs = list(items.items()) if isinstance(items, dict) else [(None, x) for x in items]
    result = []
    for key, row in pairs:
        spelling = row.get('local', row.get('file', row.get('path', row.get('name', key))))
        q = Path(spelling)
        candidates = [q] if q.is_absolute() else [p.parent / q] + [B / f / q for f in fallbacks]
        matches = []
        for candidate in candidates:
            if candidate.is_file():
                raw = read(candidate)
                if ('bytes' not in row or len(raw) == row['bytes']) and ('sha256' not in row or pin(raw)['sha256'] == row['sha256']):
                    matches.append((candidate, raw))
        assert matches, ('unresolved immutable member', str(p), spelling)
        q, raw = matches[0]
        expected = row.get('git_blob', row.get('git_blob_sha', row.get('git_blob_sha1')))
        assert expected == git(raw), (str(q), expected)
        rp = row.get('receipt', row.get('receipt_path'))
        if isinstance(rp, dict):
            desc = rp; rp = p.parent / desc['path']
            assert pin(read(rp)) == {k:desc[k] for k in ('bytes','sha256')}
        elif rp is None:
            assert receipt_names is not None and spelling in receipt_names
            rp = p.parent / receipt_names[spelling]
        else:
            rp = Path(rp)
            if not rp.is_absolute():rp = p.parent / rp
        rr = read(rp)
        assert receipt_sha(rr) == expected, str(rp)
        record = {'map':str(p),'file':str(q),'receipt':str(rp),'receipt_pin':pin(rr),'git_blob_sha1':expected,**pin(raw)}
        reuse.append(record); known[expected] = record
        result.append((row,q))
    return result


def add(name, p):
    assert name and not name.startswith('/') and '..' not in PurePosixPath(name).parts
    p = Path(p)
    if not p.is_absolute():
        p = B / p
    raw = read(p)
    sha1 = git(raw)
    row = {'path': PREFIX + name, 'local_path': str(p), **pin(raw),
           'git_blob_sha1': sha1, 'existing_blob': sha1 if sha1 in known else None}
    assert row['path'] not in {x['path'] for x in entries}, row['path']
    entries.append(row)
    direct.setdefault(str(p), []).append(name)
    return name


def zip_members(raw, context):
    digest = pin(raw)['sha256']
    # A saved archive is read completely; reusing this decoded byte-identical
    # object does not replace physical-file stat/readback checks.
    end = raw.rfind(b'PK\x05\x06')
    assert end >= 0 and end + 22 <= len(raw), context
    eocd = struct.unpack('<4s4H2IH', raw[end:end + 22])
    assert end + 22 + eocd[-1] == len(raw), ('ZIP EOF', context)
    assert eocd[1:3] == (0, 0) and eocd[3] == eocd[4], ('single disk ZIP', context)
    assert eocd[5] + eocd[6] == end, ('complete central directory', context)
    members = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos = z.infolist()
        assert len(infos) == eocd[4], context
        for info in infos:
            n = info.filename
            assert n not in members and not info.is_dir(), (context, n)
            assert not n.startswith('/') and '..' not in PurePosixPath(n).parts and '\\' not in n
            assert info.flag_bits & 1 == 0
            body = z.read(info)  # zipfile verifies CRC while consuming all bytes.
            assert len(body) == info.file_size
            members[n] = body
    result = {'contexts': [], **pin(raw), 'members': len(members),
              'expanded_bytes': sum(map(len, members.values())), 'CRC_EOF_all_member_bytes': True,
              'member_pins': {n: pin(v) for n, v in sorted(members.items())}}
    if digest in zip_checks:
        assert {k: v for k, v in zip_checks[digest].items() if k != 'contexts'} == {k: v for k, v in result.items() if k != 'contexts'}
    else:
        zip_checks[digest] = result
    if context not in zip_checks[digest]['contexts']:
        zip_checks[digest]['contexts'].append(context)
    return members


def recursive_zips(raw, context, depth=0):
    assert depth <= 8
    members = zip_members(raw, context)
    for n, v in members.items():
        if n.endswith('.zip'):
            recursive_zips(v, context + '::' + n, depth + 1)
    return members


def snapshot(roots):
    saved = {}
    namespaces = {}
    for label, directory in roots.items():
        root = B / directory
        assert root.is_dir() and not root.is_symlink()
        paths = sorted(root.rglob('*'))
        assert all(not p.is_symlink() for p in paths), str(root)
        names = [p.relative_to(root).as_posix() for p in paths if p.is_file()]
        namespaces[str(root)] = names
        for name in names:
            p = root / name
            saved[label + '/' + name] = {'path': p, 'raw': read(p)}
        assert names == [p.relative_to(root).as_posix() for p in sorted(root.rglob('*')) if p.is_file()]
    return saved, namespaces


def check_manifest(directory, name='SOURCE_MANIFEST.json', exact=True):
    root = B / directory
    raw = read(root / name)
    j = json.loads(raw)
    rows = j['files']
    rows = {r['path']: r for r in rows} if isinstance(rows, list) else rows
    for path, desc in rows.items():
        assert pin(read(root / path)) == {k: desc[k] for k in ('bytes', 'sha256')}, (str(root), path)
    if exact:
        expected = set(rows) | {name}
        actual = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
        assert expected == actual, (str(root), sorted(actual - expected), sorted(expected - actual))
    manifest_checks.append({'directory': str(root), 'manifest': pin(raw), 'payloads': len(rows),
                            'whole_declared_files_verified': True, 'exact_directory_set_required': exact})


def make_zip(path, members):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for n, raw in sorted(members.items()):
            zi = zipfile.ZipInfo(n, date_time=(1980, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o100444 << 16
            z.writestr(zi, raw, compresslevel=9)
    raw = stream.getvalue()
    p = write(path, raw)
    assert zip_members(raw, str(p)) == members
    return p, raw


def complete_group(group, roots, components=(), split_all=False):
    saved, namespaces = snapshot(roots)
    representations = {}
    for archive, prefix, published in components:
        members = recursive_zips(read(B / archive), str(B / archive))
        for n, body in members.items():
            logical = prefix + '/' + n
            if logical in saved:
                assert saved[logical]['raw'] == body, (group, logical)
                representations[logical] = {'kind': 'archive_member', 'archive_path': PREFIX + published, 'member': n}
    for logical, item in saved.items():
        pubs = direct.get(str(item['path']))
        if pubs:
            representations.setdefault(logical, {'kind': 'published_file', 'path': PREFIX + pubs[0]})
    remaining = {n: v['raw'] for n, v in saved.items() if n not in representations}
    if split_all:
        remaining = {n: v['raw'] for n, v in saved.items()}
        representations.clear()
    if remaining:
        stem = group.upper().replace('/', '_') + ('_COMPLETE_ORIGINALS' if split_all else '_SUPPLEMENTAL_ORIGINALS')
        zp, raw = make_zip(O / (stem + '.zip'), remaining)
        if split_all or len(raw) > PART:
            parts = []
            for i, offset in enumerate(range(0, len(raw), PART)):
                name = stem + '.zip.part' + format(i, '03d')
                body = raw[offset:offset + PART]
                p = write(O / name, body)
                published = add(group + '/complete/' + name, p)
                parts.append({'name': name, 'path': PREFIX + published, 'offset': offset, **pin(body)})
            assert b''.join(read(O / p['name']) for p in parts) == raw
            index = {'schema': 'hepta.complete-archive-split.v1', 'archive': {'name': zp.name, **pin(raw)},
                     'part_bytes_limit': PART, 'parts': parts,
                     'members': {n: pin(v) for n, v in sorted(remaining.items())},
                     'all_part_offsets_contiguous': True, 'complete_EOF': True,
                     'recovery': 'Concatenate all parts in ascending offset order; verify each pin, whole ZIP, CRC and every member pin.'}
            ip = obj(O / (stem + '_INDEX.json'), index)
            published = add(group + '/complete/' + stem + '_INDEX.json', ip)
            for n in remaining:
                representations[n] = {'kind': 'split_archive_member', 'index_path': PREFIX + published, 'member': n}
        else:
            published = add(group + '/' + zp.name, zp)
            for n in remaining:
                representations[n] = {'kind': 'archive_member', 'archive_path': PREFIX + published, 'member': n}
    assert set(representations) == set(saved)
    coverage.append({'group': group, 'roots': {k: str(B / v) for k, v in roots.items()},
                     'physical_files': len(saved), 'physical_bytes': sum(len(x['raw']) for x in saved.values()),
                     'all_selected_original_bytes_represented': True, 'directory_namespaces': namespaces,
                     'files': {n: {'local_path': str(x['path']), **pin(x['raw']),
                                   'representation': representations[n]} for n, x in sorted(saved.items())}})


def original_source_zip(source, archive):
    members = recursive_zips(read(B / archive), archive)
    root = B / source
    names = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
    assert set(members) == names, (source, 'whole frozen source namespace')
    for name, body in members.items():
        assert read(root / name) == body, (source, name)


def add_originals(prefix, root, names):
    for name in names:
        add(prefix + '/' + name, root + '/' + name)


def prepare_frozen_groups():
    reader = 'repo_audit/allocation_gap_tightening_result_reader_v1'
    rd = reader + '_delivery'
    peer = 'repo_audit/allocation_gap_tightening_consumer_peer_v1'
    pd = peer + '_delivery'
    theory = 'root_initial_measure_attribution_bounds_v1'
    tp = 'runtime_hia/initial_measure_attribution_bounds_peer_v1'
    hia = 'ndu_theory/exact_joint_law_hia_retained_outer_v1'
    hd = hia + '_delivery'
    law = 'runtime_hia/four_modal_law_colab_v1/source_package'
    ld = 'runtime_hia/four_modal_law_colab_v1_delivery'
    lp = 'repo_audit/four_modal_law_colab_peer_v1'
    lpd = lp + '_delivery'
    for rel, fallbacks in [
            (rd + '/IMMUTABLE_BLOBS.json', (reader, rd)),
            (pd + '/IMMUTABLE_BLOBS.json', (peer, pd)),
            (hd + '/immutable/INDEX.json', (hd, hia)),
            (ld + '/IMMUTABLE_BLOBS.json', (ld, law)),
            (lpd + '/IMMUTABLE_BLOBS.json', (lp, lpd))]:
        register_map(rel, fallbacks)
    register_map(tp + '/IMMUTABLE_BLOBS.json', (tp,), {
        'REVIEW_ZH.md': 'immutable_receipts/REVIEW_ZH_md.original.json',
        'PEER_ORIGINALS.zip': 'immutable_receipts/PEER_ORIGINALS_zip.original.json',
        'HANDOFF.json': 'immutable_receipts/HANDOFF_json.original.json',
        'FILE_MANIFEST.json': 'immutable_receipts/FILE_MANIFEST_json.original.json'})
    for root in [reader, hia, law, lp]:
        check_manifest(root)
    check_manifest(peer, exact=False)
    check_manifest(tp, 'FILE_MANIFEST.json', exact=False)
    check_manifest(hd, 'DELIVERY_MANIFEST.json', exact=False)
    check_manifest(ld, 'DELIVERY_MANIFEST.json', exact=False)
    tm = load(theory + '/MANIFEST.json')
    assert pin(read(B / theory / 'THEORY_ZH.md')) == tm['theory']
    assert tm['actual_diagnostics'] is None and tm['new_scientific_execution'] is False
    assert read(B / theory / 'THEORY_ZH.md') == read(B / tp / 'originals/author/THEORY_ZH.md')
    assert read(B / theory / 'MANIFEST.json') == read(B / tp / 'originals/author/MANIFEST.json')
    peer_admission_raw = read(B / theory / 'ROOT_PEER_ADMISSION.json')
    assert pin(peer_admission_raw) == {'bytes':815,'sha256':'8631f30e22af71730467512b8d4e3faf2e615137ac8a35237eb20d1a743af01b'}
    peer_admission = json.loads(peer_admission_raw)
    assert peer_admission['passed'] is True and peer_admission['actual_endpoint_diagnostics'] is None
    assert peer_admission['theory'] == tm['theory']
    assert peer_admission['peer'] == pin(read(B / tp / 'REVIEW_ZH.md'))
    manifest_checks.append({'directory': str(B / theory), 'manifest': pin(read(B / theory / 'MANIFEST.json')),
                            'theory_and_peer_original_identical': True, 'payloads': 1})
    for source, archive in [(reader, rd + '/SOURCE_ORIGINALS.zip'),
                            (hia, hd + '/SOURCE_ORIGINALS.zip'),
                            (law, ld + '/SOURCE_ORIGINALS.zip'),
                            (lp, lpd + '/PEER_ORIGINALS.zip')]:
        original_source_zip(source, archive)
    assert pin(read(B / reader / 'SOURCE_MANIFEST.json'))['sha256'] == '01999bad5d39e01c41d8e6a67dca0f4b5d94b8b7dfcf33f40733e587c1abc277'
    assert pin(read(B / hia / 'SOURCE_MANIFEST.json'))['sha256'] == '956b2a4a3452aca6dbc2a812f247709742fd680fd988160b2537058394e93dd9'
    assert pin(read(B / law / 'SOURCE_MANIFEST.json'))['sha256'] == '4b9587a148fd59c9303adeb8b4df519236415ad2f9b0ef605bed9bd08cae5d74'
    add_originals('allocation_result_reader', reader,
                  ['READ_TIGHTEN.py','README_ZH.md','SOURCE_MANIFEST.json','RESOURCE_CONTRACT.json','INPUT.template.json'])
    add_originals('allocation_result_reader/delivery', rd,
                  ['SOURCE_ORIGINALS.zip','HANDOFF.json','COMMAND.txt','IMMUTABLE_BLOBS.json'])
    complete_group('allocation_result_reader', {'source':reader,'delivery':rd},
                   [(rd + '/SOURCE_ORIGINALS.zip','source','allocation_result_reader/delivery/SOURCE_ORIGINALS.zip')])
    add_originals('allocation_consumer_peer', peer,
                  ['REVIEW_ZH.md','SOURCE_MANIFEST.json','METADATA_REVIEW.json','HISTORICAL_FIELD_AUDIT.json'])
    add_originals('allocation_consumer_peer/delivery', pd,
                  ['PEER_ORIGINALS.zip','HANDOFF.json','IMMUTABLE_BLOBS.json'])
    complete_group('allocation_consumer_peer', {'peer':peer,'delivery':pd},
                   [(pd + '/PEER_ORIGINALS.zip','peer','allocation_consumer_peer/delivery/PEER_ORIGINALS.zip')])
    add_originals('initial_measure', theory, ['THEORY_ZH.md','MANIFEST.json','ROOT_PEER_ADMISSION.json'])
    add_originals('initial_measure/peer', tp,
                  ['REVIEW_ZH.md','FILE_MANIFEST.json','CONCLUSION.json','PEER_ORIGINALS.zip','HANDOFF.json','IMMUTABLE_BLOBS.json'])
    complete_group('initial_measure', {'theory':theory,'peer':tp},
                   [(tp + '/PEER_ORIGINALS.zip','peer','initial_measure/peer/PEER_ORIGINALS.zip')])
    add_originals('hia_retained', hd,
                  ['SOURCE_MANIFEST.original.json','SOURCE_ORIGINALS.zip','DELIVERY_ORIGINALS.zip',
                   'HANDOFF.json','ACTIVE_SOURCE_VIEW.txt','AUTHOR_REVIEW_ZH.md',
                   'NORMAL_INSTALL_SOURCE.template.json','NORMAL_PRODUCER.template.json','NORMAL_SAVED.template.json'])
    add('hia_retained/IMMUTABLE_INDEX.json', hd + '/immutable/INDEX.json')
    complete_group('hia_retained', {'source':hia,'delivery':hd},
                   [(hd + '/SOURCE_ORIGINALS.zip','source','hia_retained/SOURCE_ORIGINALS.zip'),
                    (hd + '/DELIVERY_ORIGINALS.zip','delivery','hia_retained/DELIVERY_ORIGINALS.zip')])
    add_originals('law340_colab', ld,
                  ['SOURCE_ORIGINALS.zip','DELIVERY_ORIGINALS.zip','SOURCE_MANIFEST.json','HANDOFF.json',
                   'ACTIVE_SOURCE_VIEW.txt','IMMUTABLE_BLOBS.json','ROOT_SEQUENCE_ZH.md','README_ZH.md',
                   'NORMAL_COLLECT_REQUEST.json','NORMAL_EXECUTE_REQUEST.json','NORMAL_INSTALL_SOURCE.json',
                   'NORMAL_PLAN_REQUEST.json','NORMAL_PRIVATE_METADATA.template.json','NORMAL_READ_SAVED.template.json'])
    post = load(ld + '/IMMUTABLE_BLOBS.json')['post_freeze_metadata']
    assert pin(read(post['path'])) == {k:post[k] for k in ('bytes','sha256')}
    add('law340_colab/POST_FREEZE_METADATA.json', post['path'])
    complete_group('law340_colab', {'source':law,'delivery':ld},
                   [(ld + '/SOURCE_ORIGINALS.zip','source','law340_colab/SOURCE_ORIGINALS.zip'),
                    (ld + '/DELIVERY_ORIGINALS.zip','delivery','law340_colab/DELIVERY_ORIGINALS.zip')])
    add_originals('law340_colab_peer', lp,
                  ['REVIEW_ZH.md','READING_SCOPE.json','SOURCE_MANIFEST.json','METADATA_VERIFICATION.json'])
    add_originals('law340_colab_peer/delivery', lpd,
                  ['PEER_ORIGINALS.zip','HANDOFF.json','IMMUTABLE_BLOBS.json'])
    complete_group('law340_colab_peer', {'peer':lp,'delivery':lpd},
                   [(lpd + '/PEER_ORIGINALS.zip','peer','law340_colab_peer/delivery/PEER_ORIGINALS.zip')])


def actual_metadata():
    actual = 'root_allocation_gap_tightening_execution_v1'
    root = B / actual
    raw = read(root / 'ROOT_COMPLETE_ADMISSION.json')
    assert pin(raw) == {'bytes':7261,'sha256':'03b8b1baceb7bd454609043ae902091c3bc159d9cf451afb2928928e36387d7c'}
    admitted = json.loads(raw)
    assert admitted['passed'] is True
    assert (admitted['original_points'],admitted['old_gap_at_target'],admitted['old_budget_hold'],
            admitted['new_gap_at_target'],admitted['new_budget_hold'],admitted['independent_checks'],
            admitted['independent_arithmetic_rows'],admitted['consumer_checks']) == (333,5,3,8,0,59930,353,62311)
    assert admitted['new_optimization_points_or_gradients'] == 0
    assert admitted['shared_W_global_optimality_claim'] is False
    assert admitted['foundation_model_training_claim'] is False
    assert admitted['normal_exit_and_durable_logs_joined'] is True
    assert admitted['source_close_complete'] is True
    for n,d in admitted['evidence'].items():
        assert pin(read(root / n)) == d, ('root actual evidence',n)
    archive = read(root / 'ORIGINALS.zip')
    assert pin(archive) == admitted['archive']
    members = recursive_zips(archive, str(root / 'ORIGINALS.zip'))
    assert len(members) == 54
    result_raw = read(root / 'SAVED_RESULT.json')
    assert members['RESULT.json'] == result_raw
    result = json.loads(result_raw)
    receipt_raw = read(root / 'SAVED_RECEIPT.json'); receipt = json.loads(receipt_raw)
    assert read(root / 'SCIENCE.stdout.original') == receipt_raw
    assert read(root / 'SCIENCE.stderr.original') == b''
    assert receipt['passed'] is True and receipt['error'] is None and receipt['preservation_errors'] == []
    assert receipt['checks'] == 62311 and receipt['new_points'] == receipt['new_gradients'] == 0
    verifier = load(root / 'verification_once_v1/RESULT.json')
    verification = load(root / 'verification_once_v1/RECEIPT.json')
    assert verification['passed'] is True and verification['error'] is None and verification['preservation_errors'] == []
    assert (verification['checks'],verification['durable_arithmetic_rows']) == (59930,353)
    assert verification['result'] == pin(read(root / 'verification_once_v1/RESULT.json'))
    assert verifier['cases'] == admitted['cases']
    assert verifier['case_count'] == 8 and verifier['whole_actual_members'] == 54
    assert verifier['whole_historical_members'] == [52,48]
    assert verifier['model_or_gradient_calls'] == verifier['new_optimization_points'] == verifier['old_checker_calls'] == verifier['sqrt_searches'] == 0
    arithmetic = read(root / 'verification_once_v1/ARITHMETIC_CHECKS.jsonl')
    assert arithmetic.endswith(b'\n') and len(arithmetic.splitlines()) == 353
    assert pin(arithmetic) == {k:verification['arithmetic_stream'][k] for k in ('bytes','sha256')}
    assert load(root / 'INDEPENDENT_EXEC_FINAL.original.json')['exit_code'] == 0
    facts = []
    with localcontext() as ctx:
        ctx.prec = 35
        for saved, independent in zip(result['cases'],verifier['cases'],strict=True):
            assert saved['case'] == independent['case']
            for k in ('new_gap','new_upper','original_status','unchanged_lower','upper_source'):
                assert saved[k] == independent[k], (saved['case'],k)
            assert saved['status'] == independent['new_status'] == 'REFINED_GAP_AT_TARGET'
            old = saved['original_summary']
            assert old['status'] == saved['original_status']
            assert old['best_alpha'] == saved['unchanged_best_alpha']
            assert old['feasible_value_lower'] == saved['unchanged_lower']
            assert old['target_gap'] == saved['unchanged_target_gap'] == '1/1000'
            # Only exact relations between already-saved endpoint scalars and
            # display conversion; no new bound, derivative or optimizer call.
            assert Fraction(saved['new_upper']) - Fraction(saved['unchanged_lower']) == Fraction(saved['new_gap'])
            assert 0 <= Fraction(saved['new_gap']) <= Fraction(old['global_conditional_gap_upper'])
            assert Fraction(saved['new_gap']) <= Fraction(1,1000)
            row = {k:saved[k] for k in ('case','original_status','status','new_gap','new_upper',
                                       'unchanged_lower','unchanged_best_alpha','unchanged_target_gap','upper_source')}
            row['old_gap'] = old['global_conditional_gap_upper']; row['old_upper'] = old['global_conditional_upper']
            for name in ('old_gap','new_gap','unchanged_lower','new_upper'):
                q = Fraction(row[name]); row[name+'_decimal_display'] = str(Decimal(q.numerator)/Decimal(q.denominator))
            facts.append(row)
    obj(O / 'SAVED_VALUE_FACTS.json', {'schema':'hepta.checkpoint37.saved-value-facts.v1',
        'source': {'path':str(root/'SAVED_RESULT.json'), **pin(result_raw)},
        'independent_result':pin(read(root/'verification_once_v1/RESULT.json')),
        'root_complete_admission':pin(raw),'exact_strings_preserved':True,
        'decimal_display_not_acceptance':True,'cases':facts,'new_science_calls':0})
    add_originals('allocation_tightening', actual,
                  ['ROOT_COMPLETE_ADMISSION.json','SAVED_RESULT.json','SAVED_RECEIPT.json','SAVED_ARCHIVE_REPORT.json',
                   'NORMAL_TIGHTEN.actual.json','SCIENCE.stdout.original','SCIENCE.stderr.original',
                   'INDEPENDENT_INPUT.actual.json','INDEPENDENT_ROOT_REVIEW.json','INDEPENDENT_EXEC_FINAL.original.json'])
    add_originals('allocation_tightening/verification', actual+'/verification_once_v1',
                  ['RESULT.json','RECEIPT.json','ARITHMETIC_CHECKS.jsonl','SOURCE_BEFORE.json','SOURCE_AFTER.json','READSET.json','RESOURCES.json','INPUT.original.json'])
    add('allocation_tightening/SAVED_VALUE_FACTS.json', O/'SAVED_VALUE_FACTS.json')
    complete_group('allocation_tightening', {'execution':actual}, split_all=True)
    return admitted


def main():
    assert load('root_publication_v54_checkpoint36/COMMIT.original.json')['structuredContent']['sha'] == PARENT
    assert load('root_publication_v54_checkpoint36/TREE.original.json')['structuredContent']['sha'] == BASE_TREE
    assert load('root_publication_v54_checkpoint36/PUSH.original.json')['structuredContent']['success'] is True
    prepare_frozen_groups()
    admitted = actual_metadata()
    for rel in ['COMMIT.original.json','TREE.original.json','PUSH.original.json','HANDOFF.json']:
        p = O/'parent_checkpoint36'/rel
        write(p,read(B/'root_publication_v54_checkpoint36'/rel))
        add('publication/parent_checkpoint36/'+rel,p)
    before = dict(reads)
    for path, old in before.items():
        assert pin(read(path)) == {k:old[k] for k in ('bytes','sha256')}
    for group in coverage:
        for directory,names in group['directory_namespaces'].items():
            assert names == [p.relative_to(directory).as_posix() for p in sorted(Path(directory).rglob('*')) if p.is_file()]
    scope = {'schema':'hepta.checkpoint37.scope.v1','fixed_parent':PARENT,'fixed_parent_tree':BASE_TREE,
        'allocation_tightening':{'actual':True,'original_points':333,'old_target_met':5,'old_HOLD':3,
            'new_target_met':8,'new_HOLD':0,'original_target':'1/1000','consumer_checks':62311,
            'independent_checks':59930,'independent_arithmetic_rows':353,'new_optimization_points':0,
            'scope':'eight fixed conditional allocation models; original points, lower values and labels preserved'},
        'initial_measure':{'mathematical_theory':True,'independent_peer':True,'new_actual_diagnostics':None},
        'hia_retained':{'frozen_source':True,'actual':None,'actual_directory_included':False,'target_scalar_calls_planned':77},
        'law340_colab':{'frozen_source':True,'independent_peer':True,'actual_in_this_snapshot':None,'actual_directory_included':False},
        'full_W_global_optimum_claim':False,'new_hard_codec_gain_claim':False,'foundation_training_completed':False,
        'preparation':{'new_science_or_project_calls':0,'H_calls':0,'Git_ref_writes':0,'blob_uploads':0,'saved_bytes_and_metadata_only':True}}
    for name,value in [('SNAPSHOT_SCOPE.json',scope),('COMPLETE_COVERAGE.json',coverage),
                      ('REUSED_BLOB_PROOFS.json',reuse),('FROZEN_MANIFEST_CHECKS.json',manifest_checks),
                      ('ZIP_MEMBER_READBACK.json',zip_checks)]:
        add('publication/'+name,obj(O/name,value))
    for name in ['RESULTS_ZH.md','REASSEMBLE_COMPLETE.py','prepare_publication.py']:
        add(name if name=='RESULTS_ZH.md' else 'publication/'+name,O/name)
    for p in sorted((O/'local_preparation_attempts').glob('*.json')):
        add('publication/local_preparation_attempts/'+p.name,p)
    labels = ['allocation_tightening','allocation_result_reader','allocation_consumer_peer',
              'initial_measure','hia_retained','law340_colab','law340_colab_peer','publication']
    groups=[]
    for i,label in enumerate(labels,1):
        selected=[x for x in entries if x['path'].startswith(PREFIX+label+'/') or (label=='publication' and x['path']==PREFIX+'RESULTS_ZH.md')]
        groups.append({'stage':i,'group':label,'entries':len(selected),'new_blob_entries':sum(x['existing_blob'] is None for x in selected),
                       'bytes':sum(x['bytes'] for x in selected),'paths':[x['path'] for x in selected]})
    add('publication/STAGE_GROUPS.json',obj(O/'STAGE_GROUPS.json',{'schema':'hepta.checkpoint37.stage-groups.v1',
        'purpose':'Upload plan only. Root alone creates trees/commits and may update a ref after actual review.',
        'groups':groups,'no_group_implies_a_new_scientific_execution':True}))
    checks={'schema':'hepta.checkpoint37.preparation-readback.v1','passed':True,
        'scope':'Complete selected saved bytes, manifests, immutable receipts, ZIP CRC/EOF and preserved scalar relations only.',
        'complete_directory_groups':len(coverage),'covered_physical_files':sum(x['physical_files'] for x in coverage),
        'distinct_ZIPs_read':len(zip_checks),'source_manifest_checks':len(manifest_checks),
        'immutable_original_rows_verified':len(reuse),'distinct_existing_blobs':len(known),
        'whole_source_and_namespace_revisit':True,'old_labels_and_points_preserved':True,
        'whole_verification_stream_included':True,'root_actual_admission_pin':pin(read(B/'root_allocation_gap_tightening_execution_v1/ROOT_COMPLETE_ADMISSION.json')),
        'new_scientific_results_computed':False,'project_or_checker_calls':0,'H_calls':0,'ref_writes':0}
    add('publication/READBACK_VERIFICATION.json',obj(O/'READBACK_VERIFICATION.json',checks))
    plan={'schema':'hepta.checkpoint37.upload-plan.v1','repository':'TrillionniumFoundation/hepta-private-ci',
        'branch':'research/ndu-output-control-20261225-29c216','parent':PARENT,'base_tree':BASE_TREE,'prefix':PREFIX,
        'root_is_only_ref_writer':True,'force_push':False,'entries':entries}
    obj(O/'UPLOAD_PLAN.json',plan)
    summary={'schema':'hepta.checkpoint37.preparation-handoff.v1','entries':len(entries),
        'new_blob_entries':sum(x['existing_blob'] is None for x in entries),'reused_blob_entries':sum(x['existing_blob'] is not None for x in entries),
        'total_published_bytes':sum(x['bytes'] for x in entries),'plan':pin(read(O/'UPLOAD_PLAN.json')),
        'RESULTS_ZH':pin(read(O/'RESULTS_ZH.md')),'scope':scope,'metadata_checks':checks,
        'root_publication_approval':None,'publication_commit':None,'published_ref':None}
    obj(O/'HANDOFF.json',summary)
    fd=os.open(O,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    print(json.dumps({k:v for k,v in summary.items() if k not in ('scope','metadata_checks')},ensure_ascii=False))


if __name__ == '__main__':
    main()

