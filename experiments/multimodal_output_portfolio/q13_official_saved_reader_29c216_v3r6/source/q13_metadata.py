"""Whole immutable metadata archive, source words and explicit class-major MAP."""
import base64
import hashlib
import io
from pathlib import PurePosixPath
import stat
import struct
import zipfile
from q13_io import parse, pin, require, same
from role_join import mapping_index, ROLES

MF = '9af4706f3710e901fd58106960d33f96f1c401fd2ece0692b45a0a4f10d09489'
ZIP_PIN = {'bytes': 7649422, 'sha256': '6343a81eb1b04af8504fecc7e958d62b878539767ccf9c404784e6ae9f036996'}
RECEIPT_PIN = {'bytes': 350130, 'sha256': '85a7e7e625477dd879509a6a4b48fd528964ea7476cca9253924d78556191791'}
MAP_PIN = {'bytes': 3866729, 'sha256': '2f4a988e6710f90b82c917db6e3dce62c22e2a7fe8811743133b12aec78bf597'}
COMPACT_PIN = {'bytes': 1065133, 'sha256': '13399046e633bbb8c75390fd25c87c8243f8c17424c0fbe52bbaea9b65f1a87b'}


def pins(rows):
    require(type(rows) is list, 'manifest rows')
    out = {}
    for row in rows:
        name = row['path']; require(name not in out, 'no repeated manifest member')
        out[name] = {k: row[k] for k in ('bytes', 'sha256')}
    return out


class Archive:
    def __init__(self, raw, count, wanted=None):
        require(type(raw) is bytes and len(raw) <= 8 << 20, 'fixed small metadata ZIP')
        tail = raw[-65557:]; at = tail.rfind(b'PK\x05\x06')
        require(at >= 0 and len(tail) >= at + 22, 'complete ZIP central EOF')
        fields = struct.unpack_from('<4s4H2LH', tail, at)
        require(at + 22 + fields[-1] == len(tail) and fields[-1] == 0,
                'ZIP has no trailing data or comment')
        self.z = zipfile.ZipFile(io.BytesIO(raw)); self.index = {}; self.total = 0
        require(len(self.z.infolist()) == count, 'fixed all-member count')
        for info in self.z.infolist():
            name = info.filename; path = PurePosixPath(name); mode = info.external_attr >> 16
            require(not path.is_absolute() and str(path) == name and '\\' not in name and '\x00' not in name and
                    all(x not in ('', '.', '..') for x in name.split('/')) and name not in self.index and
                    not info.is_dir() and not info.flag_bits & 1 and not stat.S_ISLNK(mode), 'safe unique original member')
            require(info.file_size <= 8 << 20, 'bounded original member')
            h = hashlib.sha256(); length = 0
            with self.z.open(info) as stream:
                while True:
                    chunk = stream.read(65536)
                    if not chunk: break
                    length += len(chunk); require(length <= info.file_size, 'no member overrun'); h.update(chunk)
                require(stream.read(1) == b'' and length == info.file_size, 'full CRC and EOF')
            self.index[name] = {'bytes': length, 'sha256': h.hexdigest()}; self.total += length
            require(self.total <= 40 << 20, 'whole expanded-byte bound')
        if wanted is not None: require(self.index == wanted, 'all original member SHA/CRC/EOF vs receipt')

    def raw(self, name, wanted=None):
        require(name in self.index, 'known verified original archive member')
        raw = self.z.read(name); require(pin(raw) == self.index[name], 'unchanged member bytes')
        if wanted is not None: require(pin(raw) == {k: wanted[k] for k in ('bytes', 'sha256')}, 'member pin')
        return raw

    def obj(self, name): return parse(self.raw(name))
    def close(self): self.z.close()


