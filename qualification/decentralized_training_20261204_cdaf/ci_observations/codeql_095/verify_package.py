"""Offline byte/identity/count checks only; no CodeQL query or target execution."""
from pathlib import Path
import collections, hashlib, json, zipfile
HERE=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()
read=lambda name:json.loads((HERE/name).read_text())
manifest=read('PACKAGE_MANIFEST.json')
for item in manifest['files']:
    raw=(HERE/item['path']).read_bytes()
    assert len(raw)==item['bytes'] and sha(raw)==item['sha256'],item['path']
sources=read('SOURCE_MANIFEST.json')
for name,pin in sources.items():
    raw=(HERE/'source'/name).read_bytes()
    assert sha(raw)==pin['sha256']
    assert hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()==pin['git_blob_sha1']
identities=read('INPUT_IDENTITIES.json')
runs={}
for item in identities['inputs']:
    path=HERE/'inputs'/f"{item['artifact_id']}.zip"
    assert sha(path.read_bytes())==item['zip_sha256']
    with zipfile.ZipFile(path) as z:
        raw=z.read(item['sarif_member']);assert sha(raw)==item['sarif_sha256']
        run=json.loads(raw)['runs'][0];runs[(item['language'],item['source'])]=run
        for suffix,key in [('/source-before.json','source_before'),('/source-after.json','source_after'),('/step-outcomes.json','step_outcomes')]:
            assert json.loads(z.read(next(n for n in z.namelist() if n.endswith(suffix))))==item[key]
    assert item['source_before']==item['source_after']
    assert item['source_before']['tested_tree']=='9074b5c95f7fc83556b023218f1e69e4fc17dff5'
    assert item['result_count']==len(run.get('results',[]))
    assert set(item['step_outcomes']['outcomes'].values())=={'success'}
def normalize(value):
    if isinstance(value,dict):
        out={k:normalize(v) for k,v in value.items()}
        if 'artifactLocation' in out:out['artifactLocation'].pop('index',None)
        return out
    if isinstance(value,list):return [normalize(x) for x in value]
    return value
for lang in ['rust','python','actions']:
    head=runs[(lang,'head')].get('results',[]);merge=runs[(lang,'prospective-merge')].get('results',[])
    c=lambda xs:collections.Counter(json.dumps(normalize(x),sort_keys=True) for x in xs)
    assert c(head)==c(merge)
    assert identities['head_merge_results_equal'][lang]['exact_ordered_equality']==(head==merge)
alerts={x['id']:x for x in read('ALL_ALERTS.json')}
triage={x['id']:x for x in read('ALERT_TRIAGE.json')}
assert len(alerts)==len(triage)==981 and set(alerts)==set(triage)
rules=read('RULES.json')
for lang in ['rust','python']:
    run=runs[(lang,'head')]
    for index,result in enumerate(run['results']):
        rid=f'{lang}:{index}';a,t=alerts[rid],triage[rid]
        rh=sha(json.dumps(result,sort_keys=True,separators=(',',':')).encode())
        assert rh==a['raw_result_sha256']==t['raw_result_sha256']
        descriptor=result['rule'];ext=run['tool']['extensions'][descriptor['toolComponent']['index']]
        rule=ext['rules'][descriptor['index']]
        assert rule==rules[rule['id']]['rule']
        assert a['rule_level']==t['rule_level']==result.get('level',rule['defaultConfiguration']['level'])
        assert a['security_severity']==t['security_severity']==rule['properties']['security-severity']
        assert a['primary']==t['primary'] and a['related']==t['related_locations']
        assert len(a['flows'])==t['code_flow_count']
        for loc in [a['primary'],*a['related'],*(v for f in a['flows'] for v in f)]:
            lines=(HERE/'source'/loc['path']).read_text().splitlines()
            assert lines[loc['region']['startLine']-1]==loc['line']
counts=dict(collections.Counter(x['group'] for x in triage.values()))
summary=read('TRIAGE_SUMMARY.json');assert counts==summary['counts']
files=read('FILE_TRIAGE.json');assert len(files)==121
assert collections.Counter(i for f in files for i in f['primary_alert_ids'])==collections.Counter(triage.keys())
assert len(sources)==181
assert summary['unresolved_archived_regex_complexity_findings']==2
assert not summary['all_repository_security_proven']
assert not summary['codeql_gate_changed'] and not summary['github_alerts_dismissed']
assert not summary['runtime_experiment_or_model_training_performed']
print(json.dumps({'verified':True,'manifest_files':len(manifest['files']),'source_files':len(sources),
 'input_artifacts':6,'rust_results_per_source':979,'python_results_per_source':2,'actions_results_per_source':0,
 'head_merge_comparison':'multiset of complete results after removing artifactLocation.index only',
 'scope':'offline metadata/source byte verification; not a new CodeQL run or model experiment',
 'counts':counts},indent=2))
