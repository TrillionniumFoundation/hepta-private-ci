"""CP36: saved-byte publication preparation only; no project imports or Git writes."""
from pathlib import Path, PurePosixPath
import hashlib
import io
import json
import os
import stat
import struct
import zipfile

B = Path(__file__).resolve().parents[1]
O = Path(__file__).resolve().parent
PREFIX = 'experiments/multimodal_output_portfolio/continuation_actual_29c216_v54/checkpoint36/'
PARENT = '29709b557add46ddf1f53e50ede5eb11bd340134'
BASE_TREE = 'b8edfd5b09990a99410969eb035eeedcbbaeffb1'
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
    if set(value) == {'request_metadata', 'response'}:
        assert value['request_metadata']['repository_full_name'] == 'TrillionniumFoundation/hepta-private-ci'
        value = value['response']
    assert value.get('isError') is not True
    return value['structuredContent']['sha']


def register_map(rel, fallbacks=()):
    p = B / rel
    value = load(p)
    items = value.get('files', value.get('items'))
    pairs = list(items.items()) if isinstance(items, dict) else [(None, x) for x in items]
    result = []
    for key, row in pairs:
        spelling = row.get('local', row.get('file', row.get('path', row.get('name', key))))
        q = Path(spelling)
        candidates = [q] if q.is_absolute() else [p.parent / q] + [B / f / q for f in fallbacks]
        # Some delivery maps name a source-owned manifest. Resolve only an exact
        # candidate with the recorded content, never by basename search.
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
        rp = Path(row['receipt'])
        if not rp.is_absolute():
            rp = p.parent / rp
        rr = read(rp)
        assert receipt_sha(rr) == expected, str(rp)
        record = {'map': str(p), 'file': str(q), 'receipt': str(rp),
                  'receipt_pin': pin(rr), 'git_blob_sha1': expected, **pin(raw)}
        reuse.append(record)
        known[expected] = record
        result.append((row, q))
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
        stem = 'ALLOCATION_COMPLETE_ORIGINALS' if split_all else group.upper().replace('/', '_') + '_SUPPLEMENTAL_ORIGINALS'
        zp, raw = make_zip(O / (stem + '.zip'), remaining)
        if split_all:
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
            ip = obj(O / 'ALLOCATION_COMPLETE_INDEX.json', index)
            published = add(group + '/complete/ALLOCATION_COMPLETE_INDEX.json', ip)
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


