"""Package only saved local functional evidence; never import product code."""
import difflib,hashlib,json,os,stat,zipfile
from pathlib import Path
root=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def git(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def put(name,obj):
    p=root/name;p.write_text(json.dumps(obj,indent=2,sort_keys=True)+'\n');return p
reports=[json.loads((root/p/'RESULT.json').read_bytes()) for p in ('actual','actual_v2','normal_completion')]
private=json.loads((root/'actual_v2/private.final.json').read_bytes())
old=json.loads((root/'normal_completion/old.final.json').read_bytes())
new=json.loads((root/'normal_completion/new.final.json').read_bytes())
checks=[x for p in ('actual','actual_v2','normal_completion') for x in json.loads((root/p/'CHECKS.json').read_bytes())]
assert private['state']==old['state']==new['state']=='succeeded'
assert reports[2]['passed'] is True
assert len(checks)==155 and sum(x['passed'] for x in checks)==154
assert sum(r['engineering_wall_seconds'] for r in reports)<30
summary={'schema':'hepta-colab-private-local-mock-review-v1','status':'LOCAL_FUNCTIONAL_SCOPE_PASSED_WITH_RETAINED_HARNESS_CORRECTIONS',
 'frozen_package':'74a4871feadf3584ee14bcf3b920feefa710d03b','frozen_package_unchanged':True,
 'actual_cloud':False,'sdk_or_auth':False,'production_edits':False,'ref_updates':False,
 'ast_distinct_postimages':8,'declared_input_bytes':1856,'whole_input_zip_bytes':2483,
 'functional_execution_wall_seconds':sum(r['engineering_wall_seconds'] for r in reports),
 'check_records':155,'positive_records':154,'retained_fixture_failure_records':1,
 'actual_local_child_starts':4,'benign_task_successes':3,'failed_before_task_code':1,
 'private_job_id':private['job_id'],'old_normal_job_id':old['job_id'],'new_normal_job_id':new['job_id'],
 'full_adoption_module_executed':False,'isolated_actual_adoption_plan_method_executed':True,
 'installed_contents_upload_signature_verified':False,
 'product_source_delta':None,'rational32_publishable_delivery':'3f59aeebc0cd56385bb7a0d47450ef4af6e8c1f7'}
put('REPORT.json',summary)
before=(root/'validate_local.attempt1.py').read_text().splitlines(keepends=True)
after=(root/'validate_local.py').read_text().splitlines(keepends=True)
(root/'HARNESS_EXACT_DIFF.patch').write_text(''.join(difflib.unified_diff(before,after,fromfile='validate_local.attempt1.py',tofile='validate_local.py')))
excluded={'ALL_SAVED_ORIGINALS.zip','ARCHIVE_INDEX.json','DELIVERY.json','upload_texts.json'}
files=sorted(p for p in root.rglob('*') if p.is_file() and p.name not in excluded and '__pycache__' not in p.parts)
rows=[]
archive=root/'ALL_SAVED_ORIGINALS.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_STORED,allowZip64=False) as z:
    for p in files:
        raw=p.read_bytes();name=p.relative_to(root).as_posix()
        i=zipfile.ZipInfo(name,(1980,1,1,0,0,0));i.create_system=3;i.external_attr=(stat.S_IFREG|0o600)<<16
        z.writestr(i,raw);rows.append({'name':name,'bytes':len(raw),'sha256':sha(raw),'computed_git_blob':git(raw)})
raw=archive.read_bytes()
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None and z.namelist()==[x['name'] for x in rows]
    for row in rows:assert sha(z.read(row['name']))==row['sha256']
index={'schema':'hepta-local-mock-saved-evidence-archive-v1','files':rows,'file_count':len(rows),
       'expanded_bytes':sum(x['bytes'] for x in rows),'archive':{'name':archive.name,'bytes':len(raw),'sha256':sha(raw),'computed_git_blob':git(raw)},
       'all_crc_and_full_member_sha_verified':True,'computed_member_git_ids_are_not_claimed_published':True}
put('ARCHIVE_INDEX.json',index)
print(json.dumps({'report':summary,'archive':index['archive'],'files':len(rows),'expanded_bytes':index['expanded_bytes']}))
