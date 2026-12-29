"""Package saved evidence only. No model, reader, training or native execution."""
from pathlib import Path
import hashlib
import json
import shutil
import zipfile

B=Path(__file__).resolve().parents[1]
O=Path(__file__).resolve().parent
PREFIX='experiments/multimodal_output_portfolio/continuation_actual_29c216_v54/coupled_control_and_qualified_kernels_v1/'

def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),
                git_blob_sha=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest())
def serialized(obj): return (json.dumps(obj,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode()
def zwrite(z,name,raw):
    info=zipfile.ZipInfo(name,(1980,1,1,0,0,0))
    info.compress_type=zipfile.ZIP_DEFLATED
    info.external_attr=0o100644<<16
    z.writestr(info,raw,compresslevel=6)

groups={
 'ordinary_B/AVAILABLE_ACTUAL.zip':[
  'root_hard_quality_sidecar_v1r1_execution','root_hard_quality_saved_v1r1_execution',
  'runtime_hia/hard_quality_sidecar_producer_actual_readback_v1r1',
  'runtime_hia/hard_quality_sidecar_saved_actual_readback_v1r1'],
 'current_parent_reader/AVAILABLE_ACTUAL_AND_PRIOR_FAILURE.zip':[
  'root_current_parent_negative_acks_v1r1_execution','root_current_parent_negative_acks_v1_execution',
  'ndu_theory/current_parent_negative_acks_reader_readback_v1r1',
  'ndu_theory/current_parent_negative_acks_metadata_readback_v1r1'],
 'hia_factorized/COMPLETE_NATIVE_AND_WORKLOAD_ACTUAL.zip':[
  'root_hia_gplus_support2_factorized_v1_execution',
  'ndu_theory/hia_gplus_factorized_measurements_readback_v1'],
 'joint_law_actual/COMPLETE_COLAB_ACTUAL.zip':[
  'root_trainable_joint_law_colab_v1r1_execution',
  'ndu_theory/trainable_joint_law_colab_actual_readback_v1'],
}
scope={
 'ordinary_B':'All currently collected producer/reader small originals and full reports, transports, root source/input/actual reviews. The complete remote science and reader ZIP bodies are not locally present.',
 'current_parent_reader':'Complete locally retained source/metadata/reader originals including the prior failed reader. Whole remote science and independent-reader ZIP bodies are not locally present.',
 'hia_factorized':'Complete native proof output, final ELF and all 145 measured cases. The cost-ledger transport is partial and supplies no performance claim.',
 'joint_law_actual':'The entire 24-member Colab science/reader bundle, decoded result, full chunk transport, runtime receipts and owned-resource release.',
}
plan=[];archives=[]
def add(src,dest):
    raw=src.read_bytes();dst=O/'actual_candidate'/dest;dst.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(src,dst)
    assert dst.read_bytes()==raw
    plan.append(dict(source=str(src),local=str(dst),path=PREFIX+dest,**pin(raw),existing_blob=False))

for dest,roots in groups.items():
    target=O/'actual_frozen'/dest;target.parent.mkdir(parents=True,exist_ok=True)
    files={}
    for root in roots:
        folder=B/root;assert folder.is_dir()
        for path in sorted(folder.rglob('*')):
            if not path.is_file() or '__pycache__' in path.parts: continue
            assert not path.is_symlink()
            name=path.relative_to(B).as_posix();assert name not in files
            files[name]=path.read_bytes()
    meta=dict(schema='ndu.checkpoint25.actual-original-package.v1',scope=scope[dest.split('/')[0]],
              source_roots=roots,files={n:pin(raw) for n,raw in files.items()},
              originals=len(files),new_scientific_execution=False)
    with zipfile.ZipFile(target,'w') as z:
        for name,raw in files.items():zwrite(z,name,raw)
        zwrite(z,'PACKAGE_INDEX.json',serialized(meta))
    with zipfile.ZipFile(target) as z:
        assert z.testzip() is None and len(z.namelist())==len(files)+1
        for name,raw in files.items():assert z.read(name)==raw
        assert json.loads(z.read('PACKAGE_INDEX.json'))==meta
    archives.append(dict(destination=dest,originals=len(files),expanded_bytes=sum(map(len,files.values())),**pin(target.read_bytes()),scope=meta['scope']))
    add(target,dest)

for source,dest in [
 ('root_hard_quality_saved_v1r1_execution/ROOT_ACTUAL_ADMISSION.json','ordinary_B/ROOT_ACTUAL_ADMISSION.json'),
 ('root_current_parent_negative_acks_v1r1_execution/ROOT_ACTUAL_ADMISSION.json','current_parent_reader/ROOT_ACTUAL_ADMISSION.json'),
 ('root_hia_gplus_support2_factorized_v1_execution/ROOT_ACTUAL_ADMISSION.json','hia_factorized/ROOT_ACTUAL_ADMISSION.json'),
 ('root_trainable_joint_law_colab_v1r1_execution/ROOT_ACTUAL_ADMISSION.json','joint_law_actual/ROOT_ACTUAL_ADMISSION.json'),
 ('repo_audit/current_parent_saved_negative_acks_v1_delivery/SOURCE_ORIGINALS.zip','current_parent_reader/PRIOR_DF27_FAILED_READER_SOURCE.zip'),
 ('ndu_theory/trainable_joint_law_colab_carrier_v1_delivery/SOURCE_ORIGINALS.zip','colab_carrier/PRIOR_C7FD_SOURCE_ONLY_REJECTED.zip'),
 ('repo_audit/trainable_joint_law_colab_carrier_peer_v1/PEER_ORIGINALS.zip','colab_carrier/PRIOR_C7FD_PEER_REVIEW.zip'),
 ('root_publication_v54_checkpoint25/README_ZH.md','README_ZH.md'),
 ('root_publication_v54_checkpoint25/build_actual_publication.py','publication/BUILD_ACTUAL_PUBLICATION.py'),
]:add(B/source,dest)

review=dict(schema='ndu.checkpoint25.actual-package-review.v1',passed=True,archives=archives,
            all_included_originals_byte_identical=True,all_new_packages_full_CRC_and_EOF_checked=True,
            prior_failures_preserved=True,source_commit='bc08f9594836dc3566819ade929582bab8fd72fa')
(O/'ACTUAL_PACKAGE_REVIEW.json').write_bytes(serialized(review))
add(O/'ACTUAL_PACKAGE_REVIEW.json','publication/ACTUAL_PACKAGE_REVIEW.json')
assert len({x['path'] for x in plan})==len(plan)
(O/'ACTUAL_UPLOAD_PLAN.json').write_bytes(serialized(plan))
print(json.dumps(dict(files=len(plan),bytes=sum(x['bytes'] for x in plan),archives=archives),ensure_ascii=False))
