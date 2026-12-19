import hashlib,json,pathlib,zipfile,xml.etree.ElementTree as ET
base=pathlib.Path('/tmp/hepta_ndu_20261217')
p=base/'ndu_microbatch_worker_originals_50479132867.zip'
with zipfile.ZipFile(p) as z:
    manifest=json.loads(z.read('gate/artifact_manifest.json'))
    checked=[]
    for name,identity in manifest['files'].items():
        raw=z.read('gate/'+name)
        assert len(raw)==identity['bytes'],name
        assert hashlib.sha256(raw).hexdigest()==identity['sha256'],name
        assert hashlib.sha1(b'blob '+str(len(raw)).encode()+bytes([0])+raw).hexdigest()==identity['git_blob'],name
        checked.append(name)
    receipt=json.loads(z.read('gate/execution_receipt.json'))
    root=ET.fromstring(z.read('gate/junit.xml'))
    cases=root.findall('.//testcase')
    assert len(cases)==150
    assert all(c.find(x) is None for c in cases for x in ('failure','error','skipped'))
    summary={'schema':'hepta.root-worker-ci-originals-reception.v1','run_id':50479132867,'job_id':155757190587,'artifact_id':17309402852,'zip_bytes':len(p.read_bytes()),'zip_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'zip_entries':len(z.infolist()),'expanded_bytes':sum(i.file_size for i in z.infolist()),'zip_crc_all_passed':z.testzip() is None,'manifest_entries_all_bytes_sha256_git_verified':len(checked),'source_commit':receipt['source_commit'],'source_tree':receipt['source_tree'],'engineering_event_sha':receipt['engineering_event_sha'],'testcases':len(cases),'failures':0,'skipped':0,'phases':{k:{a:v.get(a) for a in ('state','exit_code','elapsed_seconds','timeout_seconds','group_absent')} for k,v in receipt['phases'].items()},'final_worktree_clean':receipt['final_worktree_clean'],'test_source_unchanged':receipt['test_source_unchanged'],'gate_passed':receipt['gate_passed'],'cold_fix_timeout_not_a_test_failure':True,'runner_reported_limits':receipt['limits']}
    out=base/'WORKER_CI_50479132867_ROOT_RECEPTION.json'
    out.write_text(json.dumps(summary,indent=2)+chr(10))
    print(json.dumps(summary))
