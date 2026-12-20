#!/usr/bin/env python3
"""Pure local data rendering. This file never calls H, runs code or writes a live path."""
import base64
import hashlib
import json
import os
from pathlib import Path
import stat
import sys


def need(value, code):
    if not value:
        raise ValueError(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode() + b'\n'


def load(path, expected, cap):
    p = Path(path)
    need(p.is_absolute() and not p.is_symlink(), 'LOCAL_INPUT_PATH')
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        first = os.fstat(stream.fileno())
        need(stat.S_ISREG(first.st_mode) and first.st_size <= cap, 'LOCAL_INPUT_CAP')
        raw = stream.read(cap + 1)
        last = os.fstat(stream.fileno())
    need(len(raw) <= cap and sha(raw) == expected
         and (first.st_ino, first.st_size, first.st_mtime_ns, first.st_ctime_ns) ==
             (last.st_ino, last.st_size, last.st_mtime_ns, last.st_ctime_ns), 'LOCAL_INPUT_IDENTITY')
    def pairs(rows):
        out = {}
        for key, value in rows:
            need(key not in out, 'DUPLICATE_JSON_KEY')
            out[key] = value
        return out
    return json.loads(raw, object_pairs_hook=pairs)


def main():
    need(len(sys.argv) == 8, 'ARGV_BINDING_SHA_RECEIPT_SHA_OBSERVATIONS_SHA_OUT')
    binding = load(sys.argv[1], sys.argv[2], 128 << 10)
    receipt = load(sys.argv[3], sys.argv[4], 256 << 10)
    observations = load(sys.argv[5], sys.argv[6], 64 << 10)
    need(binding['schema'] == 'hepta-colab-private-completion-activation-binding-v1', 'BINDING_SCHEMA')
    need(receipt['schema'] == 'hepta-colab-private-release-completion-receipt-v1'
         and receipt['complete'] is True and receipt['release_file_count'] == 46
         and receipt['activation_candidate_count'] == 3 and receipt['live_entries_written'] == 0
         and receipt['task_root'] == binding['completion_task_root']
         and receipt['preserved_release_file_count'] == 9 and receipt['created_release_file_count'] == 37
         and receipt['preserved_prefix_unchanged'] is True
         and receipt['original_failed_job'] == binding['original_failed_job']
         and receipt['original_job_reclassified'] is False
         and receipt['old_sources_unchanged'] is True and receipt['release_namespace_complete'] is True
         and receipt['source']['sha256'] == binding['installer_source_sha256']
         and receipt['input']['sha256'] == binding['installer_input_sha256'], 'INSTALL_NOT_VERIFIED')
    need(observations['schema'] == 'hepta-colab-private-activation-file-info-v1'
         and observations['host'] == 'rog'
         and observations['origin'] == 'normal h_file_info; fields copied without version synthesis',
         'OBSERVATION_SCHEMA')
    expected = binding['switches']
    rows = observations['files']
    need(len(rows) == len(expected) == 3 and len({r['path'] for r in rows}) == 3, 'OBSERVATION_SET')
    by_path = {r['path']: r for r in rows}
    originals = {r['path']: r for r in receipt['preimages']}
    staged = {r['live_path']: r['staged'] for r in receipt['activation_candidates']}
    requests = []
    for row in expected:
        path = row['path']
        got, original, candidate = by_path[path], originals[path], staged[path]
        need(got['bytes'] == original['bytes'] == row['old']['bytes']
             and got['sha256'] == original['sha256'] == row['old']['sha256'], 'LIVE_PREIMAGE_CHANGED')
        need(type(got['mode']) is int and 0 <= got['mode'] <= 0o7777
             and got['mode'] == stat.S_IMODE(original['stat']['mode']), 'LIVE_MODE_CHANGED')
        need(isinstance(got['version'], str) and 0 < len(got['version']) <= 512
             and got['version'] != 'absent', 'NORMAL_VERSION_REQUIRED')
        raw = base64.b64decode(row['new']['data_base64'], validate=True)
        need(len(raw) == row['new']['bytes'] == candidate['bytes']
             and sha(raw) == row['new']['sha256'] == candidate['sha256']
             and candidate['path'] == row['staged_path'], 'STAGED_POSTIMAGE_IDENTITY')
        requests.append({'host': 'rog', 'path': path, 'expected_version': got['version'],
                         'data_base64': row['new']['data_base64']})
    out = Path(sys.argv[7])
    need(out.is_absolute() and not out.exists() and not out.is_symlink(), 'CREATE_ONLY_OUTPUT')
    out.mkdir(mode=0o700)
    index = {'schema': 'hepta-colab-private-activation-requests-v1', 'status': 'PREPARED_NOT_SUBMITTED',
             'normal_install_terminal_verified_by_this_renderer': False,
             'normal_terminal_and_installed_closure_review_required_before_first_write': True,
             'automatic_submit_or_rollback': False, 'writes_are_individual_expected_version_operations': True,
             'stop_after_any_failed_or_unknown_write': True, 'files': []}
    for i, value in enumerate(requests, 1):
        name = str(i) + '-BINARY_WRITE.json'
        raw = canonical(value)
        with (out / name).open('xb') as stream:
            stream.write(raw)
        index['files'].append({'name': name, 'bytes': len(raw), 'sha256': sha(raw), 'path': value['path']})
    with (out / 'INDEX.json').open('xb') as stream:
        stream.write(canonical(index))
    print(json.dumps({'complete': True, 'request_count': 3, 'submitted': False, 'out': str(out)}, sort_keys=True))


if __name__ == '__main__':
    main()
