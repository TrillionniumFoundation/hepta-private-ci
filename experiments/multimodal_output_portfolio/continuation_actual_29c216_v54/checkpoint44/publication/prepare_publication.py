"""Append reviewed theory, frozen source and complete preparation originals."""
from pathlib import Path
import gzip,hashlib,io,json,zipfile
R=Path(__file__).resolve().parent;B=R.parent;C=R/'candidate';C.mkdir(exist_ok=True)
PREFIX='experiments/multimodal_output_portfolio/continuation_actual_29c216_v54/checkpoint44/'
PARENT='2dc4d858d12b6449ff581ac4545957b3e7c401a7';TREE='08109661463e4ab489b849585babd1e4f61bf2d2'
entries=[];archives=[]
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def git(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def js(p):return json.loads(p.read_bytes())
def write(p,o):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(o,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
def add(src,dst):
 raw=src.read_bytes();target=C/dst;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
 entries.append({'path':PREFIX+dst,'local_path':str(target),'mode':'100644','type':'blob',**pin(raw),'git_blob_sha1':git(raw),'existing_blob':None})
 if dst.endswith(('.zip','.zip.gz')):
  zr=gzip.decompress(raw) if dst.endswith('.gz') else raw
  with zipfile.ZipFile(io.BytesIO(zr)) as z:
   ns=z.namelist();assert len(ns)==len(set(ns)) and z.testzip() is None
   members={n:pin(z.read(n)) for n in ns}
  archives.append({'path':dst,'transport':pin(raw),'original_zip':pin(zr),'members':members,'member_count':len(ns)})
def bundle(src,dst):
 raw=src.read_bytes();gz=gzip.compress(raw,compresslevel=9,mtime=0)
 if len(raw)>11<<20:
  parent=Path(dst).parent;parts=[]
  for i,off in enumerate(range(0,len(raw),8<<20)):
   body=raw[off:off+(8<<20)];name=Path(dst).name+'.part'+str(i).zfill(2)
   p=R/'transport'/parent/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(body)
   add(p,(parent/name).as_posix());parts.append({'name':name,'offset':off,**pin(body)})
  manifest={'schema':'ndu.lossless-archive-transport-parts.v1','original_name':Path(dst).name,'original_zip':pin(raw),'parts':parts,'scientific_source_or_archive_bytes_changed':False}
  p=R/'transport'/parent/(Path(dst).name+'.parts.json');write(p,manifest);add(p,(parent/p.name).as_posix())
  add(R/'REASSEMBLE_ARCHIVE.py',(parent/'REASSEMBLE_ARCHIVE.py').as_posix())
  assert b''.join((R/'transport'/parent/x['name']).read_bytes() for x in parts)==raw
  with zipfile.ZipFile(io.BytesIO(raw)) as z:
   ns=z.namelist();assert len(ns)==len(set(ns)) and z.testzip() is None
   members={n:pin(z.read(n)) for n in ns}
  archives.append({'path':dst,'transport_parts':parts,'manifest':(parent/p.name).as_posix(),'original_zip':pin(raw),'members':members,'member_count':len(ns)})
 elif len(raw)>1<<20 and len(gz)*10<len(raw)*9:
  p=R/'transport'/Path(dst+'.gz').name;p.parent.mkdir(exist_ok=True);p.write_bytes(gz)
  assert gzip.decompress(gz)==raw;add(p,dst+'.gz')
 else:add(src,dst)
def pack(src,name):
 assert src.is_dir(),str(src)
 buf=io.BytesIO()
 with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
  for p in sorted(src.rglob('*')):
   if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc':
    assert not p.is_symlink();i=zipfile.ZipInfo(p.relative_to(src).as_posix(),date_time=(1980,1,1,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;i.external_attr=0o100444<<16;z.writestr(i,p.read_bytes())
 p=R/name;p.write_bytes(buf.getvalue());return p
def group(src,dst,names):
 for n in names.split():add(src/n,dst+'/'+n)
def actual(src,dst,name):
 bundle(pack(src,name),dst+'/COMPLETE_ORIGINALS.zip')
 for p in sorted(src.rglob('*ADMISSION.json')):add(p,dst+'/'+p.relative_to(src).as_posix())

assert js(R/'ROOT_THEORY_AND_PEER_ADMISSIONS.json')['theory']['passed'] is True
assert js(B/'root_dynamic_share_execution_v1/ROOT_SOURCE_ADMISSION.json')['passed'] is True
for folder,name,files in [('finite_state_euler_implicit_error_v1','error','SOURCE_MANIFEST.json THEORY_ZH.md EXECUTION_PROTOCOL_ZH.md FIELD_MAPPING.json source/comparison_relations.py'),('finite_state_nonzero_beta_implicit_value_v1','implicit','SOURCE_MANIFEST.json THEORY_ZH.md IMPLEMENTATION_AND_READER_ZH.md FUTURE_EXPERIMENT_CONTRACT.json')]:
 p=B/'ndu_theory'/folder;d=B/'ndu_theory'/(folder+'_delivery')
 bundle(d/'SOURCE_ORIGINALS.zip','theory/'+name+'/SOURCE_ORIGINALS.zip');group(p,'theory/'+name,files);add(d/'HANDOFF.json','theory/'+name+'/HANDOFF.json')
actual(B/'ndu_root/finite_state_euler_implicit_error_review_v1','theory/error/root','ERROR_THEORY_ROOT_ORIGINALS.zip')
actual(B/'ndu_root/finite_state_nonzero_beta_implicit_review_v1','theory/implicit/root','IMPLICIT_THEORY_ROOT_ORIGINALS.zip')
d=B/'ndu_theory/finite_state_nonzero_beta_implicit_experiment_v1_delivery'
for n in ['SOURCE_ORIGINALS.zip','DELIVERY_ORIGINALS.zip']:bundle(d/n,'implicit_cloud/source/'+n)
group(d,'implicit_cloud/source','SOURCE_MANIFEST.json HANDOFF.json RESOURCE_CONTRACT.json NORMAL_EXECUTE_REQUEST.json')
actual(B/'root_implicit_value_execution_v1','implicit_cloud/actual','IMPLICIT_CLOUD_EXECUTION_ORIGINALS.zip')
p=B/'repo_audit/implicit_colab_original_request_reconciliation_v1';d=p/'_delivery'
bundle(d/'COMPLETE_REVIEW.zip','implicit_cloud/reconciliation/COMPLETE_REVIEW.zip')
group(p,'implicit_cloud/reconciliation','REVIEW_ZH.md REVIEW_MANIFEST.json SAVED_METADATA_REVIEW.json')
group(d,'implicit_cloud/reconciliation','HANDOFF.json HANDOFF_CORRECTED.json')

d=B/'runtime_hia/four_modal_joint_segmented_archive_source_v1_delivery'
assert gzip.decompress((d/'SOURCE_TRANSPORT.zip.gz').read_bytes())==(d/'SOURCE_ORIGINALS.zip').read_bytes()
add(d/'SOURCE_TRANSPORT.zip.gz','segmented/source/SOURCE_ORIGINALS.zip.gz')
group(d,'segmented/source','SOURCE_MANIFEST.json HANDOFF.json INSTALL_CONTRACT.json INSTALL_SOURCE.py STATIC_SOURCE_READBACK.json PARENT_DELTA_COMPLETE.json SCIENTIFIC_AND_INHERITED_SAME_BYTES.json')
for sub in ['normals','inputs']:bundle(pack(d/sub,'SEGMENTED_'+sub.upper()+'.zip'),'segmented/source/'+sub.upper()+'.zip')
p=B/'repo_audit/four_modal_segmented_install_recovery_v1';d=p/'delivery'
bundle(d/'SOURCE_ORIGINALS.zip','segmented/recovery/source/SOURCE_ORIGINALS.zip')
group(p,'segmented/recovery/source','SOURCE_MANIFEST.json README_ZH.md STATIC_REVIEW_ZH.md FAILURE_ANALYSIS.json INVARIANTS_ZH.md')
group(d,'segmented/recovery/source','HANDOFF.json STATIC_METADATA_REVIEW.json')
actual(B/'root_segmented_recovery_execution_v1','segmented/recovery/actual','SEGMENTED_RECOVERY_ACTUAL_ORIGINALS.zip')
actual(B/'root_segmented_execution_v1','segmented/actual','SEGMENTED_PREPARATION_ORIGINALS.zip')

for part,folder,root in [('first','four_modal_saved_frontier_storage_v1','root_first_frontier_execution_v1'),('second','four_modal_second_reader_storage_v1','root_second_frontier_execution_v1')]:
 d=B/'repo_audit'/folder/'delivery'
 assert gzip.decompress((d/'SOURCE_ORIGINALS.zip.gz').read_bytes())==(d/'SOURCE_ORIGINALS.zip').read_bytes()
 add(d/'SOURCE_ORIGINALS.zip.gz','frontier/'+part+'/source/SOURCE_ORIGINALS.zip.gz')
 group(d,'frontier/'+part+'/source','SOURCE_MANIFEST.json HANDOFF.json INSTALL_SOURCE.py INSTALL_RESOURCE.json NORMAL_INSTALL_REQUEST.json STATIC_READSET.json')
 bundle(pack(d/'normals','FRONTIER_'+part.upper()+'_NORMALS.zip'),'frontier/'+part+'/source/NORMALS.zip')
 assert js(B/root/'ROOT_COMPLETE_INSTALL_ADMISSION.json')['passed'] is True
 actual(B/root,'frontier/'+part+'/actual','FRONTIER_'+part.upper()+'_ACTUAL_ORIGINALS.zip')

d=B/'ndu_root/dynamic_share_forward_v1_delivery'
assert gzip.decompress((d/'SOURCE_ORIGINALS.zip.gz').read_bytes())==(d/'SOURCE_ORIGINALS.zip').read_bytes()
add(d/'SOURCE_ORIGINALS.zip.gz','dynamic/source/SOURCE_ORIGINALS.zip.gz')
group(d,'dynamic/source','SOURCE_MANIFEST.json HANDOFF.json FINAL_DELIVERY.json INSTALL_CONTRACT.json NORMALS_READBACK.json TRANSPORT_READBACK.json')
bundle(pack(d/'normals','DYNAMIC_NORMALS.zip'),'dynamic/source/NORMALS.zip')
add(B/'root_dynamic_share_execution_v1/ROOT_SOURCE_ADMISSION.json','dynamic/root/ROOT_SOURCE_ADMISSION.json')
actual(B/'ndu_root/dynamic_share_reader_review_v1','dynamic/root/saved_math','DYNAMIC_SAVED_MATH_ROOT_ORIGINALS.zip')
d=B/'ndu_theory/dynamic_share_saved_value_peer_v1_delivery'
bundle(d/'PEER_ORIGINALS.zip','dynamic/peer_math/PEER_ORIGINALS.zip')
group(d,'dynamic/peer_math','REVIEW_ZH.md SOURCE_MANIFEST.json HANDOFF.json FINDINGS_AND_CLOSURE.json')
for folder,name,manifest,whole,metadata in [('dynamic_share_outer_peer_v1','outer_previous','REVIEW_MANIFEST.json','COMPLETE_REVIEW.zip','STATIC_METADATA_REVIEW.json'),('dynamic_share_saved_consumer_peer_v1','saved_complete','PEER_MANIFEST.json','COMPLETE_PEER.zip','METADATA_VERIFICATION.json')]:
 p=B/'repo_audit'/folder;d=p/'_delivery'
 bundle(d/whole,'dynamic/peer_'+name+'/'+whole)
 group(p,'dynamic/peer_'+name,'REVIEW_ZH.md '+manifest+' '+metadata)
 add(d/'HANDOFF.json','dynamic/peer_'+name+'/HANDOFF.json')

group(B/'root_publication_v54_checkpoint43','publication/parent_checkpoint43','ROOT_PUBLICATION_COMPLETE.json COMMIT_CREATE.original.json TREE_CREATE.original.json REF_AFTER.original.json')
group(R,'publication','VERIFY_THEORY_AND_PEERS.py VERIFY_DS_COMPLETE_SOURCE.py ROOT_THEORY_AND_PEER_ADMISSIONS.json REF_BEFORE.original.json MAIN_REF_BEFORE.original.json PARENT_COMMIT.original.json TRANSPORT_LIMIT.original.json UPLOAD_PLAN.before_transport_split.original.json')
add(R/'REPORT_ZH.md','REPORT_ZH.md')
write(R/'ARCHIVE_COVERAGE.json',{'schema':'ndu-cp44-complete-archive-coverage-v1','archives':archives})
add(R/'ARCHIVE_COVERAGE.json','publication/ARCHIVE_COVERAGE.json');add(Path(__file__),'publication/prepare_publication.py')
assert len({e['path'] for e in entries})==len(entries)
write(R/'UPLOAD_PLAN.json',{'schema':'ndu-cp44-append-only-upload-plan-v1','repository':'TrillionniumFoundation/hepta-private-ci','branch':'research/ndu-output-control-20261225-29c216','parent':PARENT,'base_tree':TREE,'prefix':PREFIX,'force_push':False,'root_is_only_ref_writer':True,'entries':entries})
print(json.dumps({'entries':len(entries),'bytes':sum(e['bytes'] for e in entries),'whole_archives':len(archives)},ensure_ascii=False))
