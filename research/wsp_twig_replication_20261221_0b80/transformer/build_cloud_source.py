"""Pure source packaging; does not import Twig, NumPy, or run a model."""
import ast
import base64
import hashlib
import json
from pathlib import Path
import zlib

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'source'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False) + '\n').encode()


def write_new(path, data):
    with path.open('xb') as stream:
        stream.write(data)


manifest_raw = (HERE / 'INPUT_MANIFEST.json').read_bytes()
manifest = json.loads(manifest_raw)
science = (HERE / 'run_transformer_once.py').read_bytes()
ast.parse(science)
protocol = dict(
    schema='hepta.twig.transformer-rebuild.protocol.v1', status='FROZEN_SINGLE_EXECUTION',
    preparation_revision=3, prior_unexecuted_revision='../transformer_preparation',
    upstream_repository='https://github.com/k-oconnor/WSPL',
    upstream_commit='a6136debe19d6bb1dc52828bebac1597322370e2',
    source_sha256=sha(science), input_manifest_sha256=sha(manifest_raw),
    input_files=71, input_bytes=349841,
    execution_key='wsp0b80-twig-transformer-rog-execute-v1',
    route=dict(provider='hepta-runtime-operator', host='rog', accelerator='cpu', public_inline_source=True,
               executable='/usr/bin/python3', operator_cpu_quota_percent=100,
               operator_memory_max_bytes=1 << 30, operator_timeout_seconds=240,
               colab_prior_request='wsp0b80-twig-transformer-rebuild-compatible-v1',
               colab_terminal='REJECTED/COLAB_RUNTIME_NOT_TASK_OWNED/not_dispatched',
               prior_runtime_and_kernel_submit_attempts=0,
               kaggle_evaluation_job='1a29bcd0531-d253-7892', kaggle_all_three='HTTP_ERROR',
               environment_read_job='1a29bccf07b-d253-788d',
               private_archive=False, source_utf8_max_bytes=262144, account_rotation=False, retries=0),
    resource_limits=dict(cpu_affinity_count=1, cpu_soft_seconds=175, cpu_hard_seconds=180,
                         same_pid_includes_bootstrap=True, total_inner_wall_seconds=210,
                         address_space_bytes=1 << 30, file_bytes=2 << 20, open_files=64,
                         maximum_log_bytes=512 << 10, maximum_log_events=1024,
                         logical_output_bytes=1536 << 10, physical_output_bytes_including_zip=3 << 20,
                         aggregate_output_bounds_checked_before_writes=True,
                         archive_and_parent_fsync=True, terminal_stdout_post_fsync_cpu_wall=True,
                         niceness=15),
    thread_environment={k:'1' for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS',
                                      'NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS')},
    compatible_environment=dict(python_min_inclusive='3.11', python_max_exclusive='3.15',
                                required_python='3.14.4', required_numpy='2.3.5',
                                numpy_min_inclusive='1.26.4', numpy_max_exclusive='3.0.0',
                                author_numpy_pin='1.26.4', byte_order='little',
                                version_range_is_not_a_claim_of_all_versions_tested=True,
                                golden_hash_gate_never_relaxed=True),
    scientific_contract=dict(original_replay_main_calls=1, original_source_files_unchanged=True,
                             programs=46, initial_plan_calls=46, apply_calls=46, replay_plan_calls=46,
                             physical_plan_calls=92, original_bank_calls=143,
                             expected_published_identities=51, keep_decisions=5, parameter_words=1479938,
                             expected_numeric_nonzero=38011, expected_arrays=26,
                             final_lossless_sparse_words_roundtrip=True, signed_zero_preserved=True,
                             original_source_trajectory_only=True, rejected_turn_13_not_reconstructed=True),
    expected_final_artifact_sha256='196c9b6c4e598830d889d2c12190a4a888a1595d33facb027d00ba02210b69ea',
    excluded_work=dict(game_inference=0, game_rollouts=0, author_llm_calls=0, gradient_steps=0,
                       optimizer_steps=0, training=0, new_data=0, package_installs=0, SMT_calls=0),
    output_artifact='TWIG_TRANSFORMER_REBUILD_OUTPUTS.zip',
    claim_scope='Current pinned upstream compiler rebuilds public weight-bank trajectory; no independent Go quality reproduction or model-semantic proof.',
    failure_policy='Retain original identity and all partial evidence; no automatic repeat, account rotation, or criterion change.')
protocol_raw = canonical(protocol)
files = {'run_transformer_once.py':science, 'PROTOCOL.json':protocol_raw,
         'inputs/INPUT_MANIFEST.json':manifest_raw}
for entry in manifest['files']:
    raw = (SOURCE / entry['path']).read_bytes()
    assert len(raw) == entry['bytes'] and sha(raw) == entry['sha256']
    files['inputs/' + entry['path']] = raw
assert len(files) == 74 and sum(map(len, files.values())) <= 512 << 10
payload = canonical(dict(schema='hepta.twig.cloud-fixed-payload.v1',
                         files=[dict(path=name, bytes=len(raw), sha256=sha(raw),
                                     base64=base64.b64encode(raw).decode()) for name, raw in sorted(files.items())]))
assert len(payload) <= 768 << 10
compressed = zlib.compress(payload, 9)
assert len(compressed) <= 180 << 10
template = (HERE / 'cloud_bootstrap.py.in').read_text()
for old,new in [('__PAYLOAD_SHA256__',sha(payload)), ('__COMPRESSED_PAYLOAD_SHA256__',sha(compressed)),
                ('__PAYLOAD_BASE64__',base64.b64encode(compressed).decode()), ('__PROTOCOL_SHA256__',sha(protocol_raw))]:
    assert template.count(old) == 1
    template = template.replace(old,new)
cloud = template.encode()
assert len(cloud) <= 262144
ast.parse(cloud)
decoded = json.loads(zlib.decompress(base64.b64decode(base64.b64encode(compressed))))
assert decoded == json.loads(payload)
receipt = dict(schema='hepta.twig.public-payload.build.v1', scientific_executions=0,
               source_files=len(files), decoded_file_bytes=sum(map(len,files.values())),
               payload_bytes=len(payload), payload_sha256=sha(payload),
               compressed_bytes=len(compressed), compressed_sha256=sha(compressed),
               protocol_sha256=sha(protocol_raw), wrapper_sha256=sha(science),
               input_manifest_sha256=sha(manifest_raw), cloud_source_bytes=len(cloud),
               cloud_source_sha256=sha(cloud), embedded_all_file_roundtrip=True)
write_new(HERE / 'PROTOCOL.json',protocol_raw)
write_new(HERE / 'cloud_entry.py',cloud)
write_new(HERE / 'PAYLOAD_BUILD_RECEIPT.json',canonical(receipt))
print(json.dumps(receipt,sort_keys=True))
