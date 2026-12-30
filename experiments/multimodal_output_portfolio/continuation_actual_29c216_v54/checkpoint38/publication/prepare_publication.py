"""CP38: exact saved-byte publication metadata; no project imports or H/Git calls."""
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

B = Path('/workspace/library-files/hepta_private_ci_29c21622_work')
O = Path(__file__).resolve().parent
PREFIX = 'experiments/multimodal_output_portfolio/continuation_actual_29c216_v54/checkpoint38/'
PARENT = 'aa3a821447c03d5d844720edb4a460b28e33a03e'
BASE_TREE = '76b0a4f190858b9ce040acf40058bd220155e649'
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



# All code below performs only saved bytes, transport and metadata relations.
import base64
import ast

def object_value(raw):
    v=json.loads(raw)
    if type(v) is dict and 'response' in v:v=v['response']
    if type(v) is dict and v.get('status')=='fulfilled':v=v['value']
    if type(v) is dict and 'content' in v:
        assert v.get('isError') is not True
        txt=[r['text'] for r in v['content'] if r.get('type')=='text'];assert len(txt)==1
        return json.loads(txt[0])
    return v

def actual_receipt_sha(raw):
    v=json.loads(raw)
    for key in ('tool_result','response','result'):
        if type(v) is dict and key in v and type(v[key]) is dict:v=v[key]
    assert v.get('isError') is not True
    if type(v.get('structuredContent')) is dict and 'sha' in v['structuredContent']:return v['structuredContent']['sha']
    if 'sha' in v:return v['sha']
    if 'content' in v:
        for x in v['content']:
            if x.get('type')=='text':
                try:q=json.loads(x['text'])
                except (ValueError,TypeError):continue
                if type(q) is dict and 'sha' in q:return q['sha']
    raise ValueError('No real immutable create-blob SHA')

def register_immutable(rel, roots):
    p=B/rel;v=load(p);rs=next(v[k] for k in ('files','objects','items','entries') if k in v)
    if type(rs) is dict:rs=list(rs.values())
    catalog={}
    for root in roots:
        for q in (B/root).rglob('*'):
            if q.is_file():
                b=read(q);catalog.setdefault(git(b),[]).append((q,b))
    receipts={}
    for q in sorted((p.parent/'immutable_receipts').glob('*.json')):
        b=read(q)
        try:sha=actual_receipt_sha(b)
        except (ValueError,KeyError,TypeError):continue
        receipts.setdefault(sha,[]).append((q,b))
    for row in rs:
        sha=row.get('git_blob_sha',row.get('git_blob_sha1',row.get('git_blob')))
        assert sha in catalog and sha in receipts,(str(p),row)
        q,b=catalog[sha][0];rp,rb=receipts[sha][0]
        assert pin(b)=={k:row[k] for k in ('bytes','sha256')}
        rec={'map':str(p),'file':str(q),'receipt':str(rp),'receipt_pin':pin(rb),'git_blob_sha1':sha,**pin(b)}
        reuse.append(rec);known[sha]=rec

def add(name,p):
    assert name and not name.startswith('/') and '..' not in PurePosixPath(name).parts
    p=Path(p)
    if not p.is_absolute():p=B/p
    raw=read(p);sha=git(raw);target=O/'candidate'/name;write(target,raw)
    try:text=raw.decode('utf-8');lines=len(text.splitlines())
    except UnicodeDecodeError:lines=None
    row={'path':PREFIX+name,'local_path':str(target),**pin(raw),'git_blob_sha1':sha,
         'existing_blob':sha if sha in known else None,'text_lines':lines,'mode':'100644','type':'blob'}
    assert row['path'] not in {r['path'] for r in entries};entries.append(row)
    direct.setdefault(str(p),[]).append(name)
    return name

