from pathlib import Path
import json,hashlib,os
P=Path('/workspace/scratch/29c21622cfa1/repo_audit_multinoise_native_source_preparation_v1')
def save(n,d):
 b=(json.dumps(d,ensure_ascii=False,sort_keys=True,indent=2)+chr(10)).encode()
 with (P/n).open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 assert (P/n).read_bytes()==b
 return {'name':n,'path':str(P/n),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
rows=[]
for n in ['SOURCE_INSTALL_RECEIPT.original.json','REMOTE_ENVIRONMENT_BEFORE.json','REMOTE_INPUT_EXPECTED.json','REMOTE_SOURCE_BEFORE.json','REMOTE_SOURCE_AFTER.json','REMOTE_RESULT.json','REMOTE_PROCESS.json','REMOTE_FILE_MANIFEST.json']:
 b=(P/n).read_bytes()
 d=json.loads(b)
 assert b.endswith(bytes([10]))
 assert not b.endswith(bytes([92,110]))
 rows.append({'name':n,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'full_json_parse':True,'ends_real_LF':True,'last_two_bytes_hex':b[-2:].hex()})
correction={'schema':'repo-audit.static-metadata-framing-correction.v1','original_installer_metadata_is_valid':True,'originals_unchanged':True,'affected_original_count':0,'explanation':'The earlier commentary and provisional METADATA_FRAMING_NOTE anticipated a literal backslash-n suffix from escaped tool display. Direct original-byte checks disprove that inference: all eight metadata originals parse without trimming and end with real LF. The fallback parser was never used. No source, installed file, normal job or original result was changed or rerun.','original_control_checks':rows}
cor=save('METADATA_FRAMING_CORRECTION.json',correction)
prior=json.loads((P/'STATIC_READBACK.json').read_bytes())
assert prior['metadata_framing_issue']['affected_originals']==[]
prior['metadata_framing_issue']=None
prior['metadata_framing_correction']=cor
prior['metadata_full_json_and_LF_checks']=rows
prior['additional_metadata_checks']=16
prior['total_checks']=prior['check_count']+16
final=save('STATIC_READBACK_FINAL.json',prior)
controls=json.loads((P/'NORMAL_CONTROLS.original.json').read_bytes())
controls['source_install_readback']={'checks':prior['total_checks'],'source_members':15,'templates':4,'archive_sha256':'ffda5d7d659089c8a2e7e040d2a4eb5043568ca04969cb2c7282a39500b458f5','metadata_full_json_parse_and_real_LF_verified':True,'candidate_work_calls':0}
ctrl=save('NORMAL_CONTROLS_FINAL.json',controls)
print(json.dumps({'correction':cor,'final':final,'controls':ctrl,'passed':True,'checks':prior['total_checks']}))
