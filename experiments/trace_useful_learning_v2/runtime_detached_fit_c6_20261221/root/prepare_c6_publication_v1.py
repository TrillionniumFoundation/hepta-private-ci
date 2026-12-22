from pathlib import Path
import hashlib
import json
import posixpath
import re

ROOT = Path('/private/tmp/hepta-trace-publish-d01ae8c518bc')
BASE = Path('/private/tmp/hepta-detached-readout-fit-d01ae8c518bc-v1')
P = BASE / 'c6-detached-readout-fit-final-v1'
AUX = Path('/private/tmp/hepta-root-c6-publication-inputs-d01ae8c518bc-v1')
PREFIX = 'experiments/trace_useful_learning_v2/runtime_detached_fit_c6_20261221/'
def sha(raw): return hashlib.sha256(raw).hexdigest()
def need(value, message):
    if not value: raise RuntimeError(message)
def descriptor(path, expected=None):
    need(path.is_file() and not path.is_symlink(), 'regular input required')
    b = path.read_bytes()
    need(expected is None or sha(b) == expected, 'input pin differs: ' + str(path))
    return {'source': str(path), 'bytes': len(b), 'sha256': sha(b)}

manifest_pin = '2a0d296331dd17f6ca2f7013655f11ef76a4e460b9c43e8db5cbc267017eb401'
files = {PREFIX+'package/PACKAGE_MANIFEST.json': descriptor(P/'PACKAGE_MANIFEST.json', manifest_pin)}
manifest = json.loads((P/'PACKAGE_MANIFEST.json').read_bytes())
need(len(manifest['files']) == 129, 'package count')
for item in manifest['files']:
    d = descriptor(P/item['path'], item['sha256'])
    need(d['bytes'] == item['bytes'], 'package length')
    files[PREFIX+'package/'+item['path']] = d
B = {x['path']:x for x in json.loads((P/'BASELINE_FULL_SOURCE_MANIFEST.json').read_bytes())['files']}
freeze = json.loads((P/'final-source-v1/FREEZE.json').read_bytes())
sources = []
for item in freeze['changed_files']:
    name = item['path']
    need(name.startswith('codex-rs/hepta-agentd/') and item['mode'] == '100644', 'source boundary')
    d = descriptor(P/'final-source-v1/after'/name, item['sha256'])
    if name in B: d['previous_sha256'] = B[name]['sha256']
    files[name] = d
    sources.append(name)
need(len(sources) == 8 and freeze['codex_tree'] == '41ad1330a70f779c4076d122af4e04ab439872fb', 'final source scope')
check_path = Path('/private/tmp/hepta-c6-root-check-d01ae8c518bc-v1/ROOT_C6_FINAL_CHECK.json')
files[PREFIX+'root/ROOT_C6_FINAL_CHECK.json'] = descriptor(check_path,'e4fb082e7cee719c5c8b5d6d2225a91c5fc7130a4e244d0a4cb5f0194ab17193')
check = json.loads(check_path.read_bytes())
need(check['source_count'] == 13632 and check['distinct_last_passed_cases'] == 85 and check['single_run_85_pass_claim'] is False, 'independent qualification')
files[PREFIX+'root/FINAL_DELIVERY_RECEIPT_V1.json'] = descriptor(BASE/'FINAL_DELIVERY_RECEIPT_V1.json','e6474bba53257f64d544514cf616c9eb623364c8b76c80492b56c4cb036226f4')
files[PREFIX+'root/check_c6_final_v1.py'] = descriptor(Path('/private/tmp/hepta-root-check-c6-final-d01ae8c518bc-v1.py'),'3a48f14db2174bc1eb8a1b240a47cc82f80c15a13eeca4ab4133bed350a971d9')
aux_manifest = json.loads((AUX/'AUX_MANIFEST.json').read_bytes())
aux_pins = {x['path']:x['sha256'] for x in aux_manifest['files']}
files[PREFIX+'README.md'] = descriptor(AUX/'C6_WRAPPER_20261221_ZH.md',aux_pins['C6_WRAPPER_20261221_ZH.md'])
for name in ['C6_ROOT_REVIEW_20261221_ZH.md','stage_c6_final_v1.py','publish_review_stages_v1.py','prepare_c6_publication_v1.py']:
    files[PREFIX+'root/'+name] = descriptor(AUX/name,aux_pins[name])