def register_parent():
    p=B/'root_publication_v54_checkpoint37';commit=load(p/'COMMIT_CREATE.original.json');tree=load(p/'TREE_CREATE.original.json')
    assert commit['structuredContent']['sha']==PARENT and tree['structuredContent']['sha']==BASE_TREE
    pushed=load(p/'PUSH_AND_REF_AFTER.original.json')
    assert pushed['push']['structuredContent']['success'] is True and pushed['commit']==PARENT and pushed['tree']==BASE_TREE and pushed['force'] is False
    old=load(p/'UPLOAD_PLAN.json')
    for r in old['entries']:
        b=read(r['local_path']);assert pin(b)=={k:r[k] for k in ('bytes','sha256')} and git(b)==r['git_blob_sha1']
        known.setdefault(git(b),{'published_cp37_path':r['path'],'git_blob_sha1':git(b),'base_commit':PARENT,**pin(b)})
    for n in ['COMMIT_CREATE.original.json','TREE_CREATE.original.json','PUSH_AND_REF_AFTER.original.json','READBACK_VERIFICATION.json','HANDOFF.json']:
        q=write(O/'parent_checkpoint37'/n,read(p/n));add('publication/parent_checkpoint37/'+n,q)

def frozen_sources():
    hp='repo_audit/exact_joint_law_hia_retained_outer_peer_v1';hd=hp+'_delivery'
    r='runtime_hia/four_modal_allocation_early_bounds_v1';rd=r+'_delivery'
    p='repo_audit/allocation_early_bounds_r1_peer_v1';pd=p+'_delivery'
    c='repo_audit/allocation_early_bounds_colab_v1';cd=c+'_delivery'
    d='runtime_hia/initial_measure_attribution_saved_v1';dd=d+'_delivery'
    for index,roots in [(hd+'/IMMUTABLE_BLOBS.json',[hp,hd]),(rd+'/IMMUTABLE_BLOBS.json',[r,rd]),
                        (pd+'/IMMUTABLE_BLOBS.json',[p,pd]),(cd+'/IMMUTABLE_BLOBS.json',[c,cd]),
                        (dd+'/IMMUTABLE_BLOBS.json',[d,dd])]:register_immutable(index,roots)
    for root in [hp,r+'/math_source',r+'/source_package',p,c+'/source_package',d]:check_manifest(root)
    for src,z in [(hp,hd+'/PEER_ORIGINALS.zip'),(r+'/math_source',rd+'/MATH_SOURCE_ORIGINALS.zip'),
                  (r+'/source_package',rd+'/SOURCE_ORIGINALS.zip'),(p,pd+'/PEER_ORIGINALS.zip'),
                  (c+'/source_package',cd+'/SOURCE_ORIGINALS.zip'),(d,dd+'/SOURCE_ORIGINALS.zip')]:original_source_zip(src,z)
    assert pin(read(r+'/math_source/SOURCE_MANIFEST.json'))['sha256']=='03e8aea347a2ce85eaac45849180f48373c94fcf774e1eebb28165cf770b64fc'
    assert pin(read(r+'/source_package/SOURCE_MANIFEST.json'))['sha256']=='483e94600fe02651f4fe5a730264d8f051ec9786ea2626a2c27a3ce3930a11ec'
    assert pin(read(c+'/source_package/SOURCE_MANIFEST.json'))['sha256']=='e99fde933416dd5e43558cfe0ac0346c328cf406f8831c9d163729d2d04021ab'
    peer=load(hd+'/HANDOFF.json');assert peer['must_fix']==[] and peer['actual_producer'] is None and peer['actual_reader'] is None
    add_originals('hia_retained_peer',hp,['REVIEW_ZH.md','SOURCE_MANIFEST.json','READING_SCOPE.json','METADATA_RESULT.json','READSET.json'])
    add_originals('hia_retained_peer/delivery',hd,['PEER_ORIGINALS.zip','HANDOFF.json','IMMUTABLE_BLOBS.json'])
    complete_group('hia_retained_peer',{'peer':hp,'delivery':hd},[(hd+'/PEER_ORIGINALS.zip','peer','hia_retained_peer/delivery/PEER_ORIGINALS.zip')])
    add_originals('allocation_R1/math',r+'/math_source',['SOURCE_MANIFEST.json','THEORY_ZH.md','RUN_CONTRACT.json','CASES.json'])
    add_originals('allocation_R1/delivery',rd,['MATH_SOURCE_ORIGINALS.zip','SOURCE_ORIGINALS.zip','DELIVERY_ORIGINALS.zip','SOURCE_MANIFEST.json','HANDOFF.json',
        'IMMUTABLE_BLOBS.json','ACTIVE_SOURCE_VIEW.txt','SOURCE_READBACK.json','FINAL_SOURCE_ONLY_VERIFICATION.json',
        'NORMAL_INSTALL_SOURCE.json','NORMAL_PRODUCER.template.json','NORMAL_SAVED.template.json'])
    complete_group('allocation_R1',{'source':r,'delivery':rd},[(rd+'/SOURCE_ORIGINALS.zip','source/source_package','allocation_R1/delivery/SOURCE_ORIGINALS.zip'),
        (rd+'/MATH_SOURCE_ORIGINALS.zip','source/math_source','allocation_R1/delivery/MATH_SOURCE_ORIGINALS.zip'),
        (rd+'/DELIVERY_ORIGINALS.zip','delivery','allocation_R1/delivery/DELIVERY_ORIGINALS.zip')])
    add_originals('allocation_R1_peer',p,['REVIEW_ZH.md','SOURCE_MANIFEST.json','METADATA_RESULT.json','READING_SCOPE.json','READSET.json'])
    add_originals('allocation_R1_peer/delivery',pd,['PEER_ORIGINALS.zip','HANDOFF.json','IMMUTABLE_BLOBS.json'])
    complete_group('allocation_R1_peer',{'peer':p,'delivery':pd},[(pd+'/PEER_ORIGINALS.zip','peer','allocation_R1_peer/delivery/PEER_ORIGINALS.zip')])
    add_originals('allocation_R1_colab',c+'/source_package',['SOURCE_MANIFEST.json','README_ZH.md','RESOURCE_CONTRACT_ZH.md','ROOT_SEQUENCE_ZH.md','COLAB_ENTRY.py','controls/MAKE_PRIVATE.py','saved/READ_COLLECTED.py'])
    add_originals('allocation_R1_colab/delivery',cd,['SOURCE_ORIGINALS.zip','DELIVERY_ORIGINALS.zip','HANDOFF.json','IMMUTABLE_BLOBS.json','ROOT_REVIEW.template.json','ROOT_REVIEW_EVIDENCE_MAP.json',
        'SOURCE_READBACK.json','STATIC_SOURCE_REVIEW.json','NORMAL_INSTALL_SOURCE.json','NORMAL_PRIVATE_METADATA.template.json','NORMAL_PLAN_REQUEST.json','NORMAL_EXECUTE_REQUEST.json',
        'NORMAL_COLLECT_REQUEST.json','NORMAL_READ_SAVED.template.json'])
    complete_group('allocation_R1_colab',{'source':c,'delivery':cd},[(cd+'/SOURCE_ORIGINALS.zip','source/source_package','allocation_R1_colab/delivery/SOURCE_ORIGINALS.zip'),
        (cd+'/DELIVERY_ORIGINALS.zip','delivery','allocation_R1_colab/delivery/DELIVERY_ORIGINALS.zip')])
    blocked=load(d+'/KNOWN_BLOCKERS.json');assert blocked['status']=='BLOCKED_BY_ORIGINAL_F4_SOURCE_AFTER_FAILURE' and blocked['new_actual'] is None
    assert blocked['this_package_accepts_failed_original_as_success'] is False and blocked['whole_failed_archive_downloaded_or_admitted_here'] is False
    add_originals('initial_measure_saved_blocked',d,['README_ZH.md','KNOWN_BLOCKERS.json','ACTUAL_STATE.json','SOURCE_MANIFEST.json','SOURCE_INTERFACE_ZH.md','ROOT_SEQUENCE_ZH.md','RESOURCE_AND_FAILURE_ZH.md'])
    add_originals('initial_measure_saved_blocked/delivery',dd,['SOURCE_ORIGINALS.zip','DELIVERY_ORIGINALS.zip','HANDOFF.json','IMMUTABLE_BLOBS.json','ACTIVE_SOURCE_VIEW.txt','FULL_STATIC_VERIFICATION.json',
        'NORMAL_INSTALL.json','NORMAL_METADATA_DRAFT.template.json','NORMAL_METADATA_FINAL.template.json','NORMAL_SAVED.template.json'])
    complete_group('initial_measure_saved_blocked',{'source':d,'delivery':dd},[(dd+'/SOURCE_ORIGINALS.zip','source','initial_measure_saved_blocked/delivery/SOURCE_ORIGINALS.zip'),
        (dd+'/DELIVERY_ORIGINALS.zip','delivery','initial_measure_saved_blocked/delivery/DELIVERY_ORIGINALS.zip')])
    return {'retained_peer':peer,'diagnostic_blocked':blocked}

