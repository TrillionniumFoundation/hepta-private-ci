from pathlib import Path, PurePosixPath
import base64, hashlib, json, re, subprocess

ROOT = Path('/private/tmp/hepta-trace-publish-d01ae8c518bc')
SOURCE = Path('/private/tmp/hepta-d636-reproducibility-closure-d01ae8c518bc-v1')
PACKAGE = SOURCE / 'd636-reproducibility-closure-v1'
METADATA = Path('/private/tmp/hepta-root-repro-publication-inputs-d01ae8c518bc-v1')
BASE = 'experiments/trace_useful_learning_v2/'
PREFIX = BASE + 'd636_reproducibility_closure_20261221/'
PARENT = '420df06feabeb8fedc5d2563338422155e251d14'
files = {}

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def add(name, source, expected=None, size=None):
    source = Path(source)
    need(source.is_file() and not source.is_symlink(), 'source file ' + str(source))
    raw = source.read_bytes()
    need(expected is None or digest(raw) == expected, 'source digest ' + str(source))
    need(size is None or len(raw) == size, 'source size')
    need(name not in files, 'duplicate target')
    files[name] = {'source': str(source), 'sha256': digest(raw), 'bytes': len(raw)}

original_manifest = (PACKAGE / 'MANIFEST.json').read_bytes()
need(digest(original_manifest) == '7266db11e2a73445e31a378d4cb43983e592fbdf5f1d45b5727707910b41fc3a', 'original manifest')
manifest = json.loads(original_manifest)
omitted, delivered = [], []
for item in manifest['files']:
    raw = (PACKAGE / item['path']).read_bytes()
    need(len(raw) == item['bytes'] and digest(raw) == item['sha256'], 'all original identities')
    if PurePosixPath(item['path']).name.startswith('.hepta-lock-'):
        need(raw == b'', 'only empty helper locks omitted')
        omitted.append(item)
    else:
        delivered.append(item)
        add(PREFIX + 'package/' + item['path'], PACKAGE / item['path'], item['sha256'], item['bytes'])
need(len(omitted) == 6 and len(delivered) == 38, 'exact delivery projection')
projection = {'schema': 'hepta.reproducibility-clean-delivery-view.v1',
              'file_count_excluding_this_manifest': 38, 'file_count_including_this_manifest': 39,
              'original_package_manifest_sha256': digest(original_manifest),
              'original_archive_sha256': '581b3a730180b4582c127b79e88cff494180527c8184011ce137c010ec00374f',
              'files': delivered, 'omitted': omitted,
              'omission_reason': 'Six zero-byte filesystem-helper lock artifacts only. Every scientific/input/output/source/document byte is unchanged.',
              'archive_repeated_in_git': False}
