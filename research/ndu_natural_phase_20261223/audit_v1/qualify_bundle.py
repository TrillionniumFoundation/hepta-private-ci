"""Synthetic ZIP and source-binding qualification; never executes source payloads."""
import argparse
from copy import deepcopy
import io
import json
from pathlib import Path
import stat
import sys
import tempfile
import time
import traceback
import zipfile

import audit_bundle as audit


class AppendOnly(io.BytesIO):
    def seek(self, *_args):
        raise io.UnsupportedOperation('Synthetic append-only original ZIP')


def zip_bytes(files):
    output = AppendOnly()
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
        for name, raw in files.items():
            item = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            item.create_system = 3
            item.external_attr = (stat.S_IFREG | 0o600) << 16
            archive.writestr(item, raw)
    return output.getvalue()


def put(path, raw):
    with path.open('xb') as output:
        path.chmod(0o600)
        output.write(raw)


def rejected(call):
    try:
        call()
    except (ValueError, OSError, zipfile.BadZipFile):
        return
    raise AssertionError('Expected invalid synthetic evidence to be rejected')


def fixture(core_root):
    snapshot_raw = (core_root/'SOURCE_ONLY_SNAPSHOT.json').read_bytes()
    assert audit.sha(snapshot_raw) == 'cae065951c9e915448a5077bee0fd6491c6d45ccbf73d6da6e1ddb9327d55a64'
    snapshot = audit.parse(snapshot_raw)
    environment = dict(python='synthetic-not-executed', packages={'synthetic': 'no-import'})
    source = {'core/'+name:(core_root/'source'/name).read_bytes() for name in snapshot['files']}
    source['adapter/CORE_SOURCE_SNAPSHOT.json'] = snapshot_raw
    core_raw = audit.canonical(dict(schema='natural-phase-source-closure-v1',
        environment=environment, files=snapshot['files']))
    source['core/SOURCE_MANIFEST.json'] = core_raw
    identities = {name:dict(bytes=len(raw), sha256=audit.sha(raw)) for name, raw in source.items()}
    for name, item in snapshot['files'].items():
        assert identities['core/'+name] == item
    config = dict(schema='natural-private600-execution-v2', mode='pilot', arm='phase_trainable',
        input_manifest_sha256=audit.sha(b'synthetic-no-data-declaration'),
        core_manifest_sha256=audit.sha(core_raw), environment=environment)
    config_raw = audit.canonical(config)
    entry = b"raise RuntimeError('synthetic source; never executed')\n"
    build = dict(schema='natural-private600-source-build-v2', config_sha256=audit.sha(config_raw),
        private_input_manifest_sha256=config['input_manifest_sha256'], sources=identities,
        source_files=len(source), source_bytes=sum(map(len, source.values())),
        entry=dict(bytes=len(entry), sha256=audit.sha(entry)),
        core_snapshot_sha256=audit.sha(snapshot_raw), core_manifest_sha256=audit.sha(core_raw))
    build_raw = audit.canonical(build)
    files = {'evidence/source/'+name:raw for name, raw in source.items()}
    files.update({'evidence/source/ENTRY.py':entry,
        'evidence/execution_binding.json':config_raw,
        'evidence/source_identities.json':audit.canonical(identities),
        'synthetic-payload.bin':bytes(range(256))})
    report = dict(completed=True, synthetic=True, completed_file_count=len(files),
        completed_file_bytes=sum(map(len, files.values())))
    files['verification.json'] = audit.canonical(report)
    listing = [dict(name=name, bytes=len(raw), sha256=audit.sha(raw)) for name, raw in files.items()]
    files['ARTIFACT_MANIFEST.json'] = audit.canonical(dict(schema='natural-phase-artifact-manifest-v1',
        files=listing, verification_sha256=audit.sha(files['verification.json']),
        bytes_before_manifest=sum(map(len, files.values())), count_before_manifest=len(files),
        partial_files_require_directory_collection=True))
    return files, config_raw, build_raw