def admit_metadata(audit, item):
    kind = item.get('container_kind', 'original_full')
    if kind == 'verified_compact_recovery_v1':
        from q13_compact_metadata import admit_compact
        return admit_compact(audit, item)
    require(kind == 'original_full', 'explicit recognized metadata container')
    archive_raw = audit.original(item['archive'], 'metadata/COMPLETE_ACTUAL.original.zip')
    receipt_raw = audit.original(item['receipt'], 'metadata/COMPLETE_ACTUAL.RECEIPT.original.json')
    require(pin(archive_raw) == ZIP_PIN and pin(receipt_raw) == RECEIPT_PIN, 'fixed complete original metadata')
    receipt = parse(receipt_raw)
    require(receipt['passed'] is True and receipt['extraction_passed'] is True and receipt['error'] is None and
            receipt['late_errors'] == [] and receipt['retry'] is False and receipt['source_manifest_sha256'] == MF,
            'original metadata result scope')
    archive = Archive(archive_raw, 2464, pins(receipt['preservation']['members'])); old = inner = None
    try:
        require(archive.total == 34829071, 'exact expanded original metadata bytes')
        mfraw = archive.raw('frozen_package/SOURCE_MANIFEST.json'); mf = parse(mfraw)
        require(pin(mfraw)['sha256'] == MF and mf['member_count'] == len(mf['members']) == 44, 'original 44 source payloads')
        source = pins(mf['members'])
        require(source == {k[len('frozen_package/'):]: v for k,v in archive.index.items()
                if k.startswith('frozen_package/') and k != 'frozen_package/SOURCE_MANIFEST.json'}, 'all source original members')
        before, after = archive.obj('SOURCE_BEFORE.json'), archive.obj('SOURCE_AFTER.json')
        require(before['manifest'] == pin(mfraw) and pins(before['members']) == source and
                same(after, {'original': before, 'execution_copy': before}), 'all metadata source unchanged')
        lock = archive.obj('frozen_package/contracts/INPUT_LOCK.json')
        raw = archive.raw('role_map/SOURCE_ARCHIVE.original.zip', lock['fixed_input']['archive'])
        oldreceipt = archive.obj('role_map/SOURCE_RECEIPT.original.json')
        old = Archive(raw, 2451, pins(oldreceipt['preservation']['members']))
        inner_raw = old.raw('extract/ORIGINAL_Q13.original.zip', lock['old_q13_archive'])
        inner = Archive(inner_raw, 2408)
        audit.save('metadata/ALL_ARCHIVE_INVENTORIES.json', {'current': archive.index,
            'parent_composition': old.index, 'original_Q13': inner.index,
            'new_Core_native_calls': 0})
        role_pins = pins(archive.obj('role_map/FILE_MANIFEST.json')['members'])
        require(role_pins == {k[len('role_map/'):]:v for k,v in archive.index.items()
                if k.startswith('role_map/') and k != 'role_map/FILE_MANIFEST.json'}, 'exact all role records')
        checks_raw = archive.raw('role_map/CHECKS.jsonl'); checks = [parse(row) for row in checks_raw.splitlines()]
        require(checks_raw.endswith(b'\n') and len(checks) == 11655 and
                all(type(row['index']) is int and row['index'] == i and row['passed'] is True
                    for i,row in enumerate(checks,1)), 'all 11655 saved metadata checks')
        requests = sorted(name for name in role_pins if name.startswith('CALL_') and name.endswith('.REQUEST.json'))
        require(len(requests) == 777, 'all original metadata request/return pairs')
        for name in requests:
            stem = name[:-len('.REQUEST.json')]
            req = archive.obj('role_map/' + name)
            returned = archive.obj('role_map/' + stem + '.RETURN.json')
            checked = archive.obj('role_map/' + stem + '.CHECKS.json')
            require(type(req) is dict and checked['all_passed'] is True and
                    same(checked['checks'], returned['checks']) and
                    checked['return'] == {'path': stem + '.RETURN.json', **role_pins[stem+'.RETURN.json']},
                    'full retained metadata return/check identity')
        map_raw = archive.raw('role_map/COMPOSITION_MAP.v3.json', MAP_PIN); mapping = parse(map_raw)
        require(len(mapping['classes']) == 752 and mapping['native_actuals_not_yet_present'] is True,
                'metadata MAP itself is never new native evidence')
        mapping_index(mapping['cases'])
        for role in ('sum','affine'):
            p = mapping['cores'][role]
            require(p['sha256'] == ROLES[role][1], 'frozen role source Core')
            archive.raw('frozen_package/' + p['path'], p)
            p = mapping['core_source_manifests'][role]; archive.raw('frozen_package/' + p['path'], p)
        audit.save('metadata/COMPOSITION_MAP.v3.original.json', map_raw)
        workloads = {}
        for batch, entry in enumerate(mapping['workloads']):
            require(type(entry['batch']) is int and entry['batch'] == batch and entry['cases'] == 188,
                    'ordered complete metadata batches')
            raw = archive.raw('role_map/'+entry['workload']['path'], entry['workload']); obj = parse(raw)
            rows = archive.obj('role_map/'+entry['mapping']['path'])
            expected_rows = sorted((x for x in mapping['cases'] if x['batch']==batch), key=lambda x:x['case_in_batch'])
            require(same(rows, expected_rows) and len(rows)==188 and
                    obj['schema']=='hepta.hia.agent.workload.v1' and obj['repetitions']==1 and
                    obj['warmup_iterations']==0 and len(obj['cases'])==188, 'complete role workload/MAP')
            for planned,m in zip(obj['cases'], rows):
                require(planned['arguments']==[int(x) for x in m['arguments_decimal_strings']]+[m['mode_boolean']] and
                        planned['function']==m['function'] and planned['expected']['status']=='returned' and
                        planned['expected']['values']==[int(m['expected_u64_decimal_string'])], 'copied saved entries only')
            b64 = archive.raw('role_map/'+entry['base64']['path'], entry['base64'])
            require(base64.b64decode(b64,validate=True)==raw and base64.b64encode(raw)==b64, 'complete exact base64')
            audit.save('metadata/WORKLOAD_%02d.original.json'%batch, raw); workloads[batch]=(raw,obj)
        require(len(workloads)==24, '24 complete role workloads')
        result=archive.obj('role_map/RESULT.json')
        require(same(result,archive.obj('EXTRACTION_RESULT.json')) and result['passed'] is True and
                result['counts']=={'requests':777,'returns':777,'failed_calls':0,'checks':11655}, 'original saved result counts')
        audit.check('metadata:whole-source-map-original-custody', True)
        audit.save('metadata/CUSTODY_SCOPE.json', {'container_kind': 'original_full',
            'consumed_source_workload_MAP_bytes_verified': True,
            'upstream_full_archive_reaudited': True, 'lost_wire_reconstructed': False})
        return mapping['cases'],workloads
    finally:
        if inner is not None: inner.close()
        if old is not None: old.close()
        archive.close()
