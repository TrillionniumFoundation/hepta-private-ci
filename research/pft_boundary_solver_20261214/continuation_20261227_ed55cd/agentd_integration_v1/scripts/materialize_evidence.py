from pathlib import Path,PurePosixPath
import json,base64,hashlib,tarfile,io
root=Path('/workspace/scratch/ed55cd9465f7/agentd_integration')
payload=json.loads((root/'remote_evidence_chunks.json').read_text())
offset=0;parts=[]
for row in payload['chunks']:
 assert row['offset']==offset and row['version']==payload['version']
 b=base64.b64decode(row['data_base64'],validate=True)
 assert hashlib.sha256(b).hexdigest()==row['chunk_sha256']
 assert len(b)==row['next_offset']-row['offset']
 parts.append(b);offset=row['next_offset']
body=b''.join(parts)
assert len(body)==payload['archive']['bytes']
assert hashlib.sha256(body).hexdigest()==payload['archive']['sha256']
archive=root/'agentd_integration_evidence.tar.gz'
archive.write_bytes(body)
out=root/'collected_full_crate_v1'
out.mkdir(exist_ok=False)
with tarfile.open(fileobj=io.BytesIO(body),mode='r:gz') as tar:
 for item in tar.getmembers():
  p=PurePosixPath(item.name)
  assert item.isfile() and not p.is_absolute() and '..' not in p.parts
  target=out/item.name;target.parent.mkdir(parents=True,exist_ok=True)
  data=tar.extractfile(item).read();assert len(data)==item.size
  target.write_bytes(data)
manifest=json.loads((out/'EVIDENCE_MANIFEST.json').read_text())
assert hashlib.sha256((out/'EVIDENCE_MANIFEST.json').read_bytes()).hexdigest()==payload['archive']['manifest_sha256']
for row in manifest['files']:
 data=(out/row['path']).read_bytes()
 assert len(data)==row['bytes'] and hashlib.sha256(data).hexdigest()==row['sha256']
freeze=json.loads((out/'ACTUAL_BUILD_SOURCE_FREEZE_V2.json').read_text())
metadata=json.loads((out/'12_metadata_offline.stdout').read_text())
agentd=next(p for p in metadata['packages'] if p['name']=='codex-hepta-agentd')
summary={'schema':'pft.agentd.integration-local-receipt.v1','archive':{'path':archive.name,**{k:payload['archive'][k] for k in ['bytes','sha256','files','logical_bytes']}},'source_commit':freeze['commit'],'source_root_tree':freeze['root_tree'],'source_files':len(freeze['files']),'source_logical_bytes':sum(x['bytes'] for x in freeze['files'].values()),'actual_source_freeze_sha256':hashlib.sha256((out/'ACTUAL_BUILD_SOURCE_FREEZE_V2.json').read_bytes()).hexdigest(),'excluded_unread':freeze['omitted_unread'],'format_changed_paths':freeze['format_changed_paths_restored_to_published_bytes'],'agentd_default_features':agentd['features'].get('default',[]),'agentd_targets':[{'name':t['name'],'kind':t['kind'],'crate_types':t['crate_types']} for t in agentd['targets'] if any(k in ['lib','bin'] for k in t['kind'])],'all_downloaded_chunk_and_file_digests_verified':True,'original_build_summary_empty_due_to_quota':(out/'FULL_BUILD_SUMMARY.json').stat().st_size==0}
(root/'LOCAL_EVIDENCE_RECEIPT.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
print((out/'FULL_CRATE_CHECK_V2.json').read_text())
