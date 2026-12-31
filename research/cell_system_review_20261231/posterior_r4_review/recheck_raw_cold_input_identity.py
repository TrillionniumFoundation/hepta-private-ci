"""Read existing R4 artifact bytes and check identities; never import repository code.

Usage:
    python recheck_raw_cold_input_identity.py --archive /path/to/POSTERIOR_VALIDATION_V1.zip

The Git blob identities below were obtained through authenticated GitHub reads at
fixed commits. The archive is read in place; only this supplement's JSON/Markdown
are written, to this script's directory or --output-directory.
"""
from pathlib import Path
import argparse
import ast
import gzip
import hashlib
import io
import json
import platform
import zipfile
import numpy as np

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--archive', type=Path, required=True)
parser.add_argument('--output-directory', type=Path, default=Path(__file__).resolve().parent)
args = parser.parse_args()
OUT = args.output_directory
ARCHIVE = args.archive
META = json.loads(r'''{
  "repository": "TrillionniumFoundation/hepta-private-ci",
  "result_commit": "c5623ed32d7597f9e06e07064596ab5c579cc114",
  "source_commit": "93a45fc0561cd4c958dfc37cf56e2a69123aa64d",
  "archive": {
    "path": "tools/hcsn/posterior_validation_20261230_r4/results/POSTERIOR_VALIDATION_V1.zip",
    "git_blob": "5f535e6511b79bc113f131264d9b1ba066a22094",
    "url": "https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5623ed32d7597f9e06e07064596ab5c579cc114/tools/hcsn/posterior_validation_20261230_r4/results/POSTERIOR_VALIDATION_V1.zip"
  },
  "own_sources": [
    {
      "path": "tools/hcsn/posterior_validation_20261230_r4/__init__.py",
      "ref": "93a45fc0561cd4c958dfc37cf56e2a69123aa64d",
      "git_blob": "221ce25f6511c1164e56df44f3aff317d8b88bf9",
      "url": "https://github.com/TrillionniumFoundation/hepta-private-ci/blob/93a45fc0561cd4c958dfc37cf56e2a69123aa64d/tools/hcsn/posterior_validation_20261230_r4/__init__.py"
    },
    {
      "path": "tools/hcsn/posterior_validation_20261230_r4/contract.py",
      "ref": "93a45fc0561cd4c958dfc37cf56e2a69123aa64d",
      "git_blob": "28db3748d48f2669de7ad006f31d31dd0965be20",
      "url": "https://github.com/TrillionniumFoundation/hepta-private-ci/blob/93a45fc0561cd4c958dfc37cf56e2a69123aa64d/tools/hcsn/posterior_validation_20261230_r4/contract.py"
    },
    {
      "path": "tools/hcsn/posterior_validation_20261230_r4/run.py",
      "ref": "93a45fc0561cd4c958dfc37cf56e2a69123aa64d",
      "git_blob": "1266d8e830372236b1c1e6a1abb4957d6346afad",
      "url": "https://github.com/TrillionniumFoundation/hepta-private-ci/blob/93a45fc0561cd4c958dfc37cf56e2a69123aa64d/tools/hcsn/posterior_validation_20261230_r4/run.py"
    },
    {
      "path": "tools/hcsn/posterior_validation_20261230_r4/verify.py",
      "ref": "93a45fc0561cd4c958dfc37cf56e2a69123aa64d",
      "git_blob": "2d486d4d2274ec9ce1eb01b9a1e3b2207dd46be6",
      "url": "https://github.com/TrillionniumFoundation/hepta-private-ci/blob/93a45fc0561cd4c958dfc37cf56e2a69123aa64d/tools/hcsn/posterior_validation_20261230_r4/verify.py"
    },
    {
      "path": "tools/hcsn/posterior_validation_20261230_r4/execute.py",
      "ref": "93a45fc0561cd4c958dfc37cf56e2a69123aa64d",
      "git_blob": "b8afb4a344486fd8c7f0ab1a94b3d002845c45b3",
      "url": "https://github.com/TrillionniumFoundation/hepta-private-ci/blob/93a45fc0561cd4c958dfc37cf56e2a69123aa64d/tools/hcsn/posterior_validation_20261230_r4/execute.py"
    },
    {
      "path": "tools/hcsn/posterior_validation_20261230_r4/PROTOCOL_ZH.md",
      "ref": "93a45fc0561cd4c958dfc37cf56e2a69123aa64d",
      "git_blob": "fc3456623bfafb259d4d01acc3b827d14493b515",
      "url": "https://github.com/TrillionniumFoundation/hepta-private-ci/blob/93a45fc0561cd4c958dfc37cf56e2a69123aa64d/tools/hcsn/posterior_validation_20261230_r4/PROTOCOL_ZH.md"
    },
    {
      "path": "tools/hcsn/posterior_validation_20261230_r4/SOURCE_MANIFEST.json",
      "ref": "93a45fc0561cd4c958dfc37cf56e2a69123aa64d",
      "git_blob": "64f08d278fb30838f8342763538e80fff05f0734",
      "url": "https://github.com/TrillionniumFoundation/hepta-private-ci/blob/93a45fc0561cd4c958dfc37cf56e2a69123aa64d/tools/hcsn/posterior_validation_20261230_r4/SOURCE_MANIFEST.json"
    }
  ],
  "external_results": [
    {
      "name": "EXECUTION_IDENTITY.json",
      "path": "tools/hcsn/posterior_validation_20261230_r4/results/EXECUTION_IDENTITY.json",
      "git_blob": "22ffb035a3d7c758d791e0f910f0796443f8400f",
      "url": "https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5623ed32d7597f9e06e07064596ab5c579cc114/tools/hcsn/posterior_validation_20261230_r4/results/EXECUTION_IDENTITY.json"
    },
    {
      "name": "INDEPENDENT_CHECK.json",
      "path": "tools/hcsn/posterior_validation_20261230_r4/results/INDEPENDENT_CHECK.json",
      "git_blob": "ef895cd08830de26dac3c8a82efbf2d2fbe37a54",
      "url": "https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5623ed32d7597f9e06e07064596ab5c579cc114/tools/hcsn/posterior_validation_20261230_r4/results/INDEPENDENT_CHECK.json"
    }
  ]
}''')
PREFIX = 'tools/hcsn/posterior_validation_20261230_r4/'
EXPECTED_SHA256 = '72f2f01c5d18858c06842d2cd09d59d456af14c2beca1b7d7be5e138efaf395c'
EXPECTED_SOURCE = '93a45fc0561cd4c958dfc37cf56e2a69123aa64d'
OLD_VERIFY_SHA256 = '0c6ecedd476b923aef1f1a61ae225bfdd136fcce693d727595492dfda2bb3da8'

