"""Exact consumed originals in the published compact recovery, not lost wire."""
import base64
import hashlib
from q13_io import parse, pin, require, same
from q13_metadata import Archive, MF, MAP_PIN, RECEIPT_PIN, COMPACT_PIN, pins
from role_join import mapping_index, ROLES

GIT_BLOB = '558dffb9738a027adf7de752e245ad62f6d03ce9'


def admit_compact(audit, item):
    archive_raw = audit.original(item['archive'], 'metadata/COMPACT_RECOVERY.original.zip')
    receipt_raw = audit.original(item['receipt'], 'metadata/COMPLETE_ACTUAL.RECEIPT.original.json')
    require(pin(archive_raw) == COMPACT_PIN and pin(receipt_raw) == RECEIPT_PIN,
            'fixed published compact and exact original receipt')
    require(hashlib.sha1(b'blob ' + str(len(archive_raw)).encode('ascii') + b'\0' + archive_raw).hexdigest()
            == GIT_BLOB, 'published compact Git content identity')
    receipt = parse(receipt_raw)
    require(receipt['passed'] is True and receipt['extraction_passed'] is True and
            receipt['error'] is None and receipt['late_errors'] == [] and receipt['retry'] is False and
            receipt['source_manifest_sha256'] == MF, 'original metadata receipt scope')
    original_pins = pins(receipt['preservation']['members'])
    require(len(original_pins) == 2464, 'original receipt complete inventory cardinality')
    archive = Archive(archive_raw, 144)
    try:
        require(archive.total == 12069960, 'complete compact expanded bytes')
        delivery = archive.obj('DELIVERY_INDEX.json')
        delivery_pins = pins(delivery['members'])
        require(delivery['member_count'] == len(delivery_pins) == 143 and
                delivery_pins == {k:v for k,v in archive.index.items() if k != 'DELIVERY_INDEX.json'},
                'all compact delivery members SHA/CRC/EOF')
        require(archive.raw('outer_originals/COMPLETE_ACTUAL.RECEIPT.original.json') == receipt_raw,
                'embedded original receipt is identical to separately bound receipt')
        mfraw = archive.raw('frozen_package/SOURCE_MANIFEST.json')
        mf = parse(mfraw)
        require(pin(mfraw)['sha256'] == MF and mf['member_count'] == len(mf['members']) == 44,
                'original frozen metadata source')
        source = pins(mf['members'])
        require(source == {k[len('frozen_package/'):]:v for k,v in archive.index.items()
                if k.startswith('frozen_package/') and k != 'frozen_package/SOURCE_MANIFEST.json'},
                'all 44 original source bodies retained and verified')
        for name, identity in archive.index.items():
            if name.startswith('frozen_package/'):
                require(original_pins[name] == identity, 'source also matches original archive receipt')
        before = archive.obj('outer_originals/SOURCE_BEFORE.json')
        after = archive.obj('outer_originals/SOURCE_AFTER.json')
        require(before['manifest'] == pin(mfraw) and pins(before['members']) == source and
                same(after, {'original': before, 'execution_copy': before}), 'original source unchanged')
        original_inventory = archive.obj('ARCHIVE_COMPLETE_READBACK.json')
        require(pins(original_inventory['members']) == original_pins,
                'prior full inventory identities match original receipt; bodies not reaudited')
        retained = {}
        for name, identity in archive.index.items():
            if name.startswith('retained_role_workloads/'):
                relative = name[len('retained_role_workloads/'):]
                require(original_pins['role_map/' + relative] == identity,
                        'every retained role member equals original archive member pin')
                retained[relative] = identity
        require(len(retained) == 75, 'exact retained role body count')
        role_pins = pins(archive.obj('retained_role_workloads/FILE_MANIFEST.json')['members'])
        require(all(role_pins[name] == identity for name,identity in retained.items()
                    if name != 'FILE_MANIFEST.json'), 'retained subset matches original role ledger')
        map_raw = archive.raw('retained_role_workloads/COMPOSITION_MAP.v3.json', MAP_PIN)
        mapping = parse(map_raw)
        require(len(mapping['classes']) == 752 and mapping['native_actuals_not_yet_present'] is True,
                'MAP is fixed planned composition, never new native evidence')
        mapping_index(mapping['cases'])
        for role in ('sum', 'affine'):
            entry = mapping['cores'][role]
            require(entry['sha256'] == ROLES[role][1], 'unchanged original role Core')
            archive.raw('frozen_package/' + entry['path'], entry)
            entry = mapping['core_source_manifests'][role]
            archive.raw('frozen_package/' + entry['path'], entry)
        audit.save('metadata/COMPOSITION_MAP.v3.original.json', map_raw)
        workloads = {}
        require(type(mapping['workloads']) is list and len(mapping['workloads']) == 24,
                'exact 24 original workload records')
        for batch, entry in enumerate(mapping['workloads']):
            require(type(entry['batch']) is int and entry['batch'] == batch and entry['cases'] == 188,
                    'ordered 24 by 188 original workload shape')
            raw = archive.raw('retained_role_workloads/' + entry['workload']['path'], entry['workload'])
            obj = parse(raw)
            rows = parse(archive.raw('retained_role_workloads/' + entry['mapping']['path'], entry['mapping']))
            expected = sorted((x for x in mapping['cases'] if x['batch'] == batch),
                              key=lambda x:x['case_in_batch'])
            require(same(rows, expected) and len(rows) == 188 and
                    obj['schema'] == 'hepta.hia.agent.workload.v1' and obj['repetitions'] == 1 and
                    obj['warmup_iterations'] == 0 and len(obj['cases']) == 188,
                    'complete fixed workload/MAP, same repetition and warmup')
            for planned, row in zip(obj['cases'], rows):
                require(planned['arguments'] == [int(x) for x in row['arguments_decimal_strings']] +
                        [row['mode_boolean']] and planned['function'] == row['function'] and
                        planned['expected']['status'] == 'returned' and
                        planned['expected']['values'] == [int(row['expected_u64_decimal_string'])],
                        'exact saved integers copied; no Core evaluation')
            b64 = archive.raw('retained_role_workloads/' + entry['base64']['path'], entry['base64'])
            require(base64.b64decode(b64, validate=True) == raw and base64.b64encode(raw) == b64,
                    'exact complete base64 representation')
            audit.save('metadata/WORKLOAD_%02d.original.json' % batch, raw)
            workloads[batch] = (raw, obj)
        result = archive.obj('retained_role_workloads/RESULT.json')
        require(same(result, archive.obj('outer_originals/EXTRACTION_RESULT.json')) and
                result['passed'] is True and
                result['counts'] == {'requests':777, 'returns':777, 'failed_calls':0, 'checks':11655},
                'retained original metadata result identity, not replayed call counts')
        audit.save('metadata/COMPACT_MEMBER_INVENTORY.json', archive.index)
        audit.save('metadata/PREVIOUS_COMPLETE_READBACK.original.json',
                   archive.raw('SEMANTIC_READBACK_RESULT.json'))
        audit.save('metadata/CUSTODY_SCOPE.json', {
            'container_kind': 'verified_compact_recovery_v1',
            'consumed_source_workload_MAP_bytes_verified': True,
            'consumed_source_manifest_sha256': MF,
            'source_members_including_manifest': 45, 'retained_role_members': 75,
            'official_actual_values_taken_from_MAP': False,
            'upstream_full_archive_reaudited': False,
            'upstream_777_call_bodies_and11655_checks_reaudited': False,
            'ancestor_2451_and2408_member_archives_reaudited': False,
            'prior_full_recovery_report_retained': True,
            'lost_wire_reconstructed': False, 'new_Core_native_model_calls': 0})
        audit.check('metadata:compact-exact-consumed-source-workload-map', True)
        return mapping['cases'], workloads
    finally:
        archive.close()
