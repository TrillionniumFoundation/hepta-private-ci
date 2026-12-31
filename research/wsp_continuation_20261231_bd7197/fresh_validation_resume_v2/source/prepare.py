"""Freeze exact restored bytes and adapter sources without importing science."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
from common import *


def prepare(original_root, output):
    original_root, output = Path(original_root).resolve(), Path(output).resolve()
    own = Path(__file__).resolve().parent
    r = read_json(original_root / 'original_metadata/RECOVERY_INPUTS.LOCAL.json')
    p = read_json(original_root / 'inputs/PREFIX_ADMISSION.json')
    if digest(original_root / 'original_metadata/RECOVERY_INPUTS.LOCAL.json') != 'af46271564ba9d63397218ecb41ebc0eedd2b26defb082a1183e5c9046883c0d':
        raise ValueError('Original recovery metadata changed')
    expected = {original_root / 'source' / k: v for k, v in r['original_source_sha256'].items()}
    expected[original_root / 'source/tools/hcsn/posterior_nonnegative_validation_20261231_bd7197/SOURCE_FREEZE.json'] = ORIGINAL_FREEZE
    expected.update({original_root / 'inputs' / k: v for k, v in r['original_field_asset_sha256'].items()})
    for k, item in r['assets'].items():
        path = (original_root / 'original_failed/FRESH_POSITIVE_VALIDATION_V1.zip' if k == 'failed_artifact'
                else original_root / 'inputs' / Path(item['path']).name)
        expected[path] = item['sha256']
        if path.stat().st_size != item['bytes']:
            raise ValueError('Original asset size changed')
    expected[original_root / 'original_metadata/RECOVERY_INPUTS.LOCAL.json'] = 'af46271564ba9d63397218ecb41ebc0eedd2b26defb082a1183e5c9046883c0d'
    for path, sha in expected.items():
        if digest(path) != sha:
            raise ValueError('Original bytes changed: ' + str(path))
    for name in OWN_FILES:
        path = own / name
        expected[path] = digest(path)
    timeout = Path('/usr/bin/timeout')
    expected[timeout] = digest(timeout)
    if expected[timeout] != '6ca1891dfc0b05d7680770c2884c0391b92467c7bb6500a5c84677e6481739f1':
        raise ValueError('Previously qualified GNU timeout binary changed')
    if p['prefix_rows'] != 1472 or p['actual_core_bound'] != {'lower':239556,'upper':239752,'directly_stored_row_lower':239360}:
        raise ValueError('Frozen prefix accounting changed')
    failed = read_json(original_root / 'inputs/FROZEN_EXECUTION_IDENTITY.json')
    if failed['status'] != 'failed' or failed['counts_finalized'] or failed['wrapper_seconds'] != 240.11971519999497:
        raise ValueError('The original timeout must remain failed')
    f = dict(schema='hepta.fresh-continuation-freeze.bd7197.v2', execution_id=EXECUTION_ID,
        frozen_utc=datetime.now(timezone.utc).isoformat(), original_root=str(original_root), source_root=str(original_root/'source'),
        adapter_root=str(own), output_root=str(output.parent/'actual_once'),
        artifact_path=str(output.parent/'CONTINUATION_V2_FULL_EVIDENCE.zip'), original_source_freeze_sha256=ORIGINAL_FREEZE,
        original_scientific_source_files_unchanged=29, original_transport_source_also_retained=True,
        bound_files=[dict(path=str(path),bytes=path.stat().st_size,sha256=sha) for path,sha in sorted(expected.items())],
        environment=environment(), suffix=dict(scenario_index=5,pair_start=96,pair_stop=128,mirrors=[1,-1],episodes=64),
        budgets=dict(main_and_cold_seconds=60,checker_seconds=59,new_scientific_seconds=119,
            original_scientific_seconds=failed['wrapper_seconds'],total_original_scientific_seconds_maximum=360,
            outer_seconds=170,finalization_reserve_seconds=10,cpu_count=1,wrapper_address_space_bytes=67108864,
            worker_address_space_bytes=1006632960,artifact_bytes_maximum=33554432),
        expected_additional_counts=dict(core_calls=12674,main_core_calls=12544,cold_core_calls=130,
            float_bank_updates=6208,float_hypothesis_updates=74496,main_histories=64,cold_histories=1,
            checker_deterministic_generator_replays=1536,checker_integer_reference_histories=1536),
        expected_unique_panel=dict(core_calls=252034,float_bank_updates=122944,float_hypothesis_updates=1475328,episodes=1536,independent_pairs=768),
        cumulative_core_bounds=dict(lower=252230,upper=252426),
        lost_unexecuted_v1_adapter=dict(own_source_sha256=r['own_source_sha256'],
            owner_sha256='fec81a29397fa6e048035a6e05b50a66ed6785827067871900abe9600f6851d6',
            reason='Conversation scratch directory disappeared after first resume inventory; source bytes unavailable. This v2 adapter has a new source identity.'),
        field_selection=False,new_candidates=0,production_writes=0,
        projection_is_not_physical_receipt=True,original_failure_preserved=True,scientific_dispatches_at_freeze=0)
    durable_json(output, f, exclusive=True)
    check_freeze(output, digest(output))
    print(json.dumps(dict(path=str(output),sha256=digest(output),bound_files=len(f['bound_files']),science_calls=0)))


if __name__ == '__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--original-root',required=True)
    ap.add_argument('--output',required=True)
    a=ap.parse_args();prepare(a.original_root,a.output)