def law_actual():
    rel='root_four_modal_law_colab_execution_v1';root=B/rel
    raw=read(root/'ROOT_COMPLETE_ADMISSION.json')
    assert pin(raw)=={'bytes':4205,'sha256':'2d801770d69f2417f28cdbf2c0e04e108f685c1bfd8d1fe5011fd61b210946b2'}
    a=json.loads(raw);assert a['passed'] is True and a['same_unique_owned_runtime_kernel_run_and_release'] is True
    assert a['HIA_execution'] is False and a['full_multimodal_forward_training'] is False and a['global_shared_W_optimum'] is False
    sraw=read(root/'SAVED_RESULT.json');s=json.loads(sraw)
    assert pin(sraw)==a['saved_reader_job']['result'] and s['passed'] is True and s['error'] is None and s['preservation_errors']==[]
    assert s['result']['saved_integer_relations']==a['independent_saved_integer_relations']
    assert s['result']['case_count']==114 and s['result']['sampler_checker_or_reference_calls']==0
    zraw=read(root/'SAVED_READ_ORIGINALS.zip');assert pin(zraw)==a['whole_saved_read_archive']==s['read_originals']
    files=zip_members(zraw,str(root/'SAVED_READ_ORIGINALS.zip'));assert len(files)==54
    idx=json.loads(files['INDEX.json'])['files'];assert set(files)==set(idx)|{'INDEX.json'} and len(idx)==53
    outputs={}
    for n,d in idx.items():
        assert pin(files[n])=={k:d[k] for k in ('bytes','sha256')}
        if '/outputs/artifacts/' in d['path']:outputs[Path(d['path']).name]=files[n]
    assert len(outputs)==9 and {n:pin(v) for n,v in outputs.items()}==a['artifacts']
    for n,b in outputs.items():assert read(root/'collected'/n)==b
    for n in ['CASES_ORIGINAL.zip','PARENT_EVIDENCE.zip']:recursive_zips(outputs[n],str(root/'collected'/n))
    source=B/'runtime_hia/four_modal_law_colab_v1/source_package';source_count=0
    for n,d in idx.items():
        if '/source_package/' in d['path']:
            relative=d['path'].split('/source_package/',1)[1]
            assert files[n]==read(source/relative);source_count+=1
    assert source_count==44
    life=load(root/'ROOT_CLOUD_LIFECYCLE_ADMISSION.json');assert life['passed'] is True and life['provider_state']=='COLLECTED' and life['release_phase']=='released'
    assert life['identity']==a['actual_cloud_identity']==s['result']['actual_identity']
    assert a['producer_original_functional_report']['full_cases']==114 and a['producer_original_functional_report']['exact_assertions']==20301
    cases=zip_members(outputs['CASES_ORIGINAL.zip'],str(root/'collected/CASES_ORIGINAL.zip'))
    stream=[b for n,b in cases.items() if n.endswith('.jsonl')];assert len(stream)==1 and len(stream[0].splitlines())==114
    assert pin(stream[0])==a['independent_saved_integer_relations']['cases']
    for stage in ['PLAN','EXECUTE','COLLECT','SAVED']:
        if stage=='PLAN':sf='PLAN_STATUS.original.json'
        elif stage in ['EXECUTE','COLLECT']:sf=stage+'_STATUS_01.original.json'
        else:sf='SAVED_STATUS.original.json'
        status=object_value(read(root/sf));assert status['exit_code']==0 and status['output_complete'] is True and status['output_durable'] is True
        for streamname in ['stdout','stderr']:
            b=read(root/(stage+'.'+streamname+'.original'))
            assert status['log_bytes'][streamname]=={'seen':len(b),'stored':len(b)} and status['log_truncated'][streamname] is False and status['log_synced'][streamname] is True
    add_originals('law340_actual',rel,['ROOT_COMPLETE_ADMISSION.json','ROOT_ARCHIVE_ADMISSION.json','ROOT_CLOUD_LIFECYCLE_ADMISSION.json','SAVED_RESULT.json',
        'NORMAL_PLAN.actual.json','NORMAL_EXECUTE.actual.json','NORMAL_COLLECT.actual.json','NORMAL_READ_SAVED.actual.json','SAVED_STATUS.original.json',
        'SAVED.stdout.original','SAVED.stderr.original'])
    add_originals('law340_actual/collected',rel+'/collected',['EXECUTION_STATE.json','FUNCTIONAL_RETURN.json','CASE_INDEX.json','hepta-input-attestation.json','hepta-process-resources.json'])
    complete_group('law340_actual',{'execution':rel},split_all=True)
    return {'root_admission':pin(raw),'saved_result':pin(sraw),'complete_archive':pin(zraw),'members':54,'source_members':44,'artifacts':9,
            'case_count':114,'original_assertions':20301,'saved_integer_relations':a['independent_saved_integer_relations'],
            'same_unique_owned_runtime_and_release':True,'new_science_in_publication':0}

