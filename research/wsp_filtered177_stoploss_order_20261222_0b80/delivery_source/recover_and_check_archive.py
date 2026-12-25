"""Transport CRC/SHA/schema/count audit only; never re-evaluate hinge or a policy."""
import base64, gzip, hashlib, io, json, pathlib, time, zipfile
R=pathlib.Path(__file__).resolve().parent
start=time.monotonic(); cpu=time.process_time()
sha=lambda b:hashlib.sha256(b).hexdigest()
def payload(path): return json.loads(json.loads(path.read_bytes())['content'][0]['text'])
info=payload(R/'ARCHIVE_FILE_INFO_RAW.json');blocks=[];cursor=0
for offset in range(0,info['size'],65536):
    row=payload(R/'archive_transport'/f'chunk_{offset}.json')
    body=base64.b64decode(row['data_base64'],validate=True)
    assert row['offset']==cursor==offset and row['size']==info['size']
    assert row['path']==info['path'] and row['version']==info['version']
    assert sha(body)==row['chunk_sha256'] and len(body)==row['next_offset']-offset
    cursor=row['next_offset'];assert row['eof']==(cursor==info['size']);blocks.append(body)
body=b''.join(blocks)
assert len(body)==1377125 and sha(body)==info['sha256']=='013f9d3a3104a58c89a6873d429b21491f898fc93059bb28a4bc9237a18418e3'
out=R/'complete_archive';out.mkdir(exist_ok=False)
archive_path=R/'Hepta_Filtered_177_All_Threshold_StopLoss_20261222_0b80.private.zip'
with archive_path.open('xb') as f: f.write(body)
with zipfile.ZipFile(io.BytesIO(body)) as z:
    assert len(z.namelist())==len(set(z.namelist()))==377 and z.testzip() is None
    manifest=json.loads(z.read('MEMBER_MANIFEST.json'))
    assert len(manifest['files'])==376 and manifest['source_bytes_read']==8474601
    assert {r['name'] for r in manifest['files']}==set(z.namelist())-{'MEMBER_MANIFEST.json'}
    for row in manifest['files']:
        b=z.read(row['name']);assert len(b)==row['bytes'] and sha(b)==row['sha256']
    for name in z.namelist():
        rel=pathlib.PurePosixPath(name);assert not rel.is_absolute() and '..' not in rel.parts
        path=out.joinpath(*rel.parts);path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as f: f.write(z.read(name))
result=json.loads((out/'actual_once/RESULT.json').read_bytes())
protocol=json.loads((out/'PROTOCOL_FROZEN.json').read_bytes())
for name,pin in protocol['sources'].items():
    b=(out/'source'/name).read_bytes();assert len(b)==pin['bytes'] and sha(b)==pin['sha256']
knots=checks=worlds=0
for i in range(177):
    r=json.loads(gzip.decompress((out/'actual_once'/f'development_{i:03d}_STOP_LOSS.json.gz').read_bytes()))
    assert r['case']['ordinal']==i and r['protocol_sha256']==result['protocol_sha256']
    knots+=len(r['parent_thresholds']);worlds+=1
    for arm,row in r['arms'].items():
        assert row['all_thresholds_completed'] and not row['unknown_threshold_indices']
        assert len(row['checks'])==len(r['parent_thresholds']);checks+=len(row['checks'])
        assert row['status'] in ('PASS','VIOLATION')
assert knots==504 and checks==3528 and worlds==177
terminal=json.loads((out/'actual_once/TERMINAL.json').read_bytes())
files=list((out/'actual_once').iterdir())
assert len(files)==183 and sum(f.stat().st_size for f in files)==282023==terminal['output_bytes_including_terminal']
check=dict(full_archive_bytes=len(body),full_archive_sha256=sha(body),CRC_members=377,
    exact_member_SHA_checks=376,exact_six_source_pins=True,completed_world_certificates=177,
    parent_knots=knots,candidate_parent_threshold_records=checks,actual_output_files=183,
    actual_output_bytes=282023,hinge_recalculations=0,model_DP_PMF_fit=0,
    CPU=time.process_time()-cpu,wall=time.monotonic()-start)
(R/'FULL_ARCHIVE_READBACK.json').write_text(json.dumps(check,indent=2,sort_keys=True)+'\n')
print(json.dumps(check,sort_keys=True))
