"""Exact whitelist assembly only: no Git, native, model or private ZIP loading."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import sys

CONT = Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
DEST = CONT/'four_functional_publication_v1'
PREFIX = 'research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_joint_v1'
ACTUAL = CONT/'execution/four_functional_joint_actual_colab_v1'
ARTIFACT_SHA = 'f8e4c3e70e9aaadf638f3bd33aabcc9673fb029d5bd439cbb76ac4d88ec398e1'
SCIENCE_SHA = '1f5b0bc7635cbaa351f1bd936c489d1938aebf114d2917446dfeb2a68c6fb8c5'


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                git_blob_sha1=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest())


def read(path, expected=None):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 4_194_304:
        raise ValueError('bounded regular source required: '+str(path))
    raw = path.read_bytes()
    if expected is not None and any(identity(raw)[key] != expected[key] for key in ('bytes','sha256')):
        raise ValueError('source identity mismatch: '+str(path))
    return raw


def public_group(member):
    own = 'sources/'+PREFIX+'/'
    if not member.startswith('sources/'):
        return '09_science_evidence', False
    if not member.startswith(own):
        return '08_frozen_dependencies', False
    name = member[len(own):]
    if name in ('four_contract.py','four_registry.py','__init__.py'):
        return '01_contract_registry', True
    if name in ('functional_joint.py','qualification_common.py'):
        return '02_joint_execution', True
    if name in ('qualification_child.py','qualification_negatives.py','qualify_four_joint.py'):
        return '03_children_and_gates', True
    if name == 'qualification_full.py':
        return '04_complete_qualification', True
    if name in ('transport/TRANSPORT_DRIVER.py','transport/BUILD_BUNDLE.py'):
        return '05_transport', True
    if name in ('transport/PUBLIC_ENTRY_TEMPLATE.py','transport/completion_control_supervisor_v1.py'):
        return '06_transport_entry', True
    if name.endswith('.md'):
        return '07_protocols', True
    if name.endswith('.json'):
        return '10_source_metadata', False
    raise ValueError('unclassified current scientific source: '+member)


def main():
    config_path = Path(sys.argv[1]); config_raw = read(config_path)
    config = json.loads(config_raw)
    artifact_raw = read(ACTUAL/'ARTIFACT_REVIEW.json')
    if identity(artifact_raw)['sha256'] != ARTIFACT_SHA:
        raise ValueError('actual archive review identity changed')
    artifact = json.loads(artifact_raw)
    original = json.loads(read(artifact['collect_response']['path']))['result']
    secret_values = {original['receipts'][stage]['key'].encode() for stage in ('allocate','bind','release')}
    secret_values.add(original['provision_key'].encode())
    if not all(len(x) >= 8 for x in secret_values):
        raise ValueError('unexpected provider identifier shape')
    source_data, rows, source_index = {}, [], []

    def add(relative, raw, origin, group, handwritten=False, note=None):
        rel = str(PurePosixPath(PREFIX)/relative)
        if PurePosixPath(relative).is_absolute() or '..' in PurePosixPath(relative).parts or rel in source_data:
            raise ValueError('duplicate/escaping publication path')
        if any(value in raw for value in secret_values):
            raise ValueError('raw provider lease identifier present in selected artifact')
        if Path(relative).suffix.lower() in ('.pt','.npz','.sqlite','.db','.zip','.wav','.png','.jpg','.u8','.s16le','.u32le'):
            raise ValueError('private/media/binary artifact cannot enter publication')
        row = dict(relative_path=rel, source_path=str(DEST/rel), original_path=str(origin),
            **identity(raw), group=group, publication_precondition='absent',
            nonmechanical_lines=len(raw.splitlines()) if handwritten else 0)
        if note:
            row['line_count_note'] = note
        source_data[rel] = raw; rows.append(row)
        return rel

    public = [x for x in artifact['archives'] if x['visibility'] == 'public']
    if len(public) != 1 or len(public[0]['members']) != 75:
        raise ValueError('exact original public archive member count')
    for member, expected in public[0]['members'].items():
        path = ACTUAL/'public_review'/member
        group, hand = public_group(member)
        target = add('actual_colab_v1/'+member, read(path,expected), path, group, hand,
            'Exact historical dependency snapshot; no implementation changes.' if group == '08_frozen_dependencies' else None)
        source_index.append(dict(original_public_member=member, relative_path=target, **expected))
    source_members = [x for x in source_index if x['original_public_member'].startswith('sources/')]
    freeze_name = 'sources/'+PREFIX+'/SOURCE_FREEZE_V1.json'
    frozen = read(ACTUAL/'public_review'/freeze_name)
    if identity(frozen)['sha256'] != SCIENCE_SHA or len(source_members) != 48:
        raise ValueError('frozen scientific/packet identity')
    for repo_path, expected in json.loads(frozen)['files'].items():
        read(ACTUAL/'public_review/sources'/repo_path, expected)
    if len(json.loads(frozen)['files']) != 40:
        raise ValueError('forty scientific paths required once each')
    for item in config['extras']:
        path = Path(item['source'])
        add(item['relative'],read(path,item),path,item['group'],item.get('handwritten',False))
    add('README_ZH.md',read(config['readme']['path'],config['readme']),config['readme']['path'],
        '13_interpretation',True)
    add('publication/BUILD_PUBLICATION.py',read(__file__),__file__,'14_publication_source',True)
    add('publication/BUILD_INPUTS.json',config_raw,config_path,'10_source_metadata')
    index = dict(schema='hepta.four-functional-public-source-index.v1',
        original_public_archive={k:public[0][k] for k in ('bytes','sha256')},
        scientific_sources=40,packet_sources=48,original_public_members=75,
        scientific_sources_copied_once=True,files=source_index,
        alias_notes=config['alias_notes'],private_payload_published=False)
    add('PUBLIC_SOURCE_INDEX.json',canonical(index),'generated source index','10_source_metadata')
    counts, groups = Counter(), Counter()
    for row in rows:
        counts[row['group']] += 1; groups[row['group']] += row['nonmechanical_lines']
    if not all(value < 500 for value in groups.values()):
        raise ValueError('nonmechanical group must be below 500 lines: '+str(dict(groups)))
    manifest = dict(schema='hepta.publication-manifest.v1',
        source_directory=str(DEST),destination_directory='',canonical_research_directory=PREFIX,
        source_freeze_sha256=SCIENCE_SHA,file_count=len(rows),total_bytes=sum(x['bytes'] for x in rows),
        files=sorted(rows,key=lambda x:x['relative_path']),manifest_self_group='10_source_metadata',
        groups=[dict(name=g,file_count=counts[g],nonmechanical_lines=groups[g]) for g in sorted(groups)],
        expected_existing_git_blobs={},publication_preconditions={},private_payload_files=[],
        native_elf_published=False,scientific_reexecution=False,
        raw_provider_lease_values_published=False,original_public_members=75,
        note='Generated evidence and exact frozen dependency copies are mechanical; new code and interpretation counted explicitly.')
    if DEST.exists():
        raise ValueError('fresh publication snapshot directory required')
    DEST.mkdir(mode=0o700)
    for rel, raw in source_data.items():
        path = DEST/rel; path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as handle:
            handle.write(raw)
    manifest_path = DEST/PREFIX/'PUBLICATION_MANIFEST_V1.json'
    manifest_path.write_bytes(canonical(manifest))
    for row in rows:
        read(DEST/row['relative_path'],row)
    receipt = dict(passed=True,manifest=dict(path=str(manifest_path),**identity(manifest_path.read_bytes())),
        file_count=len(rows),source_paths_exact=40,packet_sources_exact=48,original_public_members_exact=75,
        source_bytes_unchanged=True,groups=manifest['groups'],scientific_reexecution=False,
        private_zip_decompressed=False,raw_lease_identifier_scan_passed=True)
    (DEST/'PREPARE_RECEIPT.json').write_bytes(canonical(receipt))
    print(json.dumps(receipt))


if __name__ == '__main__':
    main()
