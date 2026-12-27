from pathlib import Path
import ast,base64,hashlib,io,json,zipfile

ROOT=Path('/tmp/wsp601614-v98-publication')
OLD=Path('/tmp/wsp601614-v97-publication')
REMOTE='/home/qian-qi/.local/wsp601614-v98-publication-format-20261220'
assembly=json.loads((ROOT/'ASSEMBLY.private.json').read_text())
prefix=assembly['prefix'];tree=ROOT/'tree'

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def encode(o):return (json.dumps(o,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
driver=(OLD/'format_publication_once.py').read_text().replace('wsp601614-v97-publication-format-20261220','wsp601614-v98-publication-format-20261220').replace('wsp-v97-actual-just-fmt-v1','wsp-v98-actual-just-fmt-v1')
ast.parse(driver);(ROOT/'format_publication_once.py').write_text(driver)
for name in ['assemble.py','format_publication_once.py','prepare_format.py']:
    path=prefix+'/publication/'+name;raw=(ROOT/name).read_bytes();dest=tree/path
    assert not dest.exists();dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
    assembly['files'].append({'path':path,**pin(raw),'git_blob':hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest(),'source_path':str(ROOT/name)})
assembly['file_count']=len(assembly['files']);assembly['total_bytes']=sum(x['bytes'] for x in assembly['files'])
(ROOT/'ASSEMBLY_WITH_FORMAT_SOURCES.private.json').write_bytes(encode(assembly))
entries=[];payload={}
for x in json.loads((OLD/'baseline/BASELINE_IDENTITIES.json').read_text()):
    raw=(OLD/'baseline'/x['path']).read_bytes();assert pin(raw)=={k:x[k] for k in ['bytes','sha256']}
    member='baseline/'+x['path'];entries.append({'role':'baseline','path':x['path'],'member':member,**pin(raw)});payload[member]=raw
canonical=assembly['canonical_path'];raw=Path('/workspace/scratch/601614ff46a5/root_wsp_v97_continuation/publication_document/'+Path(canonical).name).read_bytes()
assert hashlib.sha256(raw).hexdigest()=='297d517f3bd9789e3703b71d2649acdcb689b8a6367d6b3fe1cee38825423f3a'
member='baseline/'+canonical;entries.append({'role':'baseline','path':canonical,'member':member,**pin(raw)});payload[member]=raw
for x in assembly['files']:
    raw=(tree/x['path']).read_bytes();assert pin(raw)=={k:x[k] for k in ['bytes','sha256']}
    member='publication/'+x['path'];entries.append({'role':'publication','path':x['path'],'member':member,**pin(raw)});payload[member]=raw
index={'schema':'wsp-v98-exact-format-overlay-v1','canonical_report_path':canonical,'parent_commit':assembly['parent_commit'],'files':entries}
payload['FORMAT_INPUT_MANIFEST.json']=encode(index)
with zipfile.ZipFile(ROOT/'FORMAT_INPUTS.zip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for name,raw in sorted(payload.items()):z.writestr(name,raw)
raw=(ROOT/'FORMAT_INPUTS.zip').read_bytes()
with zipfile.ZipFile(io.BytesIO(raw)) as z:
    assert z.testzip() is None and set(z.namelist())==set(payload)
    assert all(z.read(n)==b for n,b in payload.items())
stage_payload={n:{**pin((ROOT/n).read_bytes()),'base64':base64.b64encode((ROOT/n).read_bytes()).decode()} for n in ['FORMAT_INPUTS.zip','format_publication_once.py']}
stage=(OLD/'format_stage_template.py').read_text().replace('wsp601614-v97-publication-format-20261220','wsp601614-v98-publication-format-20261220').replace('PAYLOAD = None','PAYLOAD = '+repr(stage_payload))
ast.parse(stage);assert len(stage.encode())<=1048576
(ROOT/'FORMAT_STAGE_SOURCE.private.py').write_text(stage)
common={'host':'rog','cwd':'/home/qian-qi','executable':'/usr/bin/python3.14','cpu_quota_percent':100,'memory_max_bytes':536870912,'nice':15,'timeout_seconds':60}
stage_request={**common,'args':['-I','-S','-B','-'],'stdin':stage,'idempotency_key':'wsp601614-v98-publication-format-stage-once'}
run_request={**common,'args':['-I','-S','-B',REMOTE+'/format_publication_once.py',str(len(raw)),pin(raw)['sha256']],'idempotency_key':'wsp601614-v98-publication-actual-just-fmt-once'}
(ROOT/'FORMAT_STAGE_REQUEST.private.json').write_bytes(encode(stage_request));(ROOT/'FORMAT_RUN_REQUEST.private.json').write_bytes(encode(run_request))
receipt={'schema':'wsp-v98-format-preparation-v1','bundle':pin(raw),'driver':pin(driver.encode()),'stage_source':pin(stage.encode()),'stage_request':pin(encode(stage_request)),'members':len(payload),'publication_files':len(assembly['files']),'baseline_files':5,'after_run_metadata_not_in_fixture':['publication/FORMAT_RESULT_ORIGINAL.json','PUBLICATION_INDEX.json']}
(ROOT/'FORMAT_PREPARATION.json').write_bytes(encode(receipt));print(json.dumps(receipt))