jobs = [('1a29c9ae7c6-d253-8926',100),('1a29caafb19-d253-8a44',0),('1a29cb4cf06-d253-8b1c',0),('1a29cbab610-d253-8ba0',0),('1a29cc0dfb6-d253-8c16',0),('1a29ccda74a-d253-8d2f',0),('1a29cca4a6a-d253-8cf0',0)]
for job,expected in jobs:
    folder=Path('/Users/qianqi/.local/state/hepta-runtime-mac-worker/jobs')/job
    status=json.loads((folder/'exit.json').read_bytes())
    need(status['exit_code']==expected and not status.get('timed_out') and not status.get('cancelled'),'job authority')
    for name in ['request.json','exit.json','exit.witness.json','started.json','child.json','launch.json','stdout.log','stderr.log']:
        files[PREFIX+'root/runtime/'+job+'/'+name]=descriptor(folder/name)
for name in [PREFIX+'README.md',PREFIX+'root/C6_ROOT_REVIEW_20261221_ZH.md']:
    text=Path(files[name]['source']).read_text()
    for target in re.findall(r'\]\(([^)]+)\)',text):
        if '://' not in target and not target.startswith('#'):
            need(posixpath.normpath(posixpath.join(posixpath.dirname(name),target.split('#')[0])) in files,'broken link '+target)
config={'parent':'6ec54d7e058f9c03de17b3f08295adc39b2c7ca5','codex_tree':'8006f2bae3ad16ccbaa6396b8f65db856a09c2d4','final_codex_tree':freeze['codex_tree'],
    'receipt_prefix':'runtime-detached-fit-c6-v1','root_readme_sha256':'30fd8b182e1b8ab90bb059741b4cc93bd0d79b87628749b02e59edc657c17610',
    'root_readme_append':'\n[同 owner detached readout 拟合 C6](runtime_detached_fit_c6_20261221/README.md)：固定 g1、实际 g2、g3 候选；worker 期间释放 owner 借用，完成重新验证。八份源码分成生产与测试两片；85 个不同用例的两阶段最后 PASS，保留首轮失败及原生 JUnit 缺口。\n',
    'source_paths':sorted(sources),'production_paths':sorted(x for x in sources if '/src/' in x),'files':files,
    'whitespace_checked_paths':sorted(sources)+[PREFIX+'README.md',PREFIX+'root/C6_ROOT_REVIEW_20261221_ZH.md'],
    'production_commit_body':'Detach registered readout fitting from the serving owner\n\nCapture fixed-g1 numerical work from the actual g2 owner, release its mutable borrow during blocking compute, and revalidate the owner, sources, epoch and historical prefix before returning a fitted g3 candidate. Retain the quota until the actual worker exits and keep one monotonic elapsed deadline.\n\nThis 388-line production stage is followed by integration tests and full evidence. Qualification belongs to the combined C6 source; no separate intermediate test run is claimed.\n'}
config_path=ROOT/'runtime-detached-fit-c6-v1-config.json'
with config_path.open('x') as out: out.write(json.dumps(config,indent=2)+'\n')
body=ROOT/'runtime-detached-fit-c6-v1-commit-message.txt'
with body.open('x') as out: out.write('Qualify actual-owner detached fitting and preserve C6 evidence\n\nAdd six integration cases for serving during an entered worker, cancellation and quota ownership, source and native-domain changes, retirement, and elapsed deadlines.\n\nPreserve the original 84-pass/1-fail run and fixture-only targeted 1-pass run: 85 distinct last-pass cases across two source phases. The first native JUnit was overwritten; preserve full logs and the explicitly derived ledger. Scoped fix/fmt pass. Root verifies five complete source trees, all 13,632 actual source paths and 130 archive files, logs, mechanical changes and patch application.\n\nFinite g2-to-g3 scope; no g4, cross-process quota, or training-speed claim.\n')
print(json.dumps({'files_without_root_readme':len(files),'config':str(config_path),'config_sha256':sha(config_path.read_bytes()),'body':str(body)},indent=2))
