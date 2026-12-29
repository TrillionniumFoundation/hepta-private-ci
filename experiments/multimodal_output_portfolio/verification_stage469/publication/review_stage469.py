"""Root metadata and original-byte review; does not import candidate modules."""
from pathlib import Path
import hashlib,json,zipfile
B=Path(__file__).resolve().parent
O=B/'root_stage469_reviews'
CHECKS=[]
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def load(p):return json.loads(Path(p).read_bytes())
def check(path,want):
    p=Path(path);got=pin(p.read_bytes());assert got=={k:want[k] for k in ('bytes','sha256')},str(p)
    CHECKS.append({'path':str(p),'identity':got});return got
def walk(v):
    if isinstance(v,dict):
        if isinstance(v.get('path'),str) and v['path'].startswith(str(B)+'/') and 'bytes' in v and 'sha256' in v:check(v['path'],v)
        for x in v.values():walk(x)
    elif isinstance(v,list):
        for x in v:walk(x)
def rows(v):
    return [{'name':k,**x} for k,x in v.items()] if isinstance(v,dict) else v
def whole_zip(path,raw_rows):
    entries=rows(raw_rows)
    with zipfile.ZipFile(path) as z:
        assert len(z.namelist())==len(set(z.namelist()))==len(entries)
        assert set(z.namelist())=={x['name'] for x in entries}
        for r in entries:assert pin(z.read(r['name']))=={k:r[k] for k in ('bytes','sha256')},r['name']
    return len(entries)
def normal(folder,status_name,logs_name,job):
    def tool(n):
        x=load(folder/n);assert not x.get('isError');return json.loads(x['content'][0]['text'])
    s,l=tool(status_name),tool(logs_name)
    assert s['job_id']==l['job_id']==job and s['state']=='succeeded' and s['exit_code']==0
    assert all(s[k] is True for k in ('output_complete','output_durable','terminal_publication_confirmed'))
    assert all(s[k] is False for k in ('timed_out','cancelled','automatic_retry'))
    result={}
    for k in ('stdout','stderr'):
        a=l[k];b=bytes.fromhex(a['bytes_hex']);n=len(b)
        assert a['offset']==0 and a['next_offset']==a['size']==n and a['eof'] and a['text'].encode()==b
        assert s['log_bytes'][k]=={'seen':n,'stored':n} and s['log_synced'][k] and not s['log_truncated'][k] and s['log_errors'][k] is None
        result[k]=n
    return result
