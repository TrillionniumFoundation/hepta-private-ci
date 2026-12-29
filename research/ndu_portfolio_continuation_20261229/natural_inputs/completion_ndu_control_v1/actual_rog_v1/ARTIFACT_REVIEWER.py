import hashlib,json,pathlib,shutil,stat,zipfile
stage=pathlib.Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
actual=stage/'execution/completion_control_actual_rog_v1'
bundle=stage/'natural_inputs/completion_ndu_control_v1/transport_bundle_v1'
def ident(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for block in iter(lambda:f.read(1048576),b''):h.update(block)
 return {'bytes':p.stat().st_size,'sha256':h.hexdigest()}
assert ident(actual/'ROG_RUN_RECEIPT.json')=={'bytes':4977,'sha256':'3a35b2abdf6ebe1bd3c93e53c90f0f921fc8f448497aa483ba254e3be501f5e6'}
rog=json.loads((actual/'ROG_RUN_RECEIPT.json').read_text())
assert rog['passed'] and rog['transport_exit_code']==0 and rog['all_source_and_inputs_unchanged']
assert rog['outer_tree_cleanup']['complete'] and not rog['outer_adopted_descendants']
art=pathlib.Path(rog['artifact_directory'])
for name,item in rog['artifacts'].items():
 assert pathlib.Path(name).name==name
 assert ident(art/name)=={k:item[k] for k in ('bytes','sha256')}
manifest=json.loads((art/'completion_artifact_manifest.json').read_text())
assert manifest['passed'] is True
packet=json.loads((bundle/'PACKET_V1.json').read_text())
assert len(packet['sources'])==32 and len(packet['private_inputs'])==11
out=actual/'public_review';out.mkdir(exist_ok=False)
expected={'sources/'+name for name in packet['sources']}
expected|={'results/'+name for name in packet['public_result_paths']}
expected|={'logs/qualify.stdout.log','logs/qualify.stderr.log','logs/supervisor.stdout.log','logs/supervisor.stderr.log','SUPERVISOR_COMMAND.json','SUPERVISOR_RECEIPT.json','RUN_RECEIPT.json'}
inventory=[];archive_reviews=[]
for group in manifest['groups']:
 assert len(group['parts'])==1
 part=group['parts'][0];archive=art/part['file']
 assert ident(archive)=={k:part[k] for k in ('bytes','sha256')}
 is_public=group['group']=='completion_public'
 with zipfile.ZipFile(archive) as z:
  infos=z.infolist()
  assert sum(i.file_size for i in infos)<=256*1024*1024
  assert z.testzip() is None
  names=[i.filename for i in infos];assert len(names)==len(set(names))
  for info in infos:
   name=pathlib.PurePosixPath(info.filename)
   assert not name.is_absolute() and '..' not in name.parts
   assert not stat.S_ISLNK(info.external_attr>>16)
   if is_public:
    assert info.filename in expected,info.filename
    data=z.read(info);path=out/info.filename;path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f:f.write(data)
    inventory.append({'path':info.filename,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
  archive_reviews.append({'group':group['group'],'path':str(archive),**ident(archive),'members':len(infos),'crc_passed':True,'public_extracted':is_public,'private_payload_extracted':False})
for name,row in packet['sources'].items():assert ident(out/'sources'/name)==row['identity']
run=json.loads((out/'RUN_RECEIPT.json').read_text())
assert run['scientific_passed'] and run['scientific_exit_code']==0 and not run['scientific_timeout']
assert run['sources_unchanged'] and run['inputs_unchanged'] and not run['unexpected_public_files']
assert run['source_before']=={name:row['identity'] for name,row in packet['sources'].items()}
assert run['input_before']==packet['private_inputs']
assert run['supervision']['complete_tree_quiescent'] and run['supervision']['passed']
qual=json.loads((out/'results/QUALIFICATION.json').read_text());assert qual['passed'] is True
for name in ('ROG_RUN_RECEIPT.json','PREFLIGHT.json'):
 shutil.copyfile(actual/name,out/name)
for name in ('transport.stdout.log','transport.stderr.log','environment.stdout.log','environment.stderr.log'):
 p=out/'outer_logs'/name;p.parent.mkdir(exist_ok=True);shutil.copyfile(actual/name,p)
report={'schema':'hepta.completion-control-artifact-review.v1','all_passed':True,'source_count_verified':32,'private_input_count_bound':11,'public_members':len(inventory),'archives':archive_reviews,'qualification':ident(out/'results/QUALIFICATION.json'),'run_receipt':ident(out/'RUN_RECEIPT.json'),'rog_receipt':ident(out/'ROG_RUN_RECEIPT.json'),'scientific_seconds':run['scientific_seconds'],'complete_transport_wall_seconds':rog['complete_transport_wall_seconds'],'cgroup_memory_peak_bytes':rog['cgroup_memory_peak_bytes'],'cpu_affinity':rog['preflight']['affinity'],'all_source_and_inputs_unchanged':True,'all_owned_processes_quiescent_before_artifact_io':True,'scientific_reexecution':False,'private_payload_in_public_review':False,'missing_optional_public_paths':sorted(expected-{row['path'] for row in inventory})}
(actual/'PUBLIC_MEMBER_IDENTITIES.json').write_text(json.dumps(inventory,indent=2)+'\n')
(actual/'ARTIFACT_REVIEW.json').write_text(json.dumps(report,indent=2)+'\n')
summary={'report':report,'qualification_keys':list(qual),'qualification_scalar_fields':{k:v for k,v in qual.items() if not isinstance(v,(dict,list))},'qualification_list_lengths':{k:len(v) for k,v in qual.items() if isinstance(v,list)},'artifact_review_identity':ident(actual/'ARTIFACT_REVIEW.json')}
(actual/'ARTIFACT_REVIEW_SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
