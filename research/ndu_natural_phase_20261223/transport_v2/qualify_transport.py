"""Standard-library synthetic archive/size/retention checks; no bank or ML imports."""
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import zipfile
from unittest.mock import patch

import bank_archive

import zip_volumes as volumes


def put(root, name, body):
    path = root/name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        os.chmod(path, 0o600)
        stream.write(body)


def rejected(function):
    try:
        function()
    except (ValueError, OSError):
        return
    raise AssertionError('Expected rejection did not occur')


def main():
    checks = []
    with tempfile.TemporaryDirectory(prefix='natural-private600-synthetic-') as temporary:
        root = Path(temporary).resolve()
        raw, out = root/'raw', root/'parts'
        raw.mkdir(mode=0o700)
        out.mkdir(mode=0o700)
        original = {'empty.bin': b'', 'nested/text.txt': 'exact UTF-8 文本\n'.encode(),
                    'binary.bin': bytes(range(256))*3, 'interrupted-prefix.bin': b'partial-original'}
        for name, body in original.items():
            put(raw, name, body)
        sink = volumes.VolumeSink(out, part_bytes=257, part_count=16, total_cap=4112)
        packed = volumes.pack_directory(raw, sink)
        sink.close()
        identity = sink.describe()
        joined = b''.join((out/p['name']).read_bytes() for p in identity['parts'])
        if len(joined) != identity['archive_bytes'] or hashlib.sha256(joined).hexdigest() != identity['archive_sha256']:
            raise AssertionError('Concatenated bytes differ from streaming identity')
        with zipfile.ZipFile(io.BytesIO(joined)) as archive:
            if archive.testzip() is not None or set(archive.namelist()) != set(original):
                raise AssertionError('ZIP CRC/member namespace differs')
            if any(archive.read(n) != b for n, b in original.items()):
                raise AssertionError('Member bytes differ across volume boundaries')
            if any(i.compress_type != zipfile.ZIP_STORED or not i.flag_bits & 8
                   or i.extra or i.comment for i in archive.infolist()):
                raise AssertionError('Non-seekable stored descriptor contract differs')
        checks.append('actual_stored_zip_crc_and_original_bytes_across_small_volumes')
        if packed['raw_files'] != 4 or packed['raw_bytes'] != sum(map(len, original.values())):
            raise AssertionError('Actual raw inventory differs')
        if packed['zip_header_bytes'] != len(joined)-packed['raw_bytes']:
            raise AssertionError('Actual archive header byte count differs')
        checks.append('unindexed_interrupted_original_included_and_directory_unchanged')
        if not identity['empty_placeholders']:
            raise AssertionError('Unused placeholders were not exercised')
        for item in identity['parts']:
            if item['bytes'] > 257 or item['empty_placeholder'] != (item['bytes'] == 0):
                raise AssertionError('Part size/placeholder flag differs')
            if item['empty_placeholder'] and item['sha256'] != volumes.EMPTY_SHA:
                raise AssertionError('Empty placeholder identity differs')
        checks.append('all_predeclared_placeholders_exist_with_explicit_empty_sha')
        rejected(lambda: volumes.VolumeSink(out, part_bytes=257, part_count=16, total_cap=4112))
        checks.append('create_only_volume_names_refuse_overwrite')
        capout = root/'cap'
        capout.mkdir(mode=0o700)
        exact = volumes.VolumeSink(capout, part_bytes=17, part_count=2, total_cap=34)
        if exact.write(b'a'*34) != 34:
            raise AssertionError('Exact cap write failed')
        rejected(lambda: exact.write(b'x'))
        exact.close()
        capidentity = exact.describe()
        if [p['bytes'] for p in capidentity['parts']] != [17,17]:
            raise AssertionError('Exact per-file cap is not allowed')
        checks.append('exact_file_and_aggregate_cap_allowed_one_byte_over_rejected')
        unsafe = root/'unsafe'
        unsafe.mkdir(mode=0o700)
        (unsafe/'link').symlink_to(raw/'binary.bin')
        rejected(lambda: volumes.inventory(unsafe))
        for name in ('../escape', '/absolute', 'a//b', './a', 'é.bin'):
            rejected(lambda name=name: volumes.relative(name))
        checks.append('unsafe_paths_and_symlink_original_rejected')
        failed_parts = root/'enumeration-failure-parts'
        failed_parts.mkdir(mode=0o700)
        failed_sink = volumes.VolumeSink(failed_parts)
        def enumeration_error(*_args, **kwargs):
            if 'onerror' not in kwargs:
                raise AssertionError('Directory enumeration must install onerror')
            kwargs['onerror'](OSError('Synthetic directory enumeration failure'))
            return iter(())
        with patch.object(volumes.os, 'walk', enumeration_error):
            rejected(lambda: volumes.pack_directory(raw, failed_sink))
            rejected(lambda: bank_archive.inventory(raw))
        failed_sink.close()
        if failed_sink.describe()['archive_bytes'] != 0:
            raise AssertionError('Enumeration failure unexpectedly claimed an archive')
        checks.append('enumeration_IO_failure_raises_and_retains_raw_and_empty_part_prefix')
        if any((raw/n).read_bytes() != b for n, b in original.items()):
            raise AssertionError('Packing modified original bytes')
        expected = [
            dict(name=n, bytes=len(original[n]), sha256=hashlib.sha256(original[n]).hexdigest())
            for n in sorted(original)]
        if packed['actual_raw_inventory_sha256'] != hashlib.sha256(volumes.canonical(expected)).hexdigest():
            raise AssertionError('Raw file manifest identity differs')
        checks.append('full_directory_sha_inventory_reconstructed_from_originals')
    here = Path(__file__).resolve().parent
    report = dict(schema='natural-private600-transport-synthetic-qualification-v1', passed=True,
        checks=checks, check_count=len(checks), standard_library_only=True,
        natural_bank_read=False, scientific_model_imported=False, remote_execution=False,
        archive_size_for_synthetic_case=identity['archive_bytes'],
        source={name: dict(bytes=len(body), sha256=hashlib.sha256(body).hexdigest())
                for name in ('zip_volumes.py','bank_archive.py','qualify_transport.py')
                for body in [(here/name).read_bytes()]})
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