def f4_failed():
    rel='root_joint_shared_W_v1_execution';root=B/rel
    meta=load(root/'terminal_transport/META.json');tp=load(root/'ROOT_TERMINAL_FILE_TRANSPORT.json');assert tp['passed'] is True
    transport=[];ranges=0
    for row in meta:
        fs=sorted((root/'terminal_transport').glob(row['label']+'.*.attempt1.original.json'));parts=[];off=0
        for q in fs:
            d=object_value(read(q));b=base64.b64decode(d['data_base64'],validate=True)
            assert d['offset']==off and d['next_offset']==off+len(b) and d['path']==row['path'] and d['version']==row['version'] and d['size']==row['bytes']
            assert hashlib.sha256(b).hexdigest()==d['chunk_sha256'];off+=len(b);assert d['eof']==(off==row['bytes']);parts.append(b);ranges+=1
        b=b''.join(parts);assert pin(b)=={k:row[k] for k in ('bytes','sha256')} and b==read(root/(row['label']+'.retained.original.json'))
        json.loads(b);transport.append({'label':row['label'],'ranges':len(fs),'version':row['version'],**pin(b),'only_transport_verified':True})
    assert ranges==29 and [{k:r[k] for k in ('label','bytes','sha256')} for r in transport]==tp['files']
    terminal=object_value(read(root/'TERMINAL_FILES.original.json'));assert terminal['truncated'] is False
    decoded={}
    for f in terminal['files']:
        b=f['text'].encode();assert f['eof'] is True and len(b)==f['size'] and pin(b)['sha256']==f['sha256']
        n=Path(f['path']).name;decoded[n]=b;objpath=write(O/'f4_original_decoded'/n,b);add('f4_failed/original_decoded/'+n,objpath)
    receipt=json.loads(decoded['RECEIPT.json']);process=json.loads(decoded['PROCESS.json'])
    assert receipt['passed'] is False and receipt['selected_update_count'] is None and receipt['external_adoption'] is False
    assert receipt['source_manifest_sha256']=='f4cb89f7522f49060332c1ef4b922f842409444d7af86f7917549a2a9476a3ca'
    assert receipt['full_independent_saved_reader_actual'] is None and receipt['preservation_errors']==[{'error':"FileNotFoundError(2, 'No such file or directory')",'phase':'source_after'}]
    assert receipt['archive']['bytes']==1448561546 and receipt['archive']['member_count']==208883
    status=object_value(read(root/'status15.original.json'));logs=object_value(read(root/'TERMINAL_READ.original.json'))
    launch=load(root/'SCIENCE_LAUNCH_ORIGINALS.json');start=object_value(enc_local(launch['start']))
    assert status['job_id']==logs['job_id']==start['job']['id']=='1a2c4691552-49c7-1b862' and status['state']=='failed' and status['exit_code']==1
    assert status['output_complete'] is True and status['output_durable'] is True and status['timed_out'] is False
    for name in ('stdout','stderr'):
        s=logs[name];b=bytes.fromhex(s['bytes_hex']);assert s['offset']==0 and s['eof'] is True and s['size']==s['next_offset']==len(b)
        assert status['log_bytes'][name]=={'seen':len(b),'stored':len(b)} and status['log_truncated'][name] is False
        if name=='stdout':assert json.loads(b)==receipt
        else:assert b==b''
        add('f4_failed/original_decoded/'+name+'.original',write(O/'f4_original_decoded'/(name+'.original'),b))
    assert process['passed_before_archive'] is False and process['error']==receipt['error'] and process['preservation_errors']==receipt['preservation_errors']
    add_originals('f4_failed',rel,['ROOT_TERMINAL_FILE_TRANSPORT.json','CURRENT.retained.original.json','candidate00.retained.original.json','candidate01.retained.original.json',
        'TERMINAL_FILES.original.json','TERMINAL_READ.original.json','status15.original.json','SCIENCE_LAUNCH_ORIGINALS.json','NORMAL_PRODUCER_FINAL_REQUEST.json'])
    complete_group('f4_failed',{'execution':rel},split_all=True)
    return {'status':'FAILED','job_id':status['job_id'],'source_manifest_sha256':receipt['source_manifest_sha256'],'receipt':pin(decoded['RECEIPT.json']),
        'source_after_complete':False,'selected_update_count':None,'selection_admitted':False,'whole_independent_reader_success':None,
        'reported_remote_archive':receipt['archive'],'remote_large_archive_locally_downloaded':False,'remote_large_archive_in_Git':False,
        'complete_three_file_transport':transport,'ranges':ranges,'interpretation':'Three complete saved public files, not full graph/ACK/native/source-close admission.'}

