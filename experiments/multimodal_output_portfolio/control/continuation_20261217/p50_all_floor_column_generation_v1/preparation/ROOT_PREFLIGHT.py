import ast,hashlib,json,sys,pathlib
p=pathlib.Path('.audit_tmp/p50_all_floor_column_generation_v1')
rows=[]
for name,want in [('p50_all_floor_solver.py','b380a46fa9b45a1baf5db4a183c8d9bcb2c85ccd'),('launcher.py','be71809d535ae5835b1ba8d7d4a1bd18b795dc11'),('INPUT.json','1f228a7e63e9d468874104504a033b0b79709fb0'),('RUN.json','e3c0850621a9cee0600db2fb39ab312f88dd90d5'),('PROCESS.json','54eefbda531f9cd0fd7edd53514c06ab644c4cd3')]:
 b=(p/name).read_bytes(); g=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest(); assert g==want; rows.append({'name':name,'git_blob':g,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
 if name.endswith('.py'): ast.parse(b,filename=name)
spec=json.loads((p/'INPUT.json').read_bytes()); run=json.loads((p/'RUN.json').read_bytes()); proc=json.loads((p/'PROCESS.json').read_bytes()); data=[]
for k,v in spec['files'].items():
 b=(pathlib.Path(run['data_root'])/v['relative']).read_bytes(); assert len(b)==v['bytes'] and hashlib.sha256(b).hexdigest()==v['sha256'] and hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==v['git_blob']; data.append({'role':k,**v})
assert len(data)==10 and sum(x['bytes'] for x in data)==1321948 and sys.version_info[:3]==(3,12,16)
assert run['child_argv']==proc['actual_child_python_argv_required'] and not pathlib.Path(run['child_out']).exists() and not pathlib.Path(run['parent_out']).exists()
r={'schema':'hepta.p50.root-byte-and-syntax-preflight.v1','status':'PASS_PREPARED_NOT_EXECUTED','files':rows,'inputs':data,'AST_parse_count':2,'candidate_imports':0,'candidate_executions':0,'both_outputs_absent':True,'python_version':sys.version}
with (p/'ROOT_PREFLIGHT.json').open('x') as f: json.dump(r,f,indent=2); f.write('\n')
print(json.dumps({'status':r['status'],'files':len(rows),'inputs':len(data),'AST':2,'candidate_executions':0}))
