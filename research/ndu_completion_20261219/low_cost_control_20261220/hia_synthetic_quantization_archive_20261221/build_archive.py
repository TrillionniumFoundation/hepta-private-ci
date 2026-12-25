"""Package closed evidence; no model or native execution."""
import hashlib
import io
import json
from pathlib import Path
import tarfile
import time

ROOT = Path('/workspace/scratch/282018167c22')
REPOSITORY = ROOT / 'hepta-private-ci'
BASE = REPOSITORY / 'research/ndu_completion_20261219/low_cost_control_20261220'
OUT = ROOT / 'deliverables/Hepta_NDU_HIA_Synthetic_and_Quantization_20261221.private.tar.xz'
DIRECTORIES = '''ci_queue_review_20261221
hia_direct_codegen_review_20261221
hia_direct_actor_qualification_run_20261221
hia_direct_actor_qualification_static_review_20261221
hia_direct_actor_qualification_v2_run_20261221
hia_direct_actor_results_independent_review_20261221
hia_wrapper_v2_independent_static_review_20261221
hia_wrapper_v2_results_independent_review_20261221
hia_wrapper_v2_review_20261221
hia_wrapper_v2_root_review_20261221
quantized_actor_candidate_static_review_20261221
quantized_actor_profile_execution_20261221
quantized_actor_profiles_20261221
quantized_actor_profiles_independent_review_20261221
quantized_actor_reference_static_review_20261221
quantized_actor_source_review_20261221
raw_f64_core_independent_static_review_20261221
raw_f64_quantization_root_review_20261221'''.splitlines()
PUBLIC = '''hia_direct_actor_qualification_20261221
hia_direct_actor_qualification_results_20261221
hia_direct_actor_qualification_v2_results_20261221
hia_wrapper_v2_20261221
quantized_actor_20261221
quantized_actor_profiles_results_20261221'''.splitlines()
EXTRA = '''hia_direct_actor_qualification_exec_receipts_20261221.json
hia_direct_actor_qualification_v2_exec_receipts_20261221.json
research_delivery_review_20261221/CI_SNAPSHOT_PUBLICATION.json
research_delivery_review_20261221/HIA_SYNTHETIC_V1_RESULTS_PUBLICATION.json
research_delivery_review_20261221/QUANTIZED_PROFILE_RESULTS_PUBLICATION.json
research_delivery_review_20261221/HIA_PROFILE_CI_STATUS_PUBLICATION.json
research_delivery_review_20261221/QUANTIZED_PROFILE_AUDIT_PUBLICATION.json
research_delivery_review_20261221/HIA_SYNTHETIC_V2_RESULTS_PUBLICATION.json
research_delivery_review_20261221/V2_PROFILE_PROOF_STATUS_PUBLICATION.json'''.splitlines()


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def main():
    started = time.monotonic()
    if OUT.exists():
        raise FileExistsError(OUT)
    paths = []
    for directory in [*(ROOT / n for n in DIRECTORIES), *(BASE / n for n in PUBLIC)]:
        if not directory.is_dir():
            raise FileNotFoundError(directory)
        paths.extend(p for p in directory.rglob('*') if p.is_file())
    paths.extend(ROOT / n for n in EXTRA)
    paths.extend(BASE / 'raw_f64_quantization_20261221' / n for n in (
        'THEORY_ZH.md', 'INDEPENDENT_STATIC_REVIEW_ZH.md', 'REVIEW_BINDING.json'))
    paths.extend((REPOSITORY / 'research/ndu_completion_20261219/ci_queue_review_20261221').iterdir())
    paths.append(Path(__file__).resolve())
    paths = sorted(set(paths))
    if any(p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(ROOT) for p in paths):
        raise ValueError('Nonregular or escaped archive input')
    files = {str(p.relative_to(ROOT)): identity(p.read_bytes()) for p in paths}
    manifest = dict(schema='hepta.ndu.synthetic-and-quantization-evidence.v1', files=files,
        model_or_native_rerun=False, v1_failure_preserved=True, portable_offline_replay_claimed=False,
        compiler_checkout_required='Hepta a2bc7dd6d479ca667098b83bc4c9fcce87e92580; full checkout excluded',
        scope='Closed synthetic v1/v2, formats, independent reviews, proof and CI snapshot; real actor and scalar converter in progress excluded.')
    encoded = (json.dumps(manifest, sort_keys=True, indent=2) + '\n').encode()
    expected = dict(files)
    expected['COMPLETE_ARCHIVE_MANIFEST.json'] = identity(encoded)
    with tarfile.open(OUT, 'w:xz', format=tarfile.PAX_FORMAT) as archive:
        for name, value in expected.items():
            raw = encoded if name == 'COMPLETE_ARCHIVE_MANIFEST.json' else (ROOT / name).read_bytes()
            if identity(raw) != value:
                raise RuntimeError('Changed input: ' + name)
            info = tarfile.TarInfo(name)
            info.size, info.mode, info.mtime = len(raw), 0o644, 0
            archive.addfile(info, io.BytesIO(raw))
    with tarfile.open(OUT, 'r:xz') as archive:
        if [item.name for item in archive] != list(expected):
            raise RuntimeError('Archive member set/order mismatch')
        for name, value in expected.items():
            if identity(archive.extractfile(name).read()) != value:
                raise RuntimeError('Archive payload mismatch: ' + name)
    if any(identity((ROOT / n).read_bytes()) != v for n, v in files.items()):
        raise RuntimeError('Original changed during archival')
    receipt = dict(schema='hepta.ndu.synthetic-archive-build.v1', exit_code=0,
        archive=dict(name=OUT.name, **identity(OUT.read_bytes())), members=len(expected),
        uncompressed_bytes=sum(v['bytes'] for v in expected.values()), manifest_sha256=identity(encoded)['sha256'],
        elapsed_seconds=time.monotonic()-started, all_members_verified=True, originals_unchanged=True,
        model_or_native_rerun=False)
    with OUT.with_name(OUT.name+'.receipt.json').open('x') as stream:
        json.dump(receipt, stream, sort_keys=True, indent=2)
        stream.write('\n')
    print(json.dumps(receipt), flush=True)


if __name__ == '__main__':
    main()