raw = (json.dumps(projection, indent=2) + '\n').encode()
files[PREFIX + 'package/MANIFEST.json'] = {'base64': base64.b64encode(raw).decode(), 'bytes': len(raw), 'sha256': digest(raw)}
add(PREFIX + 'root/ORIGINAL_PACKAGE_MANIFEST.json', PACKAGE / 'MANIFEST.json', '7266db11e2a73445e31a378d4cb43983e592fbdf5f1d45b5727707910b41fc3a')
add(PREFIX + 'README.md', METADATA / 'REPRODUCIBILITY_CLOSURE_WRAPPER_20261221_ZH.md', '7049b517ee74615a398f3a1e7adaef4494182ee04f2b37b1bb466021bc84c422')
add(PREFIX + 'root/REPRODUCIBILITY_CLOSURE_ROOT_REVIEW_20261221_ZH.md', METADATA / 'REPRODUCIBILITY_CLOSURE_ROOT_REVIEW_20261221_ZH.md', 'b27d1c5f4a8c326597a26544d411da28c3ed38a2f7c958f0674dcdc4b1f69ce4')
check = Path('/private/tmp/hepta-d636-reproducibility-root-check-d01ae8c518bc-v1/ROOT_REPRODUCIBILITY_CHECK.json')
result = json.loads(check.read_bytes())
need(result['passed'] and result['original_regular_members'] == 45 and result['fixed_c_logical_files_rechecked'] == 861 and result['fixed_c_case_gzip_rechecked'] == 610 and result['checker_sha256'] == 'fe396d5556e3feb646e16cfeffd2c4fea18c0f2c69b7a2617ea7aa614c5d22c8', 'root check')
add(PREFIX + 'root/ROOT_REPRODUCIBILITY_CHECK.json', check)
add(PREFIX + 'root/check_reproducibility_closure_v1.py', '/private/tmp/hepta-root-check-reproducibility-closure-d01ae8c518bc-v1.py', 'fe396d5556e3feb646e16cfeffd2c4fea18c0f2c69b7a2617ea7aa614c5d22c8')
add(PREFIX + 'root/SEAL_AUTHORITY.json', SOURCE / 'SEAL_AUTHORITY.json', '98caeaab1fe13973f5ff6d868c2092bbdbf5d3fc493b1e94648a2f70fc6c3980')
add(PREFIX + 'root/PACKAGE_RECEIPT.json', SOURCE / 'PACKAGE_RECEIPT.json')
add(PREFIX + 'root/prepare_reproducibility_publication_v1.py', Path(__file__))
prior = BASE + 'hcsn_upper32_comparison_d636_20261221/root/publication/'
add(prior + 'ORIGINAL_POST_PUSH_CONFIRMATION_FAILURE.json', ROOT / 'd636-audits-v1-publication.json', '9d87367fcf4937de7da129f7ff01f4eea1c339138b9526b6be32bbca2dae1c8d', 219321)
add(prior + 'FRESH_CONNECTOR_CONFIRMATION.json', '/private/tmp/hepta-root-improved-propagation-d01ae8c518bc-v1/D636_AUDITS_REMOTE_CONFIRMATION_V1.json', 'e04bfbac00cdedf2968aebb1e8ce55d362cce065c6ebd5c1017b4fdb305a916a')
for prefix, job, expected_exit in [(PREFIX + 'root-runtime/', '1a29cb454bb-d253-8b10', 0), (prior + 'runtime/', '1a29ca692a7-d253-89fc', 1)]:
    directory = Path('/Users/qianqi/.local/state/hepta-runtime-mac-worker/jobs') / job
    state = json.loads((directory / 'exit.json').read_bytes())
    need(state['exit_code'] == expected_exit and not state.get('cancelled') and not state.get('timed_out'), 'original job authority')
    for name in ['request.json','exit.json','exit.witness.json','started.json','child.json','launch.json','stdout.log','stderr.log']:
        add(prefix + job + '/' + name, directory / name)
wrapper = (METADATA / 'REPRODUCIBILITY_CLOSURE_WRAPPER_20261221_ZH.md').read_text()
for link in re.findall(r'\]\(([^)]+)\)', wrapper):
    if '://' not in link and not link.startswith('#'):
        need(PREFIX + link in files, 'wrapper target ' + link)
config = {'parent': PARENT, 'codex_tree': '8006f2bae3ad16ccbaa6396b8f65db856a09c2d4',
          'receipt_prefix': 'd636-repro-closure-v1',
          'root_readme_sha256': 'f64eb6325bde6dc3c1e8bb55c670b8353ad3d204ae2a9c9a7fc2cc5540ee0547',
          'root_readme_append': '\n[ALTER与固定C精确原件恢复](d636_reproducibility_closure_20261221/README.md)：缺失COMPACT与305世界完整ZIP已恢复，861实际文件和完整输入/输出闭包核验；原科学程序未重跑。\n',
          'files': files, 'whitespace_checked_paths': [PREFIX + 'README.md', PREFIX + 'root/REPRODUCIBILITY_CLOSURE_ROOT_REVIEW_20261221_ZH.md', PREFIX + 'root/prepare_reproducibility_publication_v1.py']}
path = ROOT / 'd636-repro-closure-v1-config.json'
need(not path.exists(), 'preserve prior config')
path.write_text(json.dumps(config, indent=2) + '\n')
message = ROOT / 'd636-repro-closure-v1-commit-message.txt'
need(not message.exists(), 'preserve prior commit message')
message.write_text('Restore exact ALTER and completed Fixed-C reproduction inputs\n\n'
 'Recover the original compact records and completed 305-world object bundle. '
 'Retain full input identities, portable restoration tools, and actual 861-file/610-case closure checks.\n\n'
 'Publish unchanged scientific bytes with a separate delivery manifest omitting six empty helper locks. '
 'Keep the original package manifest and verification scope. No model, bootstrap, LP or DP is rerun.\n\n'
 'Preserve the preceding successful push with failed post-push confirmation and its independent remote reconciliation.\n')
stager = Path('/private/tmp/hepta-stage-d636-documents-d01ae8c518bc-v1.py')
need(digest(stager.read_bytes()) == '57c14dd252f0c0258149e3f9d38ff79e539049650776f2394a2b83f4e4ee6dd1', 'stager identity')
print(json.dumps({'config':str(path),'files_excluding_root_readme':len(files),'projected_package_files':39,'original_helper_locks_omitted':6},indent=2),flush=True)
subprocess.run(['/usr/bin/python3',str(stager),str(path)],check=True)
