"""One observed cache-only inventory transition. No mutation or relaxed scan.

The old preparation remains its original successful V4 execution. Only these
12 deleted installation-cache wheels and these two directory timestamp words
are admitted. Every installed venv row and every other inventory word remains
exact. The current filesystem is still scanned completely by the old scanner.
"""
from pathlib import Path
import sys
from desktop_io import canonical, need, parse, pin, read

ORIGINAL = {'bytes': 7175582, 'sha256': '3d5387fde34199e7900500f8181fe21233d0a8b38bbadc099392835444d89bf3'}
CURRENT = {'bytes': 7171974, 'sha256': 'ba5206a32d4eecf458f472ffd4df06a7564a9b4feaf16e3ebfc8539c02446c97'}
DIFFERENCES = {'bytes': 6422, 'sha256': 'fd31785bc7e6d1c1a73eaf4d4306d0c38bc15043174e12087297c29c0787577e'}
OBSERVATION = {'bytes': 1192, 'sha256': '6f6786b9e4de48750c2a9bb54a8affb380699e65bd43303dfa9107f436f3fcd2'}


def exclude_wheelhouse_imports(shared):
    """Check declared search paths and loaded module file origins, not an OS sandbox."""
    wheelhouse = Path(shared) / 'wheelhouse'
    locations = [x for x in sys.path if type(x) is str]
    locations.extend(getattr(m, '__file__', None) for m in tuple(sys.modules.values()) if m is not None)
    for location in locations:
        if not isinstance(location, str):
            continue
        p = Path(location).resolve()
        need(p != wheelhouse and wheelhouse not in p.parents,
             'Installation cache is never a Python search path or loaded-module origin')


def expected_inventory(root, original_raw, shared, check):
    """Derive exact current JSON bytes from the original and frozen actual diff."""
    check()
    need(pin(original_raw) == ORIGINAL, 'Exact actual original V4 inventory bytes')
    diff_raw = read(Path(root) / 'provenance/ENVIRONMENT_DIFFERENCES.original.json',
                    16384, expected=DIFFERENCES, check=check)
    observation_raw = read(Path(root) / 'provenance/ENVIRONMENT_RESULT.original.json',
                           16384, expected=OBSERVATION, check=check)
    old, differences, observation = parse(original_raw), parse(diff_raw), parse(observation_raw)
    need(canonical(old) == original_raw and old['root'] == str(shared)
         and old['schema'] == 'ndu.desktop-projection.shared-inventory.v1'
         and old['directory_entries'] == len(old['files']) == 23147
         and old['total_file_bytes'] == 1365155505 and old['full_bytes_read'] is True,
         'Complete exact original inventory and canonical serialization')
    need(observation['schema'] == 'ndu.environment-difference.observation.v1'
         and observation['passed'] is True and observation['difference_count'] == 13
         and observation['environment_modified'] is False and observation['scientific_calls'] == 0
         and observation['old_failed_replay_admitted'] is False
         and {k: observation['original_inventory'][k] for k in ('bytes', 'sha256')} == ORIGINAL
         and {k: observation['current_inventory'][k] for k in ('bytes', 'sha256')} == CURRENT
         and {k: observation['differences'][k] for k in ('bytes', 'sha256')} == DIFFERENCES,
         'Original saved diagnosis, not a new environment preparation or old-R success')
    rows = {row['path']: row for row in old['files']}
    need(len(rows) == 23147 and type(differences) is list and len(differences) == 13
         and len({row['path'] for row in differences}) == 13,
         'Unique original inventory paths and exactly thirteen actual changes')
    need(sum(row['path'] == 'venv' or row['path'].startswith('venv/') for row in old['files']) == 23088,
         'The complete original installed-venv row count is preserved')
    removed, changed_directories, removed_bytes = [], 0, 0
    for change in differences:
        check()
        need(set(change) == {'path', 'original', 'current', 'changed_fields'}
             and change['path'] in rows and rows[change['path']] == change['original'],
             'Every transition starts at the exact admitted original row')
        name, before, after = change['path'], change['original'], change['current']
        if after is None:
            need(name.startswith('wheelhouse/') and name.count('/') == 1 and name.endswith('.whl')
                 and before['type'] == 'regular' and change['changed_fields'] == sorted(before),
                 'Only a complete recorded installation-cache wheel may be absent')
            removed.append(name); removed_bytes += before['bytes']; del rows[name]
        else:
            fields = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
            need(name == 'wheelhouse' and before['type'] == after['type'] == 'directory'
                 and set(before) == set(after) and fields == ['ctime_ns', 'mtime_ns']
                 and change['changed_fields'] == fields,
                 'Only the recorded wheelhouse directory timestamp words change')
            changed_directories += 1; rows[name] = after
    need(len(removed) == 12 and removed_bytes == 281284949 and changed_directories == 1,
         'Exact twelve wheels, byte total and one directory; not a generic cache exception')
    for row in old['files']:
        check()
        if row['path'] not in removed and row['path'] != 'wheelhouse':
            need(rows[row['path']] == row, 'Every other row, including installed venv, is unchanged')
    current = dict(old, files=[rows[k] for k in sorted(rows)], directory_entries=23135,
                   total_file_bytes=1083870556)
    raw = canonical(current)
    need(pin(raw) == CURRENT, 'Reconstruction equals the complete actual current inventory SHA')
    return raw, {'schema': 'ndu.desktop-projection.exact-cache-transition.v6',
        'original_inventory': ORIGINAL, 'current_inventory': CURRENT,
        'differences_original': diff_raw, 'observation_original': observation_raw,
        'removed_cache_files': tuple(removed), 'removed_cache_bytes': removed_bytes,
        'all_other_rows_exact': True, 'venv_rows_exact': 23088,
        'generic_metadata_relaxation': False, 'old_V5_failure_reclassified': False,
        'wheel_cache_restored': False, 'new_preparation_or_forward_claimed': False}


def admit_current(root, original_raw, actual, shared, check):
    expected, record = expected_inventory(root, original_raw, shared, check)
    exclude_wheelhouse_imports(shared)
    actual_raw = canonical(actual)
    need(pin(actual_raw) == CURRENT and actual_raw == expected,
         'Entire current scan equals this one exact thirteen-item transition')
    return record
