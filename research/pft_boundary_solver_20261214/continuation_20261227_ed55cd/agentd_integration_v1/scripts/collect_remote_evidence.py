from pathlib import Path
import os,json,hashlib,tarfile,gzip,io
root=Path('/tmp/pft_ed55cd_agentd_full_v1')
assert json.loads((root/'FULL_CRATE_CHECK_V2.json').read_text())['exit_code']==0
assert json.loads((root/'EXTERNAL_ACTUAL_AGENTD_COMPILE.json').read_text())['passed']
files=sorted([p for p in root.iterdir() if p.is_file() and p.suffix in {'.json','.stdout','.stderr','.patch'}])
files += sorted([p for p in (root/'external_actual_agentd_v2').iterdir() if p.suffix in {'.rs','.stdout','.stderr'}])
records=[]
for p in files:
 b=p.read_bytes()
 row={'path':str(p.relative_to(root)),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
 if p.suffix=='.json':
  try: json.loads(b)
  except Exception as e: row['json_parse_error']=str(e)
 records.append(row)
manifest={'schema':'pft.agentd.integration-evidence-manifest.v1','source_commit':'a088b487b014aac584cd6ba4098d994bde79ddb3','files':records,'included_source_freezes':True,'includes_build_cache_or_checkpoint_weights':False,'validation_files_read':False,'target_check_retained':True,'source_checkout_retained':True}
(root/'EVIDENCE_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
files.append(root/'EVIDENCE_MANIFEST.json')
archive=root/'agentd_integration_evidence.tar.gz'
with archive.open('wb') as sink:
 with gzip.GzipFile(filename='',mode='wb',fileobj=sink,mtime=0) as compressed:
  with tarfile.open(fileobj=compressed,mode='w') as tar:
   for p in files:
    data=p.read_bytes();info=tarfile.TarInfo(str(p.relative_to(root)));info.size=len(data);info.mtime=0;info.mode=0o644;tar.addfile(info,io.BytesIO(data))
b=archive.read_bytes()
print(json.dumps({'archive':str(archive),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'manifest':str(root/'EVIDENCE_MANIFEST.json'),'manifest_sha256':hashlib.sha256((root/'EVIDENCE_MANIFEST.json').read_bytes()).hexdigest(),'files':len(files),'logical_bytes':sum(p.stat().st_size for p in files),'json_parse_failures':[x for x in records if 'json_parse_error' in x]}),flush=True)