def enc_local(v):return (json.dumps(v,ensure_ascii=False,separators=(',',':'))+'\n').encode()

def main():
    register_parent();frozen=frozen_sources();law=law_actual();failed=f4_failed()
    excluded={'root_hia_minimum_actual_v1':'Active and explicitly excluded; no files read or archived',
        'remote_f4_1448561546B_ORIGINALS_zip':'Not locally downloaded or independently wholly read; receipt descriptor only',
        'future_allocation_R1_actual':'Source-only cutoff; no installation/plan/execution results included',
        'future_initial_measure_diagnostic_actual':'BLOCKED predecessor; no future success or mixed endpoint invented'}
    scope={'schema':'hepta.checkpoint38.scope.v1','fixed_parent':PARENT,'base_tree':BASE_TREE,'law340_actual':law,
        'hia_retained_peer':{'source_manifest_sha256':'956b2a4a3452aca6dbc2a812f247709742fd680fd988160b2537058394e93dd9','decision':frozen['retained_peer']['decision'],'actual':None},
        'allocation_R1':{'math_manifest':'03e8aea347a2ce85eaac45849180f48373c94fcf774e1eebb28165cf770b64fc','host_manifest':'483e94600fe02651f4fe5a730264d8f051ec9786ea2626a2c27a3ce3930a11ec','colab_manifest':'e99fde933416dd5e43558cfe0ac0346c328cf406f8831c9d163729d2d04021ab','eight_cases':8,'maximum_new_points':969,'actual':None},
        'initial_measure_saved':{'manifest':'24942bdbfab6a4c69e0ee77814804e4db5e06ad4c2c3ae53c9d7e7c783425f39','status':'SOURCE_ONLY_BLOCKED','actual':None},
        'f4_failed':failed,'excluded':excluded,'preparation':{'local_saved_bytes_metadata_only':True,'H_calls':0,'project_science_or_reader_calls':0,'Git_blob_uploads':0,'Git_refs':0}}
    before=dict(reads)
    for p,d in before.items():assert pin(read(p))=={k:d[k] for k in ('bytes','sha256')}
    for group in coverage:
        for root,names in group['directory_namespaces'].items():assert names==[p.relative_to(root).as_posix() for p in sorted(Path(root).rglob('*')) if p.is_file()]
    for n,v in [('SNAPSHOT_SCOPE.json',scope),('COMPLETE_COVERAGE.json',coverage),('REUSED_BLOB_PROOFS.json',reuse),('FROZEN_MANIFEST_CHECKS.json',manifest_checks),
                ('ZIP_MEMBER_READBACK.json',zip_checks),('EXCLUSIONS.json',excluded),('SAVED_TERMINAL_TRANSPORT_REVIEW.json',failed)]:
        add('publication/'+n,obj(O/n,v))
    report=f'''# CP38：340 实际闭合、R1 新源码与 f4 失败原件\n\n固定基点为 CP37 `{PARENT}`，树 `{BASE_TREE}`。本候选只新增 checkpoint38，不改旧检查点、原冻结源码或分支。发布由根单独审阅和写 ref。\n\n## 已完成的 340 实际\n\n官方 private CPU600 的四模态 law 功能调用实际完成114案、20301项原检查；独立 saved consumer 又核了完整16矩、4×16导数矩、全部边缘/阈值/边界与原负控制保存关系。根的 ROOT_COMPLETE_ADMISSION 为4205B / 2d801770d69f2417f28cdbf2c0e04e108f685c1bfd8d1fe5011fd61b210946b2，明确同一唯一owned runtime、kernel和实际调用，COLLECTED且已释放。\n\n本次准备完整读取2,106,450B / 66b118251cd0fc232e22f70087095b3d54448eee6cd14ce7ecce635ed9aefb0d保存读回档的54成员，并联接44原源码、9原产物及两内层ZIP。没有重跑采样器/原checker/数值测试。该资格仍不是四模态物理前向训练、HIA actual或全共享权重最优。源码及其先前peer已在CP37，CP38完整保存新增actual目录，不用旧225实际代替。\n\n## 条件性源码与未执行内容\n\nHIA retained outer新增独立peer针对956b冻结源，完整九模块、installer、三normal及继承闭包；无必修项的结论仍附精确current authority/originals条件。此处没有收录正在变化的HIA实际目录，没有把peer当作85 public ops或77 scalar actual。\n\nR1数学03e8、host483e及完整peer一并保留。新Colab carrier e99f使用官方600秒profile；原八案、起点、target、更新和969点上限同字。原数学IO不改，逐文件4MiB帽不放宽；完整逻辑ZIP最多48MiB，以16连续原字part运输，共20 artifact、48.5MiB硬帽，超帽须失败保全；收集后原独立checker只调用一次。所有root flags false、actual null。旧333点和CP37的保存上界收紧成功不能替代R1新实验。\n\ninitial_measure_attribution_saved_v1 为24942冻结新Fraction保存诊断，状态SOURCE_ONLY_BLOCKED。它要求原f4全run和独立reader成功，当前失败不能通过其准入；不因保存了CURRENT/候选而填新诊断或归因结果。CP37的初始测度理论仍是原理论，CP38不修改它。\n\n## f4：失败、没有已准入selection\n\n原job `1a2c4691552-49c7-1b862` exit1、完整耐久、非timeout，错误为Complete frozen original legacy source tree；source_after关闭又有FileNotFoundError。receipt passed=false、selected_update_count=null、external_adoption=false。本候选将该失败原receipt/process/prefix、normal/start/status/完整logs与29段运输原封套一并保留。\n\nCURRENT 584198B、candidate00 627546B、candidate01 627369B已逐段核offset/version/chunkSHA/EOF并重组完整SHA；三份原字及完整运输都入候选。原字段仅是失败run中留下的保存数据，不能冒充最终selection、整图训练成功、全ACK/native关系或独立诊断资格。\n\nreceipt报告的远端档为1,448,561,546B、208883成员、SHA29008acfc8b1dacb08c5d32a6e75613a9b111e19437a5f46316333e14cd93cb2。本地没有下载/独立全读这份大档，也不把它写成已入Git；这里只保存其原descriptor与现存小件。没有猜测source_after缺失原因。\n\n## 完整性、运输与阅读范围\n\n每个选中目录都有完整namespace和逐文件pin覆盖。已有source/peer/delivery ZIP逐成员全字节与CRC/EOF核验；其外新增回执或文稿放supplemental ZIP。actual目录用完整ZIP快照，再按CP37方式切成450KiB连续parts；原文和原tool-envelope字节不被重序列化，所有大件可无损还原。目录覆盖与本次语义审阅分开：本次元数据复核覆盖实际准入、状态、receipt、完整传输及各冻结handoff；数学/实现结论及完整语义阅读范围以所附已经冻结的peer为准，不假称又执行或重新证明全部科学关系。\n\nUPLOAD_PLAN给每件独立local/path/bytes/SHA256/Git对象SHA/existing_blob。immutable复用必须同时匹配本地完整正文和原工具返回SHA；本次不调用Git。COMPLETE_COVERAGE.json逐项指向可恢复的原件位置，REASSEMBLE_COMPLETE.py只做普通字节合并和ZIP完整核验。0H、0项目/reader/科学函数、0新Git blob、0refs。\n'''
    rp=write(O/'REPORT_ZH.md',report.encode());add('REPORT_ZH.md',rp)
    add('publication/prepare_publication.py',O/'prepare_publication.py');add('publication/REASSEMBLE_COMPLETE.py',O/'REASSEMBLE_COMPLETE.py')
    verification={'schema':'hepta.checkpoint38.preparation-readback.v1','passed':True,'covered_directories':len(coverage),
       'covered_files':sum(x['physical_files'] for x in coverage),'whole_ZIPs_read':len(zip_checks),'whole_member_count':sum(x['members'] for x in zip_checks.values()),
       'immutable_receipts_verified':len(reuse),'source_manifests_verified':len(manifest_checks),'root340_admission':law['root_admission'],
       'f4_complete_original_ranges':29,'f4_run_failed_preserved':True,'f4_full_large_archive_included':False,'new_science_H_or_Git_calls':0}
    add('publication/READBACK_VERIFICATION.json',obj(O/'READBACK_VERIFICATION.json',verification))
    groups=[]
    for group in ['law340_actual','hia_retained_peer','allocation_R1','allocation_R1_peer','allocation_R1_colab','initial_measure_saved_blocked','f4_failed','publication']:
        chosen=[x for x in entries if x['path'].startswith(PREFIX+group+'/') or (group=='publication' and x['path']==PREFIX+'REPORT_ZH.md')]
        groups.append({'group':group,'files':len(chosen),'new_blobs':sum(x['existing_blob'] is None for x in chosen),'paths':[x['path'] for x in chosen],
           'text_lines':sum(x['text_lines'] or 0 for x in chosen),'files_over_490_text_lines':[x['path'] for x in chosen if (x['text_lines'] or 0)>490]})
    add('publication/STAGE_GROUPS.json',obj(O/'STAGE_GROUPS.json',{'schema':'hepta.checkpoint38.stage-groups.v1','groups':groups,'this_control_file_is_additional':True,'ref_writer':'root only'}))
    plan={'schema':'hepta.checkpoint38.upload-plan.v1','repository':'TrillionniumFoundation/hepta-private-ci',
          'branch':'research/ndu-output-control-20261225-29c216','parent':PARENT,'base_tree':BASE_TREE,'prefix':PREFIX,
          'force_push':False,'root_is_only_ref_writer':True,'entries':entries}
    pp=obj(O/'UPLOAD_PLAN.json',plan)
    for e in entries:
        b=read(e['local_path']);assert pin(b)=={k:e[k] for k in ('bytes','sha256')} and git(b)==e['git_blob_sha1']
    handoff={'schema':'hepta.checkpoint38.preparation-handoff.v1','parent':PARENT,'base_tree':BASE_TREE,'plan':pin(read(pp)),
        'entries':len(entries),'reused_blob_entries':sum(e['existing_blob'] is not None for e in entries),'new_blob_entries':sum(e['existing_blob'] is None for e in entries),
        'published_bytes_if_accepted':sum(e['bytes'] for e in entries),'report':pin(read(rp)),'metadata_readback':verification,
        'actual_science_or_reader_reruns':0,'Git_blob_uploads':0,'ref_writes':0,'root_publication_approval':None,'published_commit':None}
    obj(O/'HANDOFF.json',handoff)
    print(json.dumps(handoff,sort_keys=True))

if __name__=='__main__':main()
