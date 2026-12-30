import hashlib,json,pathlib,subprocess,sys
p=json.load(sys.stdin)
C=pathlib.Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229');P=C/'compute_execute_publication_preparation_v1';D=C/'compute_execute_control_publication_v1'
CAN='research/ndu_portfolio_continuation_20261229/compute_execute_control_v1'
S=C/'compute_execute_control_source_v1';A=C/'execution/compute_execute_control_derived_actual_v1';PUB=C.parent/'publication-main-20261229-v4'
def ident(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),git_blob_sha1=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest())
def fid(q):return dict(path=str(q),**ident(q.read_bytes()))
def save(q,b):
 q.parent.mkdir(parents=True,exist_ok=True)
 with q.open('xb') as f:f.write(b)
def js(q,x):save(q,(json.dumps(x,indent=2,sort_keys=True,ensure_ascii=False)+'\n').encode())
assert not D.exists();D.mkdir();rows=[]
def add(q,rel,group):
 raw=q.read_bytes();dest=CAN+'/'+rel;target=D/dest;save(target,raw);lines=len(raw.splitlines())
 rows.append(dict(relative_path=dest,source_path=str(q),original_path=str(q),snapshot_path=str(target),publication_precondition='absent',group=group,lines=lines,nonmechanical_lines=lines if q.suffix in {'.py','.md'} else 0,**ident(raw)))
assert fid(P/'INVENTORY_V1.json')['sha256']=='4cd49844b57bd50e05ef4a02f08e830592196cdcd8a175ed28b0aa9006e02704'
inv=json.loads((P/'INVENTORY_V1.json').read_text())
for label in ['source','actual']:
 for row in inv[label]:
  q=pathlib.Path(row['path']);assert ident(q.read_bytes())=={k:row[k] for k in ['bytes','sha256','git_blob_sha1']}
  add(q,('' if label=='source' else 'actual_rog_v1/')+q.name,'theory' if q.suffix=='.md' else 'execution' if q.suffix=='.py' else 'metadata')
for name in ['process.stdout.log','process.stderr.log']:add(A/'operator_records_v1'/name,'actual_rog_v1/'+name,'metadata')
review=C/'root_compute_execute_review_v1/REVIEW.json';assert fid(review)['sha256']=='8f10aafd1d6db43d0d46915e6bc82d3d75e4e70ffb750138c7025ec8099894b9'
add(review,'source_review/ROOT_SOURCE_REVIEW_V1.json','metadata')
deps=json.loads(review.read_text())['original_input_identities'];assert len(deps)==7
references={}
for name,row in deps.items():
 q=pathlib.Path(row['path']);assert fid(q)['bytes']==row['bytes'] and fid(q)['sha256']==row['sha256']
 references[name]=dict(**row,payload_duplicated_here=False,retained_original=True)
js(P/'INPUT_PUBLICATION_REFERENCES_V1.json',dict(schema='hepta.compute-execute-publication-input-references.v1',files=references,scientific_reexecution=False))
add(P/'INPUT_PUBLICATION_REFERENCES_V1.json','INPUT_PUBLICATION_REFERENCES_V1.json','metadata')
save(P/'README_ZH.md',p['readme'].encode());add(P/'README_ZH.md','README_ZH.md','theory')
save(P/'BUILD_PUBLICATION_V1.py',p['builder'].encode());add(P/'BUILD_PUBLICATION_V1.py','publication_tools/BUILD_PUBLICATION_V1.py','execution')
add(P/'INVENTORY_V1.json','publication_tools/INVENTORY_V1.json','metadata')
groups=[]
for name,message in [('theory','docs(research): bound planning costs under the original NDU objective'),('execution','test(research): retain exact sealed planning-work derivation'),('metadata','chore(research): seal compute-execute evidence and source identities')]:
 rr=[r for r in rows if r['group']==name];count=sum(r['nonmechanical_lines'] for r in rr);assert count<=500
 groups.append(dict(name=name,message=message,file_count=len(rr),nonmechanical_lines=count))
head=subprocess.check_output(['git','-C',str(PUB),'rev-parse','refs/remotes/origin/main'],text=True).strip()
assert not subprocess.check_output(['git','-C',str(PUB),'ls-tree','-r','--name-only',head,'--',CAN],text=True).strip()
m=dict(schema='hepta.publication-manifest.v1',source_directory=str(D),destination_directory='',canonical_research_directory=CAN,required_base_main=head,files=rows,file_count=len(rows),total_bytes=sum(r['bytes'] for r in rows),groups=groups,manifest_self_group='metadata',expected_existing_git_blobs={},publication_preconditions={'all_paths':'absent'},input_publication_references=CAN+'/INPUT_PUBLICATION_REFERENCES_V1.json',private_payload_files=[],new_scientific_runs=0,readme=fid(P/'README_ZH.md'),original_derivation=fid(A/'DERIVED_THRESHOLDS.json'))
mp=D/CAN/'PUBLICATION_MANIFEST_V1.json';js(mp,m)
assert {r['relative_path'] for r in rows}|{str(mp.relative_to(D))}=={str(q.relative_to(D)) for q in D.rglob('*') if q.is_file()}
for r in rows:
 raw=(D/r['relative_path']).read_bytes();assert raw==pathlib.Path(r['source_path']).read_bytes() and ident(raw)=={k:r[k] for k in ['bytes','sha256','git_blob_sha1']}
result=dict(all_passed=True,manifest=fid(mp),readme=fid(D/CAN/'README_ZH.md'),file_count=len(rows),total_bytes=m['total_bytes'],groups=groups,all_seven_inputs_unchanged=True,scientific_execution=0,git_mutations=0)
js(P/'PREPARE_RECEIPT_V1.json',result);print(json.dumps(result,ensure_ascii=False))