def main():
    O.mkdir(exist_ok=True)
    handoffs=[
      ('ndu_four_modal_actuator_v2r2_recovery/HANDOFF.json',5500,'37f47fbb39ac27fd9b91ec573eb2bbe055b10e537291ff4076b891a1c20ba53e'),
      ('repo_audit_modal4_B_recovery_peer_v2r2/HANDOFF.json',1829,'00a21168b7d8c643ed231dd00bfefbbeca439c20bcf73b9b0dd8e9819f664d75'),
      ('repo_audit_modal4_B_failure_readonly_v1/HANDOFF.json',5484,'4a80a7da6395f6656d0664a00bdba6c8cbea2e861773a9f8f1867ab042b01241'),
      ('runtime_hia_colab_prospective_allocation_v1/HANDOFF.json',17598,'838e48518177382db67e6cd7883a431cd1478adb744bed8d94470b452047dd64')]
    for name,n,sha in handoffs:
        p=B/name;check(p,{'bytes':n,'sha256':sha});walk(load(p))
    new=B/'ndu_four_modal_actuator_v2r2_recovery';old=B/'ndu_four_modal_actuator_v2r1_runner'
    # Read original manifests from the new pinned inheritance copies; original
    # source/executor values are also checked against their frozen local files.
    old_sources=load(new/'source/bindings/RECOVERY_PRIOR_SOURCE_MANIFEST.original.json')['files']
    old_exec=load(new/'source/bindings/RECOVERY_PRIOR_EXECUTOR_MANIFEST.original.json')['files']
    now=load(new/'source/SOURCE_MANIFEST.json')['files'];exe=load(new/'execution/EXECUTOR_MANIFEST.json')['files']
    for root,items in [(new/'source',now),(new/'execution',exe)]:
        for name,value in items.items():check(root/name,value)
    changed={k for k,v in old_sources.items() if now[k]!=v}
    assert changed=={'research/mm4_targets.py','runner/mm4_artifacts.py','runner/run_modal4.py'}
    assert len(now)==80 and len(exe)==6 and len(set(now)-set(old_sources))==4
    assert {k for k in old_exec if exe[k]!=old_exec[k]}=={'PLAN.json','execute_modal4.py'}
    assert len(old_sources)-len(changed)+sum(exe[k]==old_exec[k] for k in old_exec)==77
    for name,value in load(new/'DELIVERY_MANIFEST.json')['files'].items():check(new/name,value)
    fail=B/'repo_audit_modal4_B_failure_readonly_v1';idx=load(fail/'PUBLICATION_INDEX.json')
    assert idx['excluded_private_raw_science_archives_and_descriptor_bodies'] is True
    for name,value in idx['files'].items():check(value['path'],value)
    failmf=load(fail/'readback/FILE_MANIFEST.json')['files']
    failrows={**failmf,'FILE_MANIFEST.json':pin((fail/'readback/FILE_MANIFEST.json').read_bytes())}
    failed_members=whole_zip(fail/'READONLY.original.zip',failrows)
    cloud=B/'runtime_hia_colab_prospective_allocation_v1';cmf=load(cloud/'FILE_MANIFEST.json')
    cr=rows(cmf['members'])
    for r in cr:check(cloud/r['name'],r)
    cloud_members=whole_zip(cloud/'COMPLETE_ORIGINALS.zip',cr+[{'name':'FILE_MANIFEST.json',**pin((cloud/'FILE_MANIFEST.json').read_bytes())}])
    cloud_h=load(cloud/'HANDOFF.json')
    assert cloud_h['counts']['runtime_assign']==cloud_h['counts']['kernel_create']==1
    assert cloud_h['counts']['models']==cloud_h['counts']['scientific']==cloud_h['counts']['paid_purchase_or_upgrade']==0
    assert cloud_h['owned_runtime'] and cloud_h['owned_kernel'] and not cloud_h['actual_environment']['scientific_environment_or_encoder_qualified']
    normals={}
    for name,folder,job in [('compile','root_multinoise_native_compile_actual_v1','1a2b716945e-d253-3cf23'),('qualification','root_multinoise_native_qualification_actual_v1','1a2b71ad3a3-d253-3cf85'),('independent','root_multinoise_native_independent_readback_v1','1a2b71cec85-d253-3cfca')]:
        normals[name]=normal(B/folder,'STATUS.latest.tool.json','LOGS.latest.tool.json',job)
    nr=load(B/'root_multinoise_native_independent_readback_v1/ROOT_COMPLETE_REVIEW.json');assert nr['passed'] and nr['local_bundle_members_SHA_CRC_EOF']==143
    report={'passed':True,'local_file_pin_checks':len(CHECKS),'checks':CHECKS,
      'B_recovery_source_members':80,'B_recovery_executor_members':6,'unchanged_original_members':77,
      'B_delta_semantic_review':'Full recovery, targets, child, supervisor, complete diff, protocol, peer and input/publication/request contracts; unchanged kernel sources compared by identity.',
      'B_recovery_science_yet':False,'failed_B_stays_FAILED':True,'failed_readonly_archive_members':failed_members,
      'cloud_original_archive_members':cloud_members,'cloud_model_or_scientific_qualification':False,
      'native_actual_normal_complete_streams':normals,'native_source_and_qualification_archives_full_read_members':144,
      'native_only_synthetic_numeric_and_real_wire_scope':True,'HIA_floating_primitive_claimed':False,
      'no_new_science_or_candidate_import_in_this_review':True,'all_original_blockers_closed':False}
    (O/'ROOT_REVIEW.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='checks'},ensure_ascii=False))
if __name__=='__main__':main()
