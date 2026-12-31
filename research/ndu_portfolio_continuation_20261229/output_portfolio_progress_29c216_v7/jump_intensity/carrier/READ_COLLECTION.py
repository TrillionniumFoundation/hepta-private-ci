"""Metadata-only whole collection reader; no optimizer, Fraction, or square root."""
import argparse
import io
from pathlib import Path
import zipfile
from ng_io import TASK, need, same, read, parse, pin, META, PART, relative
from ng_archive import PARTS, ZIP_CAP


def verify(directory, state_sha, source_sha):
    state_raw, _ = read(directory / 'STATE.json', META)
    need(pin(state_raw)['sha256'] == state_sha, 'EXTERNAL_STATE_PIN')
    state = parse(state_raw)
    need(state['schema'] == 'ng.finite-state.v1' and state['task'] == TASK and state['passed'] is True
         and state['source_manifest_sha256'] == source_sha and state['root_actual_admission'] is None,
         'COMPLETE_OWNER_STATE')
    manifest_raw, _ = read(directory / 'ORIGINALS.manifest.json', META)
    need(same(pin(manifest_raw), state['archive']), 'MANIFEST_PIN')
    m = parse(manifest_raw)
    need(type(m) is dict and set(m) == {'schema', 'complete', 'single_disk_zip', 'part_bytes', 'part_count',
         'logical_cap', 'logical', 'parts', 'members', 'error', 'third_complete_zip_file_created', 'root_actual_admission'}
         and m['schema'] == 'ng.archive-parts.v1' and m['complete'] is True
         and m['single_disk_zip'] is True and m['third_complete_zip_file_created'] is False
         and m['error'] is None and m['root_actual_admission'] is None
         and same([m['part_bytes'], m['part_count'], m['logical_cap']], [PART, PARTS, ZIP_CAP])
         and type(m['parts']) is list and len(m['parts']) == PARTS
         and type(m['logical']) is dict and set(m['logical']) == {'bytes', 'sha256'}
         and type(m['logical']['bytes']) is int and 0 < m['logical']['bytes'] <= ZIP_CAP,
         'COMPLETE_SEGMENTED_ARCHIVE')
    blocks = []
    for i, row in enumerate(m['parts']):
        need(type(row) is dict and set(row) == {'index', 'name', 'offset', 'pin', 'token'}
             and type(row['index']) is int and row['index'] == i and row['name'] == 'ORIGINALS.part%02d' % i
             and type(row['offset']) is int and row['offset'] == i * PART, 'FIXED_CONTIGUOUS_PARTS')
        block, _ = read(directory / row['name'], PART)
        need(same(pin(block), row['pin']) and len(block) == min(PART, max(0, m['logical']['bytes'] - i*PART)),
             'FULL_PART_BYTES_INCLUDING_EMPTY_TAILS')
        blocks.append(block)
    whole = b''.join(blocks)
    need(same(pin(whole), m['logical']) and whole[-22:-18] == b'PK\x05\x06'
         and whole[-2:] == b'\0\0', 'WHOLE_SHA_EOCD_EOF')
    need(type(m['members']) is dict and len(m['members']) <= 256, 'MEMBER_COUNT')
    saved = {}
    with zipfile.ZipFile(io.BytesIO(whole)) as z:
        infos = z.infolist()
        need([i.filename for i in infos] == sorted(m['members']) and not z.comment, 'ALL_AND_ONLY_MEMBERS')
        for info in infos:
            relative(info.filename)
            need(info.compress_type == zipfile.ZIP_STORED and not info.is_dir() and not info.flag_bits & 1,
                 'ORDINARY_STORED_MEMBER')
            body = z.read(info)
            need(same(pin(body), m['members'][info.filename]['pin']), 'FULL_MEMBER_CRC_SHA_EOF')
            saved[info.filename] = body
    need(sum(map(len, saved.values())) <= 40 << 20, 'RAW_BYTE_TOTAL')
    mf = parse(saved['source/SOURCE_MANIFEST.json'])
    need(pin(saved['source/SOURCE_MANIFEST.json'])['sha256'] == source_sha
         and all(same(pin(saved['source/' + n]), p) for n, p in mf['files'].items()), 'ALL_FROZEN_SOURCE_IN_ARCHIVE')
    for mode in ('producer', 'reader'):
        prefix = mode + '/'
        index_raw, receipt_raw = saved[prefix + 'FILE_INDEX.json'], saved[prefix + 'RECEIPT.json']
        index, receipt = parse(index_raw), parse(receipt_raw)
        actual = {n[len(prefix):] for n in saved if n.startswith(prefix)}
        need(set(index['files']) | {'FILE_INDEX.json', 'RECEIPT.json'} == actual
             and receipt['task'] == TASK and receipt['mode'] == mode
             and receipt['passed'] is True and same(receipt['index'], pin(index_raw))
             and receipt['source_manifest_sha256'] == source_sha, 'WHOLE_ROLE_NAMESPACE_RECEIPT')
        need(all(same(pin(saved[prefix + n]), r['pin']) for n, r in index['files'].items()), 'ROLE_ALL_PINS')
        need(saved['logs/' + mode + '.stdout'] == receipt_raw and saved['logs/' + mode + '.stderr'] == b'',
             'COMPLETE_STDOUT_RECEIPT_EMPTY_STDERR')
        need(same(receipt['result'], pin(saved[prefix + 'RESULT.json']))
             and same(receipt['process'], pin(saved[prefix + 'PROCESS.json'])), 'ROLE_RESULT_PROCESS_JOINS')
    return {'collection_complete': True, 'members': len(saved), 'raw_bytes': sum(map(len, saved.values())),
            'logical_zip': pin(whole), 'state': pin(state_raw), 'source_manifest_sha256': source_sha,
            'new_mathematical_calls': 0, 'captured_remote_tokens_not_local_inode_claims': True,
            'external_local_or_provider_lifecycle_still_required': True, 'root_actual_admission': None}


if __name__ == '__main__':
    import json
    p = argparse.ArgumentParser()
    p.add_argument('--directory', required=True)
    p.add_argument('--state-sha', required=True)
    p.add_argument('--source-sha', required=True)
    a = p.parse_args()
    print(json.dumps(verify(Path(a.directory), a.state_sha, a.source_sha), sort_keys=True))
