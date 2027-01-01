from pathlib import Path
import json,hashlib,datetime,subprocess
P=Path('/home/alex/.config/heptatrader-laya-resident/b1c42280d39265fc04de8c070377e6aeaa2bad87ce7a4dfbbdb8ca8e35963172.json')
PINS={"learn/laya_cell/model.py":"64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d","learn/laya_cell/resident_model.py":"5d4c0dc65fd5b765f4f01e949220854a352ef5cb2e984e5551d2470ec4f34cdb","learn/laya_cell/resident_predict.py":"5aeaf0649edc3e9064b94e250c52962a6b19cc36518365230ac58135e5bf88c7","learn/laya_cell/resident_price_calibration.py":"e4a83db996d36c5079691c6dc273de8097f58264f8b1b6c7f1361f49fa421bf1","learn/laya_cell/resident_price_calibration_v3.py":"623e2e871644d6f68efaba91e331150da0a453b557155aec4665b21b28dd0a96","learn/laya_cell/resident_parent_calibration.py":"b8de3e60747aa8dea0fe7e0f9b90f33b34b49e399efa700a1b45f1ad83f08566","learn/laya_cell/resident_action_v2_research.py":"57107c7d5ba3eb72dd20ca7985a454f7c70b9c57dcfe417454fa49396edd5674","learn/laya_cell/dataset.py":"bdc75bbfbe2b6d6ff674d36b86ddc5502f263cb5cca7ba3f01fb9cb878fea22b","learn/laya_cell/resident_price_input.py":"6f0f08807f00270da381e7fbc0add6f48d19636528de23382556e2c58f396d62"}
def pinned(path,cap):
 s=path.stat()
 if s.st_size>cap:raise ValueError('CAP')
 b=path.read_bytes();t=path.stat()
 if (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)!=(t.st_dev,t.st_ino,t.st_size,t.st_mtime_ns,t.st_ctime_ns):raise ValueError('CHANGED')
 return b,{'path':str(path),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'version':':'.join(map(str,(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)))}
b,identity=pinned(P,262144);j=json.loads(b)
out={'schema':'hepta.pocket-live-trainer-original-config-binding.v4','utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'config_identity':identity,
 'matches_previous_original_config':identity['sha256']=='ffde1187e1fc0d28c893328920ae0f6a6a70615adad51fadcdfc85287bd54527',
 'selected_config':{k:j.get(k) for k in ('schema','runtime_directory','base_directory','initial_parent_directory','parent_directory','baseline_directory','state_root','canonical_owner_state','automatic_trading')},
 'canonical_owner_endpoint_is_null':j.get('canonical_owner_endpoint') is None,'runtime_source_checks':[],
 'model_imports':0,'model_forwards':0,'private_rows_read':0,'base_bytes_read':0,'candidate_changes':0}
runtime=Path(j['runtime_directory'])
if not str(runtime).startswith('/home/alex/.local/share/heptatrader/laya-resident/releases/'):raise ValueError('EXPECTED_KNOWN_RELEASE_ROOT')
for name,want in PINS.items():
 b,d=pinned(runtime/name,131072);d.update(frozen_job_sha256=want,matches_frozen_job=d['sha256']==want,declared_current_config_sha256=j.get('runtime_sha256',{}).get(name),matches_current_config=d['sha256']==j.get('runtime_sha256',{}).get(name));out['runtime_source_checks'].append(d)
for unit in ('heptatrader-laya-trainer.service','heptatrader-laya-evaluator.service'):
 p=subprocess.run(['/usr/bin/systemctl','--user','show',unit,'--property=MainPID','--value'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=5)
 pid=p.stdout.strip()
 if not pid.isdigit() or int(pid)<=0:continue
 b=(Path('/proc')/pid/'cmdline').read_bytes()
 if len(b)>65536:raise ValueError('CMDLINE_CAP')
 args=[a.decode() for a in b.split(b'\0') if a]
 out.setdefault('actual_source_path_arguments',{})[unit]=[a for a in args if a.startswith('/home/alex/.local/share/heptatrader/') and a.endswith('.py')]
print(json.dumps(out,sort_keys=True))
