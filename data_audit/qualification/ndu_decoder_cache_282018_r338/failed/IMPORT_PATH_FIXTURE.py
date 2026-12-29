"""Standard-library-only reproduction of a newly created import directory."""
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile

observed = {'schema': 'ndu.python-created-import-directory-observation.v1',
            'python': sys.version, 'model_entries': 0, 'candidate_imports': 0, 'H_entries': 0}
with tempfile.TemporaryDirectory(prefix='ndu_import_path_', dir='/tmp') as name:
    directory = Path(name) / 'created_after_search'
    sys.path.insert(0, str(directory))
    module = 'ndu_path_fixture_282018_only'
    try:
        observed['before_creation_found'] = importlib.util.find_spec(module) is not None
        observed['cached_none_before_creation'] = str(directory) in sys.path_importer_cache and sys.path_importer_cache[str(directory)] is None
        directory.mkdir()
        raw = b'VALUE = 37\n'
        (directory / (module + '.py')).write_bytes(raw)
        observed['fixture_source'] = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
        observed['created_file_found_before_invalidation'] = importlib.util.find_spec(module) is not None
        importlib.invalidate_caches()
        found = importlib.util.find_spec(module)
        observed['created_file_found_after_invalidation'] = found is not None
        observed['source_origin_matches'] = found is not None and Path(found.origin) == directory / (module + '.py')
        observed['complete'] = (not observed['before_creation_found'] and observed['cached_none_before_creation']
            and not observed['created_file_found_before_invalidation']
            and observed['created_file_found_after_invalidation'] and observed['source_origin_matches'])
    finally:
        sys.path.remove(str(directory))
        sys.path_importer_cache.pop(str(directory), None)
with Path('/tmp/ndu_cache_actual_r338_282018/IMPORT_PATH_FIXTURE.actual.json').open('x') as handle:
    json.dump(observed, handle, ensure_ascii=True, sort_keys=True, indent=2)
    handle.write('\n')
print(json.dumps(observed, sort_keys=True))
assert observed['complete']
