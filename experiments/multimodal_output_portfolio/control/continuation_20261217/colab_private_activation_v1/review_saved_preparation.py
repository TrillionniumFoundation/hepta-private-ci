#!/usr/bin/env python3
"""Saved bytes/JSON and static syntax only; no reviewed module import or execution."""
import ast
import base64
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OLD = Path('/workspace/scratch/722d298732ac/.audit_tmp/colab_private_release_completion_v1')
checks = []

def sha(b):
    return hashlib.sha256(b).hexdigest()

def git(b):
    return hashlib.sha1(b'blob ' + str(len(b)).encode() + b'\0' + b).hexdigest()

def read(p):
    return json.loads(p.read_bytes())

def check(name, condition):
    checks.append({'name': name, 'passed': bool(condition)})
    if not condition:
        raise ValueError(name)

def main():
    raw = (OLD / 'preparation/INPUT.json').read_bytes()
    check('completion INPUT', sha(raw) == 'c45f90bc9f1fa46c935f68f62f8299dfc3e39ab07ae6da5586561c81cf7e4d4b')
    inp = json.loads(raw)
    receipt = read(ROOT / 'reference/completion_actual/COMPLETION_RECEIPT.json')
    term = read(ROOT / 'reference/completion_actual/NORMAL_TERMINAL.json')
    stdout = (ROOT / 'reference/completion_actual/STDOUT.original.txt').read_bytes()
    last = json.loads(stdout.splitlines()[-1])
    for k, v in {'job_id':'1a291eeff84-774e-b56d','state':'succeeded','exit_code':0,
                 'timed_out':False,'automatic_retry':False,'output_complete':True,
                 'output_durable':True,'terminal_publication_confirmed':True}.items():
        check('normal terminal ' + k, term[k] == v)
    check('stdout exact complete length', len(stdout) == 18605 == term['log_bytes']['stdout']['stored'])
    check('normal final namespace', last['complete'] is True and last['completion_task_namespace_verified'] is True and last['exit_code'] == 0)
    check('untruncated normal logs', term['log_truncated'] == {'stdout':False,'stderr':False} and term['log_bytes']['stderr']['stored'] == 0)
    for k, v in {'complete':True,'release_file_count':46,'preserved_release_file_count':9,
                 'created_release_file_count':37,'activation_candidate_count':3,'live_entries_written':0,
                 'old_sources_unchanged':True,'release_namespace_complete':True,'preserved_prefix_unchanged':True,
                 'original_job_reclassified':False,'cloud_allocations':0,'entry_imports':0}.items():
        check('receipt ' + k, receipt[k] == v)
    check('completion source and input', receipt['source']['sha256'] == '088191ceece9e1d70c6fe280b8a55cf0132005b2592e34bcbcc5f2fbfb3160ad' and receipt['input']['sha256'] == sha(raw))
    observed = {r['path']:r for r in receipt['preserved_release_files'] + receipt['created_release_files']}
    observed.update({r['live_path']:r['staged'] for r in receipt['activation_candidates']})
    check('49 complete saved destination identities', len(observed) == 49 and set(observed) == {r['destination'] for r in inp['copies']})
    for row in inp['copies']:
        check('saved destination ' + row['destination'], observed[row['destination']]['sha256'] == row['sha256'])
    extracted = read(ROOT / 'reference/EXTRACTION_IDENTITIES.json')['rows']
    check('12 distinct frozen postimages', len(extracted) == len(inp['blobs']) == 12)
    for row in extracted:
        b = (ROOT / 'reference/postimage' / row['name']).read_bytes()
        check('postimage exact ' + row['name'], b == base64.b64decode(inp['blobs'][row['sha256']]['data_base64'], validate=True) and len(b) == row['bytes'] and sha(b) == row['sha256'] and git(b) == row['computed_git_blob'])
    renderer = (ROOT / 'reference/render_activation_requests.py').read_bytes()
    check('correct 5521 B renderer restored', len(renderer) == 5521 and git(renderer) == 'ee24039acbe5d55f35e18156d3d4d76635ab7cd5')
    check('old export retained separately', git((OLD / 'preparation/render_activation.py').read_bytes()) == 'e529128e76ef05bae805ede0eaa5e1f6d554cb18')
    binding = read(ROOT / 'reference/ACTIVATION_BINDING.json')
    check('binding source/input exact', binding['installer_source_sha256'] == receipt['source']['sha256'] and binding['installer_input_sha256'] == receipt['input']['sha256'])
    pre = {r['path']:r for r in receipt['preimages']}
    check('switch order', [r['path'] for r in binding['switches']] == inp['activation_order'])
    for row in binding['switches']:
        p = row['path']; b = base64.b64decode(row['new']['data_base64'], validate=True)
        check('old preimage ' + p, all(row['old'][k] == pre[p][k] for k in ('bytes','sha256')))
        check('staged exact ' + p, sha(b) == observed[p]['sha256'] == row['new']['sha256'] and len(b) == observed[p]['bytes'] == row['new']['bytes'] and observed[p]['path'] == row['staged_path'])
    source = (ROOT / 'sdk_source_readiness.py').read_bytes(); tree = ast.parse(source)
    modules = {n.names[0].name for n in tree.body if isinstance(n, ast.Import)}
    check('new SDK observer stdlib imports', modules == {'ast','hashlib','json','os','resource','signal','stat','sys','time'})
    check('no SDK from-imports', all(n.module == 'pathlib' for n in tree.body if isinstance(n, ast.ImportFrom)))
    for name in ['reference/render_activation_requests.py','reference/probe/private_roundtrip_probe.py']:
        ast.parse((ROOT / name).read_bytes()); check('AST syntax only ' + name, True)
    spec_raw = (ROOT / 'SDK_INPUT.json').read_bytes(); create = read(ROOT / 'SDK_CREATE.json'); process = read(ROOT / 'SDK_PROCESS.json')
    check('current binary_write shape', set(create) == {'host','path','expected_version','data_base64'})
    check('SDK absent-only exact source', create['expected_version'] == 'absent' and base64.b64decode(create['data_base64'], validate=True) == source)
    check('SDK exact argv/input binding', process['args'][-2:] == [sha(source),sha(spec_raw)] and process['stdin'].encode() == spec_raw and process['args'][:4] == ['-I','-S','-B','-u'])
    check('SDK source output cap sum', sum(read(ROOT / 'BUDGET.json')['readiness']['output_caps'].values()) == 1368064)
    probe = ROOT / 'reference/probe'; fixture = base64.b64decode(read(probe / 'PROBE_CREATE_INPUT.json')['data_base64'], validate=True)
    check('original probe exact', git((probe / 'private_roundtrip_probe.py').read_bytes()) == 'c9e5880facab2e0e23bf2174ffe79178bb0496a6')
    check('original fixture 4096 B', len(fixture) == 4096 and sha(fixture) == '319f1409f4c7645a2f72cde2b6c0945ef42f8fa65f201d853ef95404338d8733')
    check('original manifest still private', read(probe / 'PROBE_PRIVATE_MANIFEST.json')['is_private'] is True and sha((probe / 'PROBE_PRIVATE_MANIFEST.json').read_bytes()) == '745c35bb6ea93ebb08d48b9766c0279ba858515a9cb38166b1e3a7f8bda29f11')
    plan = read(probe / 'PROBE_PLAN_PROCESS.json')['args']
    check('sunfo explicitly selected', plan[plan.index('--account') + 1] == 'sunfo' and '--colab-private-inputs-v1' in plan)
    report = {'schema':'hepta-colab-activation-preparation-static-review-v1','passed':True,'check_count':len(checks),'checks':checks,
              'reviewed_source_imports_or_runs':0,'remote_calls':0,'SDK_auth_or_cloud_calls':0,
              'scope':'saved bytes/metadata and static AST; no independent remote file reread',
              'actual_SDK_source_readiness':None,'fresh_live_file_info':None,'actual_activation':None,'actual_probe':None,
              'recovery_note':'5136 B old renderer export kept; correct published 5521 B completion renderer restored unchanged'}
    (ROOT / 'STATIC_REVIEW.json').write_text(json.dumps(report,sort_keys=True,indent=2) + '\n')
    print(json.dumps({'passed':True,'checks':len(checks),'remote_calls':0,'reviewed_source_runs':0}))

if __name__ == '__main__':
    main()