def sha256(raw):
    return hashlib.sha256(raw).hexdigest()

def git_blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()

checks = []
def check(name, condition):
    checks.append({'check': name, 'pass': bool(condition)})

raw_archive = ARCHIVE.read_bytes()
check('archive_size', len(raw_archive) == 1566730)
check('archive_sha256', sha256(raw_archive) == EXPECTED_SHA256)
check('archive_git_blob_at_published_result_commit', git_blob(raw_archive) == META['archive']['git_blob'])

with zipfile.ZipFile(io.BytesIO(raw_archive)) as z:
    names = z.namelist()
    check('archive_has_no_duplicate_member_names', len(names) == len(set(names)))
    identity = json.loads(z.read('results/EXECUTION_IDENTITY.json'))
    independent = json.loads(z.read('results/INDEPENDENT_CHECK.json'))
    result_raw = z.read('results/science/RESULTS.json')
    result = json.loads(result_raw)
    cold_raw = z.read('results/science/COLD_RESULT.json')
    cold = json.loads(cold_raw)
    manifest = json.loads(z.read('sources/' + PREFIX + 'SOURCE_MANIFEST.json'))
    for item in META['external_results']:
        check('published_result_blob:' + item['name'], git_blob(z.read('results/' + item['name'])) == item['git_blob'])

    contract_ast = ast.parse(z.read('sources/' + PREFIX + 'contract.py').decode())
    scenario_node = next(n for n in contract_ast.body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'SCENARIOS' for t in n.targets))
    first_scenario = ast.literal_eval(scenario_node.value)[0]
    check('frozen_first_scenario_shape_bound', first_scenario[0] == 'static_iid' and first_scenario[2] == 64)

    with gzip.GzipFile(fileobj=io.BytesIO(z.read('results/science/EPISODES.jsonl.gz'))) as records:
        first_line = records.readline()
    row = json.loads(first_line)
    input_raw = z.read('results/science/COLD_INPUTS.npy')
    input_stream = io.BytesIO(input_raw)
    inputs = np.load(input_stream, allow_pickle=False)
    data_sha256 = sha256(inputs.tobytes(order='C'))
    check('cold_input_dtype_is_little_endian_float64', inputs.dtype == np.dtype('<f8') and inputs.dtype.str == '<f8')
    check('cold_input_shape_matches_frozen_first_scenario', inputs.shape == (first_scenario[2], 32))
    check('cold_input_c_contiguous', inputs.flags.c_contiguous)
    check('cold_input_no_trailing_npy_bytes', input_stream.tell() == len(input_raw))
    check('first_stored_episode_is_registered_cold_source_row', row['scenario'] == first_scenario[0] and row['scenario_index'] == 0 and row['pair'] == 0 and row['mirror'] == 1 and row['row_id'] == 2 * row['seed'] + int(row['mirror'] == -1))
    check('raw_input_hash_matches_cold_input_sha256', data_sha256 == cold['input_sha256'])
    check('raw_input_hash_matches_first_stored_episode_observation_sha256', data_sha256 == row['observation_input_f64le_sha256'])
    check('three_way_input_identity', data_sha256 == cold['input_sha256'] == row['observation_input_f64le_sha256'])

    for name, obj in [('execution_identity', identity), ('independent_check', independent), ('science_results', result)]:
        check(name + ':source_commit', obj['source_commit'] == EXPECTED_SOURCE)
    check('science_execution_id_binding', identity['science_execution_id'] == independent['science_execution_id'] == result['execution_id'])
    check('independent_check_names_archived_result_bytes', independent['result_sha256'] == sha256(result_raw))
    check('cold_and_science_source_hash_maps_equal', cold['source_sha256'] == result['source_sha256'])

    own = []
    for item in META['own_sources']:
        raw = z.read('sources/' + item['path'])
        actual = sha256(raw)
        same_git_blob = git_blob(raw) == item['git_blob']
        recorded_hashes = [identity['source_sha256'][item['path']], cold['source_sha256'][item['path']], result['source_sha256'][item['path']]]
        same_recorded = all(actual == x for x in recorded_hashes)
        check('own_source_git_blob:' + item['path'], same_git_blob)
        check('own_source_recorded_sha256:' + item['path'], same_recorded)
        own.append({**item, 'bytes': len(raw), 'sha256': actual, 'git_blob_match': same_git_blob, 'all_recorded_sha256_match': same_recorded})
    check('own_source_set_is_complete', set(x['path'] for x in META['own_sources']) == {PREFIX + name for name in manifest['own_sources']})

    dependencies = []
    for item in manifest['dependencies']:
        raw = z.read('sources/' + item['path'])
        actual = sha256(raw)
        ok = actual == item['sha256'] == cold['source_sha256'][item['path']] == result['source_sha256'][item['path']]
        ok = ok and git_blob(raw) == item['git_blob'] and ('bytes' not in item or len(raw) == item['bytes'])
        check('manifest_dependency_identity:' + item['path'], ok)
        dependencies.append({'path': item['path'], 'manifest_commit': item['commit'], 'git_blob': git_blob(raw), 'sha256': actual, 'bytes': len(raw), 'matches_published_manifest_and_result_records': ok})
    check('recorded_source_set_is_exactly_7_own_plus_20_dependencies', set(cold['source_sha256']) == {x['path'] for x in own + dependencies} and len(own) == 7 and len(dependencies) == 20)

    field_hashes = {name: sha256(z.read(name)) for name in ['results/INPUT_FIELDS.npz', 'results/science/FROZEN_FIELDS.npz']}
    check('archived_field_bytes_and_all_recorded_field_ids', len(set([*field_hashes.values(), manifest['field_archive_sha256'], identity['field_archive_sha256'], independent['field_archive_sha256'], result['field_archive_sha256'], cold['field_archive_sha256']])) == 1)
    old_verify_raw = z.read('sources/' + PREFIX + 'verify.py')
    check('archived_verifier_is_known_original_before_cold_binding_fix', sha256(old_verify_raw) == OLD_VERIFY_SHA256)

