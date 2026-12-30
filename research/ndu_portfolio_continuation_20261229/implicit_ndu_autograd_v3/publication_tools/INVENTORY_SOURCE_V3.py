import hashlib,json,pathlib,zipfile
C=pathlib.Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
P=C/'implicit_autograd_publication_preparation_v3';P.mkdir(exist_ok=False)
roots={
'core_v1':C/'ndu_implicit_autograd_source_v1',
'core_v2':C/'ndu_implicit_autograd_source_v2',
'science_v1':C/'ndu_implicit_autograd_qualification_source_v1',
'science_v2':C/'ndu_implicit_autograd_qualification_source_v2',
'science_v3':C/'ndu_implicit_autograd_qualification_source_v3',
'transport':C/'ndu_implicit_autograd_transport_source_v3',
'bundle':C/'execution/implicit_autograd_qualification_bundle_v3',
'actual':C/'execution/implicit_autograd_qualification_actual_rog_v3',
'source_reviews':C/'general_solver_reviews_v1/implicit_autograd_v1',
'actual_review':C/'general_solver_reviews_v1/implicit_autograd_actual_v3',
'proof':C/'implicit_ndu_gradient_error_source_v1',
'proof_review':C/'general_solver_reviews_v1/implicit_gradient_error_v1',
'root_transport':C/'root_autograd_transport_review_v3',
'env_cloud_v1':C/'execution/implicit_autograd_environment_cloud_v1',
'env_cloud_v2':C/'execution/implicit_autograd_environment_cloud_v2',
'env_prepare_v1':C/'execution/implicit_autograd_environment_rog_prepare_v1',
'env_prepare_v2':C/'execution/implicit_autograd_environment_rog_prepare_v2',
'env_actual':C/'execution/implicit_autograd_environment_actual_rog_v1'}
def ident(f):
 b=f.read_bytes();return dict(path=str(f),bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),git_blob_sha1=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest(),lines=len(b.splitlines()))
out={}
for label,root in roots.items():
 rows=[]
 if root.exists():
  for f in sorted(root.rglob('*')):
   if not f.is_file() or f.is_symlink() or '__pycache__' in f.parts:continue
   rel=f.relative_to(root).as_posix()
   if label=='actual' and (rel.startswith('implicit_autograd_work/') or rel.startswith('implicit_ndu_work/') or '/science_repo/' in rel):continue
   if f.suffix in {'.pt','.npz','.sqlite','.db'}:continue
   rows.append(dict(relative_path=rel,**ident(f)))
 out[label]=dict(root=str(root),exists=root.exists(),files=rows)
A=roots['actual'];Q=A/'public_review'
q=json.loads((Q/'results/QUALIFICATION.json').read_text())
out['actual_metadata']=dict(qualification_keys=list(q),elapsed_seconds=q['elapsed_seconds'],environment=q['environment'],dependence=q['dependence'],single_cases=q['single_cases'],shared=q['shared'],trace_records=q['core_trace_records'],claims={k:q[k] for k in ['full_gradient_error_theorem_claim','real_hcsn_content_training_performed']},supervisor=json.loads((Q/'SUPERVISOR_RECEIPT.json').read_text()))
Z=A/'implicit_ndu_public_results.zip'
with zipfile.ZipFile(Z) as z:
 assert z.testzip() is None
 members=[]
 for n in z.namelist():
  b=z.read(n); p=Q/n
  assert p.is_file() and p.read_bytes()==b,n
  members.append(dict(member=n,**ident(p)))
out['public_archive']=dict(**ident(Z),members=members,all_extracted_exact=True)
f=P/'INVENTORY_V3.json';f.write_text(json.dumps(out,sort_keys=True,indent=2)+'\n')
print(json.dumps(dict(inventory=ident(f),roots={k:dict(root=v['root'],exists=v['exists'],file_count=len(v['files']),files=[{x:y for x,y in r.items() if x in ('relative_path','bytes','sha256','lines')} for r in v['files']]) for k,v in out.items() if isinstance(v,dict) and 'root' in v},archive=dict(sha256=out['public_archive']['sha256'],members=[r['member'] for r in members]),actual_keys=out['actual_metadata']['qualification_keys'])))
