"""Freeze the two untouched rulegen trajectories in a new CPU resource epoch."""
from pathlib import Path
import ast,hashlib,json,tarfile
HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'wsp_scan_strong_r2_20261222_a467'
ASSET='/home/qian-qi/wsp_scan_strong_cpu_r2_20261222_a467/assets_stage_v1'
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
support=(HERE/'cpu_epoch_v2/cpu_support.py').read_text()
worker=(HERE/'cpu_epoch_v2/cpu_worker.py').read_text()
assert support.count('(900, 901)')==1 and support.count('(3*1024**3, 3*1024**3)')==1
support=support.replace('(900, 901)','(5000, 5001)').replace('(3*1024**3, 3*1024**3)','(7*1024**3, 7*1024**3)')
out=HERE/'rulegen_cpu_epoch_v1';out.mkdir(exist_ok=False);(out/'drivers').mkdir()
items=[];comparisons=[]
for old in sorted((OLD/'frozen').glob('rulegen_grad_full_lr*.py')):
    tree=ast.parse(old.read_text());constants={n.targets[0].id:ast.literal_eval(n.value) for n in tree.body[:3]}
    f=constants['FROZEN'];original=dict(f)
    assert f['fit_rows']==2065 and f['checkpoints']==[10,30,100,300] and f['permitted_coordinates']==803975
    f.update(schema='hepta.scan.rulegen-cpu-resource-epoch.v1',provider='hepta-runtime',account=None,accelerator='cpu',
        profile='rog-rulegen-cpu1-as7g-group12g-original300-v1',compute_wall_seconds=6000,controller_timeout_seconds=6030,
        request_id='wsp-scan-rulegen-cpu-r2-a467-'+old.stem,original_cloud_request_id=original['request_id'],
        original_source_driver_sha256=hashlib.sha256(old.read_bytes()).hexdigest(),original_cloud_protocol=original,
        numeric_profile={'torch':'2.15.0+cpu','numpy':'2.3.5','threads':1,'training_flush_denormal':True,
                         'numpy_forward_flush_denormal':False,'post_training_flush_denormal':False},
        qualification={'source_sha256':'defa96620f29f3d1690d70646a56eae9b7133981fbe0b8e7f83f51bcc9e7c2f6',
                       'job':'1a29d176f4c-d253-935f','one_discarded_full_batch_step':True,'dev_queries':0,'test_queries':0,
                       'fit_xy_sha256':'418c18a2f3418fb2b767d96c6099577b2b9a10cba007d3a4e01626f45730ba4a'},
        resource_scope='independent CPU resource epoch after current Colab keyring and Kaggle HTTP errors; original GPU identities not replayed')
    scientific=['method','lr','lr_index','fit_rows','checkpoints','permitted_coordinates','parent_sha256',
                'experience_sha256','forward_sha256','source_commit','scan_commit','sealed_sha256',
                'hf_revision','hf_manifest_sha256','evaluation_batch','wsp_child_sha256','score_fixed_wsp']
    assert all(f[k]==original[k] for k in scientific)
    source='\n'.join(k+' = '+repr(v) for k,v in constants.items())+'\nASSET_ROOT = '+repr(ASSET)+'\n'+support+'\n'+worker
    compile(source,old.name,'exec');target=out/'drivers'/old.name;target.write_text(source)
    items.append({'id':old.stem,'driver':str(target.relative_to(out)),**pin(source.encode()),
                  'method':f['method'],'lr':f['lr'],'fit_rows':2065,'permitted_coordinates':803975,
                  'checkpoints':f['checkpoints'],'budget_CPU_seconds':5000,'budget_wall_seconds':6000})
    comparisons.append({'id':old.stem,'unchanged_fields':scientific,'all_unchanged':True})
assert len(items)==2
coordinator=(HERE/'cpu_epoch_v2/coordinator.py').read_text()
assert coordinator.count('==10')==2
coordinator=coordinator.replace('==10','==2').replace('timeout=1230','timeout=6030')
(out/'coordinator.py').write_text(coordinator);(out/'cpu_support.py').write_text(support);(out/'cpu_worker.py').write_text(worker)
(out/'ADAPTATION_QUALIFICATION.json').write_text(json.dumps(comparisons,sort_keys=True,indent=2)+'\n')
protocol={'schema':'hepta.scan.rulegen-cpu-resource-epoch.v1','trajectories':items,'parallelism':2,
          'optimizer_updates':600,'check_queries':8,'additional_grammar_labels_per_trajectory':2000,
          'selector':'original 8-query family joint-score/count/order selector, parent included, no historical-test selection',
          'historical_test':'already exposed, not fresh holdout','source_commit':original['source_commit'],
          'parent_sha256':original['parent_sha256'],'group_CPU_percent':200,'group_memory_bytes':12*1024**3,
          'epoch_wall_seconds':6500,'CPU_limit_per_child_seconds':5000,'wall_limit_per_child_seconds':6000,
          'work_directory_bytes_per_child':1024**3,'artifact_bytes_per_child':32*1024**2,
          'fallback_evidence':{'colab_evaluation_job':'1a29d118030-d253-92d2','colab':'all 3 AUTH_KEYRING_LOCKED',
                               'kaggle_evaluation_job':'1a29d11ba18-d253-92d4','kaggle':'all 3 HTTP_ERROR'},
          'resource_qualification_job':'1a29d176f4c-d253-935f','no_automatic_replay':True,
          'files':{str(p.relative_to(out)):pin(p.read_bytes()) for p in sorted(out.rglob('*')) if p.is_file()}}
raw=(json.dumps(protocol,sort_keys=True,indent=2)+'\n').encode();(out/'PROTOCOL.json').write_bytes(raw)
archive=HERE/'RULEGEN_CPU_EPOCH_V1.tar.xz'
with tarfile.open(archive,'w:xz') as f:
    for p in sorted(out.rglob('*')):
        if p.is_file():f.add(p,arcname=str(p.relative_to(out)),recursive=False)
print(json.dumps({'protocol':pin(raw),'archive':pin(archive.read_bytes()),'source_files':len(protocol['files'])+1}))
