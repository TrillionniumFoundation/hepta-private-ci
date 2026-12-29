"""Verify the fixed official FSDD archive and prepare the approved private subset."""
import hashlib
import importlib.util
import json
from pathlib import Path
import time
import zipfile

SOURCE = Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/natural_inputs/speech_reconstruction')
PRIVATE = Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/private-inputs/fsdd-20261229-v3')
ARCHIVE_SHA = 'beaca4fb849cad13103b2cffba913b3d7fdb5f15222da4ddd07187b3c38a757a'
CANDIDATE_SHA = '9bf7ba680434dbfe4f0efba3efaae4e0d2c7b672da1493afd8383ad52b0356b8'
FETCH_SHA = '9e1d5a8e077139e5d7fa4307b7eb92925a9e0272b734d0ebbb23e23a1eea9cdb'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def main():
    started = time.monotonic()
    candidate_path = SOURCE / 'SPEECH_SOURCE_CANDIDATE.json'
    assert digest(candidate_path) == CANDIDATE_SHA
    candidate = json.loads(candidate_path.read_bytes())
    for name, item in candidate['files'].items():
        path = SOURCE / name
        assert not path.is_symlink() and path.stat().st_size == item['bytes']
        assert digest(path) == item['sha256'], name
    assert digest(PRIVATE / 'FETCH_RECEIPT.json') == FETCH_SHA
    source_zip = PRIVATE / 'fsdd_26eb9aaf.zip'
    assert source_zip.stat().st_size == 16628041 and digest(source_zip) == ARCHIVE_SHA
    output_dir = PRIVATE / 'prepared_subset_v1'
    output_dir.mkdir(exist_ok=False)
    spec = importlib.util.spec_from_file_location('frozen_speech_data_prepare', SOURCE / 'speech_data.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    prep_started = time.monotonic()
    subset_path = output_dir / 'fsdd_subset.zip'
    prepared = module.prepare(source_zip, ARCHIVE_SHA, subset_path)
    preparation_seconds = time.monotonic() - prep_started
    (output_dir / 'PREPARE_RESULT.json').write_bytes(canonical(prepared))
    (output_dir / 'SUBSET_MANIFEST.json').write_bytes(canonical(prepared['manifest']))
    verify_started = time.monotonic()
    manifest, payloads = module.load_subset(subset_path, prepared['archive_sha256'])
    assert canonical(manifest) == canonical(prepared['manifest'])
    names = [set(row['filename'] for row in manifest['splits'][split]['records']) for split in module.COUNTS]
    assert len(set.union(*names)) == 384 and all(not (names[i] & names[j]) for i in range(3) for j in range(i))
    with zipfile.ZipFile(subset_path) as archive:
        assert archive.testzip() is None and len(archive.infolist()) == 12
        assert archive.read('manifest.json') == canonical(manifest)
    assert manifest['all_3000_source_git_blobs_and_pcm_headers_verified'] is True
    assert digest(source_zip) == ARCHIVE_SHA
    assert digest(candidate_path) == CANDIDATE_SHA
    assert all(digest(SOURCE / name) == item['sha256'] for name, item in candidate['files'].items())
    summary = {split: {key: value for key, value in record.items() if key not in ('records', 'files')}
               for split, record in manifest['splits'].items()}
    for split, record in manifest['splits'].items():
        summary[split].update(first_filename=record['records'][0]['filename'], last_filename=record['records'][-1]['filename'])
    receipt = dict(schema='hepta.fsdd-approved-private-subset-readback.v1', passed=True,
        scientific_training_executed=False, source_candidate_sha256=CANDIDATE_SHA,
        source_preparer_sha256=digest(SOURCE / 'speech_data.py'), driver_sha256=digest(__file__),
        original_fetch_receipt_sha256=FETCH_SHA, original_archive_sha256=ARCHIVE_SHA,
        all_3000_source_git_blobs_and_pcm_headers_verified=True, complete_crc_verified=True,
        canonical_manifest_roundtrip_equal=True, speaker_disjoint=True, split_recordings_disjoint=True,
        all_frozen_sources_unchanged=True, fixed_subset_selection_unchanged=True,
        subset_path=str(subset_path), subset_bytes=prepared['archive_bytes'], subset_sha256=prepared['archive_sha256'],
        license_name='CC-BY-SA-4.0', is_private=True, source_min_samples=manifest['full_source_min_samples'],
        source_max_samples=manifest['full_source_max_samples'], source_valid_samples=manifest['full_source_valid_samples'],
        split_summary=summary, prepare_result_sha256=digest(output_dir / 'PREPARE_RESULT.json'),
        subset_manifest_sha256=digest(output_dir / 'SUBSET_MANIFEST.json'), preparation_seconds=preparation_seconds,
        readback_seconds=time.monotonic()-verify_started, total_seconds=time.monotonic()-started)
    receipt_path = output_dir / 'PREPARE_READBACK_RECEIPT.json'
    receipt_path.write_bytes(canonical(receipt))
    print(json.dumps(dict(receipt_path=str(receipt_path), receipt_sha256=digest(receipt_path), receipt=receipt), sort_keys=True))


if __name__ == '__main__':
    main()
