"""Whole host artifacts and source joins only; independent numerical checker is a separate original."""
from pathlib import Path
import zipfile


def verify(bodies, rows, report, receipt, source_snapshot, source_zip, check, H):
    expected = set(H.MATH_CAPS) | {'ROOT_REVIEW.original.json', 'SOURCE_ORIGINALS.zip',
        'SOURCE_MANIFEST.original.json', 'SOURCE_BEFORE.json', 'SOURCE_AFTER.json',
        'RESOURCE_BEFORE.json', 'RESOURCE_AFTER.json', 'PROCESS.json', 'STATE.json',
        'stdout.original', 'stderr.original', 'FILE_INDEX.json'}
    H.need(set(bodies) == expected and len(bodies) == 21, 'All and only successful original host members')
    index = H.parse(bodies['FILE_INDEX.json'])
    H.need(type(index) is dict and set(index) == {'schema', 'files', 'nonrefundable_reserved_bytes_before_index',
        'all_reserved_names_before_index'} and index['schema'] == H.PROFILE + '.file-index'
        and set(index['files']) == expected - {'FILE_INDEX.json'}
        and index['all_reserved_names_before_index'] == sorted(expected-{'FILE_INDEX.json'}),
        'Full exact host FILE_INDEX and original reservation namespace')
    total = 0
    for name, item in index['files'].items():
        H.need(type(item) is dict and set(item) == {'bytes', 'sha256', 'token', 'write_completed', 'reserved_bytes'}
            and item['write_completed'] is True and type(item['reserved_bytes']) is int
            and item['reserved_bytes'] == item['bytes'] and H.pin(bodies[name]) == {k:item[k] for k in ('bytes','sha256')}
            and type(item['token']) is list and len(item['token']) == 9
            and all(type(x) is int for x in item['token']) and item['token'][6] == len(bodies[name]),
            'Every complete original full pin/token/reservation joins its exact member')
        total += len(bodies[name])
    H.need(total == index['nonrefundable_reserved_bytes_before_index'] and total+len(bodies['FILE_INDEX.json']) <= 7 << 20,
           'Complete raw body and FILE_INDEX charge')
    for name, cap in H.MATH_CAPS.items():
        H.need(len(bodies[name]) <= cap, 'Exact original math role cap')
    H.need(sum(len(bodies[n]) for n in H.PRODUCER_CAPS) <= 2 << 20
        and sum(len(bodies[n]) for n in H.MATH_CAPS) <= 5 << 19, 'All full mathematical originals retained')
    before = H.parse(bodies['SOURCE_BEFORE.json']); after = H.parse(bodies['SOURCE_AFTER.json'])
    H.need(H.encode(before) == H.encode(after) and before['schema'] == H.PROFILE + '.source-snapshot'
        and before['manifest'] == source_snapshot['manifest'] and before['source_root'] == str(H.SOURCE),
        'Complete actual source before/after equality and exact source identity')
    H.need(bodies['SOURCE_ORIGINALS.zip'] == source_zip
        and H.pin(bodies['SOURCE_MANIFEST.original.json']) == source_snapshot['manifest'],
        'Exact full source archive/manifest in this host original archive')
    files, _ = H.zip_members(source_zip, check, zipfile.ZIP_DEFLATED, 4 << 20, 128)
    H.need(set(files) == set(before['files']) == set(source_snapshot['files']), 'All complete saved source originals')
    for name, raw in files.items():
        H.need(H.pin(raw) == {k:before['files'][name][k] for k in ('bytes','sha256')}
            == {k:source_snapshot['files'][name][k] for k in ('bytes','sha256')}, 'Each complete source payload join')
    H.root_review(bodies['ROOT_REVIEW.original.json'], source_snapshot['manifest'], H.pin(source_zip))
    process = H.parse(bodies['PROCESS.json']); state = H.parse(bodies['STATE.json'])
    exact_state = {'functional_attempts':1, 'producer_returned':True, 'independent_attempts':1,
        'independent_returned':True, 'returned':True, 'case_records':26, 'model_or_native_calls':0,
        'cloud_calls':0, 'old_HOLD_reclassified':False}
    H.need(H.encode(state) == H.encode(exact_state) == H.encode(process['state']) == H.encode(receipt['state'])
        and process['schema'] == H.PROFILE + '.process' and process['kind'] == 'functional'
        and process['provider'] == 'heptaruntime-host' and process['host'] == 'rog'
        and process['primary_error'] is None and process['preservation_errors_so_far'] == []
        and process['source_after_verified'] is True
        and process['source_archive_before'] == process['source_archive_after'],
        'Exactly one original producer/check pair and complete source close')
    original_source = process['source_archive_before']
    H.need(type(original_source) is dict and set(original_source) == {'path','bytes','sha256','token','members'}
        and original_source['path'] == str(H.ROOT/'SOURCE_ORIGINALS.zip')
        and H.pin(source_zip) == {k:original_source[k] for k in ('bytes','sha256')}
        and type(original_source['members']) is int and original_source['members'] == len(files)
        and type(original_source['token']) is list and len(original_source['token']) == 9
        and all(type(x) is int for x in original_source['token'])
        and original_source['token'][6] == len(source_zip), 'Process source-archive descriptor joins full exact source bytes')
    before_r, after_r = (H.parse(bodies[n]) for n in ('RESOURCE_BEFORE.json','RESOURCE_AFTER.json'))
    limits = {'CPU':[90,120], 'AS':[256<<20,256<<20], 'FSIZE':[8<<20,8<<20], 'NOFILE':[64,64], 'CORE':[0,0]}
    for r in (before_r, after_r):
        H.need(r['schema'] == H.PROFILE + '.local-resources' and r['provider'] == 'heptaruntime-host'
            and r['host'] == 'rog' and H.encode(r['actual_rlimits']) == H.encode(limits)
            and type(r['pid']) is int and r['pid'] > 0 and r['pid'] == process['pid']
            and type(r['ppid']) is int and r['ppid'] > 0 and r['ppid'] == process['ppid']
            and type(r['affinity']) is list and len(r['affinity']) == 1 and type(r['affinity'][0]) is int
            and type(r['nice']) is int and r['nice'] >= 15 and r['cwd'] == str(H.ROOT)
            and r['cloud_attestation_claimed'] is False and r['work_close_absolute'] == [120,60,180],
            'Actual local resources/source process without a fabricated cloud attestation')
    H.need(before_r['task_root_identity'] == after_r['task_root_identity']
        and before_r['affinity'] == after_r['affinity'] and before_r['free_disk_required'] == 64 << 20
        and before_r['free_inodes_required'] == 1024, 'Same local output namespace and exact initial storage gate')
    H.check_free(before_r)
    module_map = {'hc_common':'source/hc_common.py','cb_producer':'source/cb_producer.py',
        'cb_fixture':'source/cb_fixture.py','codec_bounds':'source/codec_bounds.py',
        'cbr_main':'saved/cbr_main.py','cbr_atoms':'saved/cbr_atoms.py'}
    H.need(set(process['loaded_originals']) == set(module_map), 'All actually required task modules with original origins')
    for name, rel in module_map.items():
        row = process['loaded_originals'][name]
        H.need(row['path'] == str(H.SOURCE/rel) and H.pin(files[rel]) == {k:row[k] for k in ('bytes','sha256')}
            and row['token'] == before['files'][rel]['token'], 'Imported byte origin matches the whole source snapshot')
    H.need(bodies['stdout.original'] == bodies['stderr.original'] == b'', 'No unretained arithmetic output')
    H.need(report['schema'] == H.PROFILE + '.archive-report' and H.encode(report['members']) == H.encode(rows)
        and report['all_crc_eof_sha_verified'] is True and report['raw_reserved_bytes'] == total+len(bodies['FILE_INDEX.json'])
        and report['raw_cap'] == 7 << 20 and report['archive_cap'] == 8 << 20
        and report['zip_high_water_bytes'] == receipt['archive']['bytes'], 'Whole independent archive report/member/index join')
    return {'passed':True, 'members':len(rows), 'raw_bytes':total+len(bodies['FILE_INDEX.json']),
        'source_files':len(files), 'source_manifest':source_snapshot['manifest'],
        'producer_pid':process['pid'], 'root_review':H.pin(bodies['ROOT_REVIEW.original.json']),
        'old_HOLD_reclassified':False}