def check(core_root, rows):
    def passed(name):
        rows.append(dict(case=name, passed=True))
    files, config_raw, build_raw = fixture(core_root)
    with tempfile.TemporaryDirectory(prefix='natural-independent-bundle-') as temporary:
        root = Path(temporary).resolve()
        raw = zip_bytes(files)
        path = root/'original.synthetic.zip'
        put(path, raw)
        bundle = audit.Bundle(path, audit.sha(raw))
        report = bundle.complete_manifest()
        assert report['synthetic'] is True and bundle.original_bytes == sum(map(len, files.values()))
        assert all(bundle.read(name) == value for name, value in files.items())
        passed('all_original_members_crc_sha_lengths_and_complete_store_index')
        config, source = audit.verify_source_binding(bundle, config_raw, build_raw, audit.sha(build_raw))
        assert config == audit.parse(config_raw) and source['scientific_core_files'] == 21
        passed('all_21_real_source_files_read_as_bytes_and_externally_bound_without_import')
        rejected(lambda:audit.verify_source_binding(bundle, config_raw, build_raw, '0'*64))
        passed('changed_external_build_receipt_digest_rejected')
        changed = audit.parse(config_raw); changed['arm'] = 'plain'
        rejected(lambda:audit.verify_source_binding(bundle, audit.canonical(changed), build_raw, audit.sha(build_raw)))
        passed('changed_config_cannot_rebind_same_source_receipt')
        bundle.close_checked()
        rejected(lambda:audit.Bundle(path, '0'*64))
        passed('whole_original_zip_digest_mismatch_rejected_before_semantic_reads')
        extra = dict(files); extra['unindexed.bin'] = b'preserved-extra'
        other = root/'extra.synthetic.zip'; other_raw = zip_bytes(extra); put(other, other_raw)
        bundle = audit.Bundle(other, audit.sha(other_raw))
        rejected(bundle.complete_manifest); bundle.close_checked()
        passed('unindexed_original_rejected_without_pruning_it')
        changed = deepcopy(files)
        listing = audit.parse(changed['ARTIFACT_MANIFEST.json'])
        listing['files'][0]['bytes'] = True
        changed['ARTIFACT_MANIFEST.json'] = audit.canonical(listing)
        other = root/'bool.synthetic.zip'; other_raw = zip_bytes(changed); put(other, other_raw)
        bundle = audit.Bundle(other, audit.sha(other_raw))
        rejected(bundle.complete_manifest); bundle.close_checked()
        passed('boolean_cannot_impersonate_integer_original_size')
        for malformed in (b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":Infinity}', b'{"x":1e999}'):
            rejected(lambda malformed=malformed:audit.parse(malformed))
        for name in ('../escape', '/absolute', 'a//b', 'a\\b', 'a\x00b'):
            rejected(lambda name=name:audit.relative(name))
        passed('ambiguous_json_nonfinite_constants_and_unsafe_names_rejected')
        bundle = audit.Bundle(path, audit.sha(raw))
        with path.open('r+b') as output:
            output.seek(-1, 2); output.write(bytes([raw[-1] ^ 1]))
        rejected(bundle.close_checked); bundle.close()
        passed('source_archive_mutation_during_audit_fails_final_full_hash')
        assert not any(name in sys.modules for name in ('torch','numpy','scipy',
            'neural_media_model','neural_media_tree','neural_media_codecs','model_bridge'))
        passed('no_neural_or_producer_import_and_no_natural_media_read')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--core-snapshot', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    destination = Path(args.output)
    if destination.exists():
        raise FileExistsError('Preserve previous qualification evidence')
    started, rows, error = time.monotonic(), [], None
    try:
        check(Path(args.core_snapshot), rows)
    except BaseException as caught:
        error = dict(type=type(caught).__name__, message=str(caught), traceback=traceback.format_exc())
    here = Path(__file__).resolve().parent
    report = dict(schema='natural-phase-independent-bundle-synthetic-qualification-v1',
        passed=error is None, checks=len(rows), results=rows, error=error,
        elapsed_seconds=time.monotonic()-started, source_code_read_as_bytes_only=True,
        natural_bank_read=False, scientific_code_executed=False,
        sources={name:dict(bytes=len((here/name).read_bytes()), sha256=audit.sha((here/name).read_bytes()))
                 for name in ('audit_bundle.py', 'qualify_bundle.py')})
    put(destination, (json.dumps(report, indent=2, sort_keys=True)+'\n').encode())
    print(json.dumps({name:report[name] for name in ('passed','checks','error','elapsed_seconds')}))
    return 0 if error is None else 1


if __name__ == '__main__':
    raise SystemExit(main())