def main():
    main_root = 'repo_audit/current_main_integration_delta_v1'
    main_rows = register_map(main_root + '/delivery/IMMUTABLE_BLOBS.json', (main_root,))
    control_rows = register_map(main_root + '/delivery/CONTROL_IMMUTABLE_BLOBS.json')
    assert len(main_rows) == 15 and len(control_rows) == 3
    allocation_source = 'ndu_theory/four_modal_allocation_host_v1'
    allocation_delivery = allocation_source + '_delivery'
    register_map(allocation_delivery + '/immutable/INDEX.json', (allocation_delivery, allocation_source))
    law_source = 'ndu_theory/four_modal_law_host_v1'
    law_delivery = law_source + '_delivery'
    register_map(law_delivery + '/immutable/INDEX.json', (law_delivery, law_source))
    dp = 'ndu_theory/dynamic_allocation_bridge_peer_v1'
    dd = dp + '_delivery'
    register_map(dd + '/immutable/INDEX.json', (dd, dp))
    hp = 'ndu_theory/exact_joint_law_hia_minimum_peer_v1'
    hd = hp + '_delivery'
    register_map(hd + '/immutable/INDEX.json', (hd, hp))
    hia_source = 'runtime_hia/exact_joint_law_hia_v1/source_package'
    hia_delivery = 'runtime_hia/exact_joint_law_hia_v1_delivery'
    hia_rows = register_map(hia_delivery + '/IMMUTABLE_BLOBS.json')
    gap_peer = 'runtime_hia/allocation_gap_tightening_peer_v1'
    register_map(gap_peer + '/IMMUTABLE_BLOBS.json')
    gap_source = 'runtime_hia/allocation_gap_tightening_consumer_v1/source_package'
    gap_delivery = 'runtime_hia/allocation_gap_tightening_consumer_v1_delivery'
    gap_rows = register_map(gap_delivery + '/IMMUTABLE_BLOBS.json')
    speech_source = 'repo_audit/speech_initial_terminal_signal_v1'
    speech_delivery = speech_source + '_delivery'
    speech_rows = register_map(speech_delivery + '/IMMUTABLE_BLOBS.json')

    for root in [allocation_source, law_source, hia_source, hp, gap_source, speech_source]:
        check_manifest(root)
    check_manifest(dp)
    check_manifest(gap_peer, 'FILE_MANIFEST.json', exact=False)
    check_manifest('root_dynamic_allocation_bridge_v1', 'MANIFEST.json')
    for source, archive in [
            (allocation_source, allocation_delivery + '/SOURCE_ORIGINALS.zip'),
            (law_source, law_delivery + '/SOURCE_ORIGINALS.zip'),
            (hia_source, hia_delivery + '/SOURCE_ORIGINALS.zip'),
            (gap_source, gap_delivery + '/SOURCE_ORIGINALS.zip'),
            (speech_source, speech_delivery + '/SOURCE_ORIGINALS.zip'),
            (dp, dd + '/PEER_ORIGINALS.zip'),
            (hp, hd + '/PEER_ORIGINALS.zip')]:
        original = recursive_zips(read(B / archive), str(B / archive))
        root = B / source
        names = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
        assert set(original) == names, (source, 'whole source ZIP member set')
        for name, body in original.items():
            assert read(root / name) == body, (source, name)

    # The fifteen actual existing blobs include two lossless pieces of the
    # complete 16 MB audit ZIP. The whole ZIP itself was not uploaded.
    for row, p in main_rows:
        add('main_integration/' + row['path'], p)
    for row, p in control_rows:
        add('main_integration/delivery/' + row['path'], p)
    add('main_integration/delivery/CONTROL_IMMUTABLE_BLOBS.json', main_root + '/delivery/CONTROL_IMMUTABLE_BLOBS.json')
    mdir = B / main_root / 'delivery'
    transport = load(mdir / 'TRANSPORT_PLAN.json')
    whole = read(mdir / 'COMPLETE_AUDIT_EVIDENCE.zip')
    parts = [read(mdir / ('COMPLETE_AUDIT_EVIDENCE.zip.part' + format(i, '02d'))) for i in range(2)]
    assert b''.join(parts) == whole
    assert pin(whole) == {'bytes': 16325667, 'sha256': '37ea2b172e17585e8271669f446049e4142b4b9bb14cc8a26ce5c7b488bd55a3'}
    assert len(recursive_zips(whole, 'main_integration/COMPLETE_AUDIT_EVIDENCE.zip')) == 646
    receipts, _ = snapshot({'immutable_receipts': main_root + '/delivery/immutable_receipts'})
    rz, _ = make_zip(O / 'MAIN_IMMUTABLE_RECEIPTS.zip', {n: x['raw'] for n, x in receipts.items()})
    add('main_integration/delivery/MAIN_IMMUTABLE_RECEIPTS.zip', rz)

    actual = 'root_four_modal_allocation_host_execution_v1'
    admission = load(B / actual / 'ROOT_COMPLETE_ADMISSION.json')
    assert admission['passed'] is True
    assert (admission['case_count'], admission['original_target_pass_count'], admission['original_HOLD_count'],
            admission['records'], admission['updates'], admission['independent_saved_checks']) == (8, 5, 3, 333, 324, 40147)
    assert admission['all_cases_at_target'] is False and admission['new_solver_points_by_saved_reader'] == 0
    for name, desc in [('ORIGINALS.zip', admission['producer_archive']), ('SAVED_ORIGINALS.zip', admission['saved_archive'])]:
        raw = read(B / actual / name)
        assert pin(raw) == desc
        recursive_zips(raw, str(B / actual / name))
    for name, path in [('ROOT_COMPLETE_ADMISSION.json', actual + '/ROOT_COMPLETE_ADMISSION.json'),
                       ('PRODUCER_RECEIPT.original.json', actual + '/actual/RECEIPT.json'),
                       ('SAVED_RECEIPT.original.json', actual + '/saved_actual/RECEIPT.json'),
                       ('SOURCE_MANIFEST.json', allocation_source + '/SOURCE_MANIFEST.json'),
                       ('HANDOFF.json', allocation_delivery + '/HANDOFF.json')]:
        add('allocation/' + name, path)
    complete_group('allocation', {'source': allocation_source, 'delivery': allocation_delivery, 'execution': actual}, split_all=True)

    dynamic = 'root_dynamic_allocation_bridge_v1'
    for name in ['THEORY_ZH.md', 'PRIOR_ART_AND_MEASURABILITY_ADDENDUM_ZH.md', 'CONTINUUM_ERROR_SCALING_ADDENDUM_ZH.md', 'MANIFEST.json']:
        add('dynamic_allocation/' + name, dynamic + '/' + name)
    for name in ['PEER_REVIEW_ZH.md', 'SOURCE_MANIFEST.json']:
        add('dynamic_allocation/peer/' + name, dp + '/' + name)
    for name in ['PEER_ORIGINALS.zip', 'HANDOFF.json']:
        add('dynamic_allocation/peer/' + name, dd + '/' + name)
    complete_group('dynamic_allocation', {'theory': dynamic, 'peer': dp, 'peer_delivery': dd},
                   [(dd + '/PEER_ORIGINALS.zip', 'peer', 'dynamic_allocation/peer/PEER_ORIGINALS.zip')])

    add('gap_tightening/THEORY_ZH.md', 'root_allocation_gap_tightening_v1/THEORY_ZH.md')
    for name in ['REVIEW_ZH.md', 'PEER_ORIGINALS.zip', 'HANDOFF.json']:
        add('gap_tightening/peer/' + name, gap_peer + '/' + name)
    complete_group('gap_tightening/peer', {'peer': gap_peer},
                   [(gap_peer + '/PEER_ORIGINALS.zip', 'peer', 'gap_tightening/peer/PEER_ORIGINALS.zip')])
    for row, p in gap_rows:
        add('gap_tightening/consumer_source/' + p.name, p)
    for name in ['README_ZH.md', 'RESOURCE_CONTRACT.json', 'INPUT.template.json']:
        add('gap_tightening/consumer_source/' + name, gap_delivery + '/' + name)
    complete_group('gap_tightening/consumer_source', {'source': gap_source, 'delivery': gap_delivery},
                   [(gap_delivery + '/SOURCE_ORIGINALS.zip', 'source', 'gap_tightening/consumer_source/SOURCE_ORIGINALS.zip')])

    for name in ['SOURCE_ORIGINALS.zip', 'DELIVERY_ORIGINALS.zip', 'HANDOFF.json']:
        add('law340/' + name, law_delivery + '/' + name)
    for name in ['SOURCE_MANIFEST.json', 'README_ZH.md', 'SAVED_MOMENT_PROOF_ZH.md']:
        add('law340/' + name, law_source + '/' + name)
    complete_group('law340', {'source': law_source, 'delivery': law_delivery},
                   [(law_delivery + '/SOURCE_ORIGINALS.zip', 'source', 'law340/SOURCE_ORIGINALS.zip'),
                    (law_delivery + '/DELIVERY_ORIGINALS.zip', 'delivery', 'law340/DELIVERY_ORIGINALS.zip')])

    for row, p in hia_rows:
        add('hia_minimum/' + p.name, p)
    complete_group('hia_minimum', {'source': hia_source, 'delivery': hia_delivery},
                   [(hia_delivery + '/SOURCE_ORIGINALS.zip', 'source', 'hia_minimum/SOURCE_ORIGINALS.zip')])
    for name in ['REVIEW_ZH.md', 'SOURCE_MANIFEST.json', 'PEER_ORIGINALS.zip', 'HANDOFF.json']:
        add('hia_minimum/peer/' + name, hd + '/' + name)
    complete_group('hia_minimum/peer', {'peer': hp, 'delivery': hd},
                   [(hd + '/PEER_ORIGINALS.zip', 'peer', 'hia_minimum/peer/PEER_ORIGINALS.zip')])

    for row, p in speech_rows:
        name = p.relative_to(B / speech_source).as_posix() if p.is_relative_to(B / speech_source) else 'delivery/' + p.relative_to(B / speech_delivery).as_posix()
        add('speech/' + name, p)
    # Always retain the uncompressed source manifest for a direct closure check.
    if PREFIX + 'speech/SOURCE_MANIFEST.json' not in {x['path'] for x in entries}:
        add('speech/SOURCE_MANIFEST.json', speech_source + '/SOURCE_MANIFEST.json')
    if PREFIX + 'speech/delivery/SOURCE_ORIGINALS.zip' not in {x['path'] for x in entries}:
        add('speech/delivery/SOURCE_ORIGINALS.zip', speech_delivery + '/SOURCE_ORIGINALS.zip')
    complete_group('speech', {'source': speech_source, 'delivery': speech_delivery},
                   [(speech_delivery + '/SOURCE_ORIGINALS.zip', 'source', 'speech/delivery/SOURCE_ORIGINALS.zip')])
    weak = {}
    for p in sorted((B / speech_source / 'originals').rglob('*QUALIFICATION.json')):
        if p.name.startswith('speech.'):
            weak[p.relative_to(B / speech_source).as_posix()] = pin(read(p))
    assert len(weak) == 3
    weak_index = obj(O / 'SPEECH_WEAK_ORIGINALS.json', {
        'schema': 'hepta.checkpoint36.speech-original-weak-index.v1',
        'source_archive': PREFIX + 'speech/delivery/SOURCE_ORIGINALS.zip',
        'members': weak, 'old_scientific_passed': False, 'original_weak_terminal_checks': 8,
        'new_scalar_actual': None, 'new_model_actual': None,
        'meaning': 'Complete original bodies are included. Publication does not revise any old gate.'})
    add('speech/WEAK_ORIGINALS.json', weak_index)

    # Verify original selected-file bytes again after all archive construction.
    before = dict(reads)
    for p, old in before.items():
        raw = read(p)
        assert pin(raw) == {k: old[k] for k in ('bytes', 'sha256')}
    for group in coverage:
        for directory, names in group['directory_namespaces'].items():
            root = Path(directory)
            assert names == [p.relative_to(root).as_posix() for p in sorted(root.rglob('*')) if p.is_file()]
    hia_roots = [B / hia_source, B / hia_delivery, B / hp, B / hd, O]
    for row in entries:
        if row['path'].startswith(PREFIX + 'hia_minimum/'):
            assert any(Path(row['local_path']).is_relative_to(root) for root in hia_roots)
    scope = {'schema': 'hepta.checkpoint36.scope.v1', 'fixed_parent': PARENT, 'fixed_parent_tree': BASE_TREE,
             'main_audit_cutoff': '2b59076f64d65e5068fddbbae5590b07c517368f',
             'full_repository_body_semantic_approval': False,
             'allocation': {'actual': True, 'target_met': 5, 'HOLD': 3, 'saved_points': 333, 'saved_checks': 40147},
             'gap_tightening': {'math_peer': True, 'consumer_source': True, 'consumer_actual': None, 'consumer_peer': 'pending separate root-assigned review'},
             'law340': {'frozen_source': True, 'science_actual_in_this_snapshot': None},
             'hia_minimum': {'frozen_minimum_kernels': 4, 'actual_directory_included': False, 'native_actual_in_this_snapshot': None},
             'speech': {'original_weak_terminal_checks': 8, 'original_scientific_passed': False,
                        'saved_metadata_checks': 299, 'saved_endpoint_bindings': 16, 'new_scalar_actual': None, 'new_model_actual': None},
             'preparation': {'project_or_science_calls': 0, 'H_calls': 0, 'Git_ref_writes': 0,
                             'new_blob_uploads_by_this_script': 0, 'only_saved_bytes_and_metadata': True}}
    for name, value in [('SNAPSHOT_SCOPE.json', scope), ('COMPLETE_COVERAGE.json', coverage),
                        ('REUSED_BLOB_PROOFS.json', reuse), ('FROZEN_MANIFEST_CHECKS.json', manifest_checks),
                        ('ZIP_MEMBER_READBACK.json', zip_checks)]:
        add('publication/' + name, obj(O / name, value))
    for name in ['RESULTS_ZH.md', 'REASSEMBLE_COMPLETE.py', 'prepare_publication.py']:
        add(name if name == 'RESULTS_ZH.md' else 'publication/' + name, O / name)
    for p in sorted((O / 'local_preparation_attempts').glob('*.json')):
        add('publication/local_preparation_attempts/' + p.name, p)
    groups = []
    labels = ['main_integration', 'allocation', 'dynamic_allocation', 'gap_tightening', 'law340', 'hia_minimum', 'speech', 'publication']
    for number, label in enumerate(labels, 1):
        selected = [x for x in entries if x['path'].startswith(PREFIX + label + '/') or (label == 'publication' and x['path'] == PREFIX + 'RESULTS_ZH.md')]
        groups.append({'stage': number, 'group': label, 'entries': len(selected),
                       'new_blob_entries': sum(x['existing_blob'] is None for x in selected),
                       'paths': [x['path'] for x in selected], 'bytes': sum(x['bytes'] for x in selected)})
    add('publication/STAGE_GROUPS.json', obj(O / 'STAGE_GROUPS.json', {
        'schema': 'hepta.checkpoint36.stage-groups.v1', 'purpose': 'Upload/grouping suggestion only; root alone creates Git trees/commits and performs a non-forced lease update.',
        'no_group_implies_a_new_scientific_execution': True, 'groups': groups}))
    checks = {'schema': 'hepta.checkpoint36.preparation-readback.v1', 'passed': True,
              'scope': 'Full saved-byte, source-manifest, immutable-receipt, ZIP/member and complete namespace checks only.',
              'immutable_original_rows_verified': len(reuse), 'distinct_existing_blobs': len(known),
              'source_manifests_checked': len(manifest_checks), 'complete_directory_groups': len(coverage),
              'covered_physical_files': sum(g['physical_files'] for g in coverage),
              'distinct_ZIP_originals_and_bundles_checked': len(zip_checks),
              'source_and_input_revisit_passed': True, 'complete_namespace_revisit_passed': True,
              'main_original_two_part_reassembly_passed': True,
              'allocation_original_target_and_HOLD_labels_unchanged': True,
              'speech_old_weak_failures_retained': True, 'new_science_or_checker_calls': 0,
              'H_calls': 0, 'ref_writes': 0, 'new_actual_results_computed': False}
    add('publication/READBACK_VERIFICATION.json', obj(O / 'READBACK_VERIFICATION.json', checks))
    plan = {'schema': 'hepta.checkpoint36.upload-plan.v1', 'repository': 'TrillionniumFoundation/hepta-private-ci',
            'branch': 'research/ndu-output-control-20261225-29c216', 'parent': PARENT, 'base_tree': BASE_TREE,
            'prefix': PREFIX, 'root_is_only_ref_writer': True, 'force_push': False,
            'entries': entries}
    obj(O / 'UPLOAD_PLAN.json', plan)
    summary = {'entries': len(entries), 'new_blob_entries': sum(x['existing_blob'] is None for x in entries),
               'reused_blob_entries': sum(x['existing_blob'] is not None for x in entries),
               'total_published_bytes': sum(x['bytes'] for x in entries), 'plan': pin(read(O / 'UPLOAD_PLAN.json')),
               'RESULTS_ZH': pin(read(O / 'RESULTS_ZH.md')), 'allocation_complete_index': pin(read(O / 'ALLOCATION_COMPLETE_INDEX.json')),
               'scope': scope, 'metadata_checks': checks}
    obj(O / 'HANDOFF.json', summary)
    fd = os.open(O, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    print(json.dumps({k: v for k, v in summary.items() if k not in ('scope', 'metadata_checks')}, ensure_ascii=False))


if __name__ == '__main__':
    main()