check('archive_unchanged_after_read_only_check', sha256(ARCHIVE.read_bytes()) == EXPECTED_SHA256)
passed = all(x['pass'] for x in checks)
report = {
    'schema': 'hepta.audit.posterior-r4-raw-cold-input-identity-recheck.v1',
    'audit_date_client_context': '2026-12-31',
    'status': 'pass' if passed else 'fail',
    'scope': 'Read existing archive bytes, NPY shape/dtype and C-order numeric bytes; compare three stored input identities and source provenance. No scientific verification rerun.',
    'scientific_calls': {'model_calls': 0, 'core_calls': 0, 'filter_updates': 0, 'generator_replays': 0, 'new_seed_generation': 0, 'optimizer_calls': 0, 'original_verify_invocations': 0, 'provider_requests': 0},
    'method': {'loaded_code': 'Python standard library and numpy only; repository Python files read as data, contract SCENARIOS parsed with ast.literal_eval', 'np_load_allow_pickle': False, 'array_hash_encoding': 'all float64 little-endian coordinates, ndarray.tobytes(order="C")', 'first_episode_read': 'first raw line of gzip EPISODES.jsonl.gz; no generator invoked', 'python': platform.python_version(), 'numpy': np.__version__, 'review_script_path': 'research/cell_system_review_20261231/posterior_r4_review/recheck_raw_cold_input_identity.py', 'review_script_sha256': sha256(Path(__file__).read_bytes()), 'reproduce': 'python recheck_raw_cold_input_identity.py --archive /path/to/POSTERIOR_VALIDATION_V1.zip --output-directory /path/to/supplement-output'},
    'archive': {**META['archive'], 'result_commit': META['result_commit'], 'bytes': len(raw_archive), 'sha256': sha256(raw_archive), 'original_artifact_preserved': True},
    'cold_input': {'member': 'results/science/COLD_INPUTS.npy', 'npy_file_bytes': len(input_raw), 'npy_file_sha256': sha256(input_raw), 'dtype': inputs.dtype.str, 'shape': list(inputs.shape), 'c_contiguous': bool(inputs.flags.c_contiguous), 'numeric_bytes': inputs.nbytes, 'c_order_numeric_sha256': data_sha256, 'cold_result_input_sha256': cold['input_sha256'], 'first_episode_observation_input_f64le_sha256': row['observation_input_f64le_sha256'], 'three_way_identity_match': data_sha256 == cold['input_sha256'] == row['observation_input_f64le_sha256']},
    'first_stored_episode': {k: row[k] for k in ['scenario', 'scenario_index', 'pair', 'seed', 'mirror', 'row_id']},
    'record_identities': {'execution_id': identity['execution_id'], 'science_execution_id': result['execution_id'], 'independent_check_execution_id': independent['execution_id'], 'source_commit': EXPECTED_SOURCE, 'provider_recorded_in_archived_execution_identity': identity['provider'], 'provider_identity_verified_live': False, 'results_json_sha256': sha256(result_raw), 'cold_result_json_sha256': sha256(cold_raw)},
    'source_binding': {'own_sources_fetched_at_fixed_commit': own, 'dependency_check_basis': 'Archived bytes versus the exact SOURCE_MANIFEST blob independently fetched at source_commit; dependency paths were not separately fetched during this supplement', 'dependencies': dependencies, 'archived_field_sha256': field_hashes, 'field_source_commit_recorded_in_manifest': manifest['field_source_commit'], 'field_source_path_recorded_in_manifest': manifest['field_source_path'], 'recorded_cold_source_unchanged': cold['source_unchanged']},
    'original_checker': {'sha256': sha256(old_verify_raw), 'git_blob': git_blob(old_verify_raw), 'contains_babf43_four_line_cold_identity_fix': False, 'original_checker_rerun': False},
    'checks': checks,
    'supplemental_review_correction': {'initial_metadata_assertion': 'Incorrectly assumed row_id == 0 for the first row; this was an added reviewer assertion, not a scientific protocol condition', 'frozen_run_py_rule': 'row_id = 2 * seed + int(mirror == -1)', 'observed_row_id': row['row_id'], 'correction': 'Use the original frozen row-id rule and print the observed row_id; original artifact and requested three-way input-binding checks are unchanged', 'initial_supplement_json_sha256': '647cdd9258ada38c747a13301105dc97611c82f5b6245a530102a86089c5ccd5', 'scientific_calls_in_both_supplemental_reads': 0},
    'limits': ['This binds existing stored inputs, digests, artifact bytes and source identities; it does not re-execute the historical cold worker or inspect a live provider.', 'No model/filter/oracle/scientific checker or new observations are executed; no scientific qualification result is changed.', 'The existing old checker result is preserved. This supplement closes its omitted input-identity check for this specific archived artifact only.'],
}
OUT.mkdir(parents=True, exist_ok=True)
json_path = OUT / 'RAW_COLD_INPUT_IDENTITY_RECHECK.json'
json_bytes = (json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode()
json_path.write_bytes(json_bytes)
md = f'''# R4 已发布原始冷输入身份补检

**结果：{'通过' if passed else '失败'}。** 本次直接读取固定提交 `{META['result_commit']}` 的原始 `POSTERIOR_VALIDATION_V1.zip`，没有依据报告代替原件。ZIP 为 {len(raw_archive):,} 字节，SHA256 为 `{sha256(raw_archive)}`，Git blob 为 `{git_blob(raw_archive)}`，读取前后均保持一致。

## 三方绑定

| 检查对象 | 实际结果 |
|---|---|
| `COLD_INPUTS.npy` dtype | `<f8`，小端 float64 |
| shape | `(64, 32)`，与冻结合同首个 `static_iid` 场景长度一致 |
| 数值字节 | 全部 32 坐标，C 顺序，共 {inputs.nbytes:,} 字节 |
| 原始数组 C 字节 SHA256 | `{data_sha256}` |
| `COLD_RESULT.json` 的 `input_sha256` | 与上述摘要相同 |
| `EPISODES.jsonl.gz` 第一行的 `observation_input_f64le_sha256` | 与上述摘要相同 |

第一行的既有身份为 `scenario=static_iid`、`scenario_index=0`、`pair=0`、`mirror=1`、`row_id={row['row_id']}`、`seed={row['seed']}`。`row_id` 按冻结 `run.py` 的 `2*seed+int(mirror==-1)` 规则核对。这里只读取已存储的 seed 数值，没有调用任何生成器。NPY 文件为 {len(input_raw):,} 字节、C 连续，`allow_pickle=False`，没有额外尾随字节。校验覆盖全部数值坐标，包含模型投影可能没有使用的坐标。

## 来源绑定

原执行、独立检查与科学结果均记录源提交 `{EXPECTED_SOURCE}`，科学 execution ID 为 `{result['execution_id']}`。归档中的 **7 份 R4 自有源码**逐项计算 Git blob，与该固定提交独立获取的 blob 身份一致；其 SHA256 同时匹配原 execution、cold 和 science 记录。**20 份依赖**逐项匹配该已核实 SOURCE_MANIFEST 的 SHA256、Git blob 与可用字节数，并匹配 cold/science 的来源记录；本次没有另行读取这些依赖的远端历史提交。

归档的两份字段 NPZ 原始字节摘要均为 `{manifest['field_archive_sha256']}`，与 manifest 及 execution/cold/science/checker 记录一致。本补检不执行字段模型。归档内的 execution identity 与 independent check 原始文件，也分别匹配结果提交公开保存的 Git blobs。

原归档验证器 SHA256 为 `{sha256(old_verify_raw)}`，确为未含 `babf43` 四行输入绑定修复的原版本。它的输出保持原样；本文件是对**这一份已经发布的原始存储输入**追加的独立补检。

## 执行边界

本次 **模型调用=0、core 调用=0、filter 更新=0、生成器重放=0、新 seed 生成=0、优化器调用=0、原 `verify.py` 调用=0、provider 请求=0**。仅运行标准库和 NumPy 的归档读取、NPY 解码与摘要比较；仓库 Python 源码仅作为数据读取，合同常量用 AST 字面量解析。

该补检确认存储输入与两处摘要的身份一致，不能替代历史冷进程的再次执行或 provider 现场审查，也不改变原科学判定或有限样本资格结果。完整逐项证据保存在 `RAW_COLD_INPUT_IDENTITY_RECHECK.json`，SHA256 `{sha256(json_bytes)}`。完整纯读取脚本保存在 `recheck_raw_cold_input_identity.py`，SHA256 `{sha256(Path(__file__).read_bytes())}`；固定 Git 检索身份内嵌，不依赖临时元数据文件。可使用 `python recheck_raw_cold_input_identity.py --archive /path/to/POSTERIOR_VALIDATION_V1.zip --output-directory /path/to/supplement-output` 复核。

原件：[固定结果 ZIP]({META['archive']['url']})；来源：[固定源 manifest](https://github.com/{META['repository']}/blob/{EXPECTED_SOURCE}/{PREFIX}SOURCE_MANIFEST.json)。
'''
md_path = OUT / 'RAW_COLD_INPUT_IDENTITY_RECHECK_ZH.md'
md_path.write_text(md)
print(json.dumps({'status': report['status'], 'check_count': len(checks), 'failed_checks': [x for x in checks if not x['pass']], 'scientific_calls': report['scientific_calls'], 'files': [{'path': str(p), 'bytes': p.stat().st_size, 'sha256': sha256(p.read_bytes()), 'git_blob': git_blob(p.read_bytes())} for p in [json_path, md_path]]}, indent=2))
raise SystemExit(0 if passed else 1)
