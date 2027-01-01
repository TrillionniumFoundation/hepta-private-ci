"""Freeze a new information/support ablation after the completed grammar baseline."""
from pathlib import Path
import ast,hashlib,json,tarfile
HERE=Path(__file__).resolve().parent
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def replace_once(s,old,new):
    assert s.count(old)==1,(old,s.count(old));return s.replace(old,new)
support=(HERE/'rulegen_cpu_epoch_v1/cpu_support.py').read_text()
worker=(HERE/'rulegen_cpu_epoch_v1/cpu_worker.py').read_text()
worker=replace_once(worker,'save("WSP_FIXED_PATCH.json", WSP_PATCH)','save("SUPPORT_ONLY.json", WSP_PATCH)')
worker=replace_once(worker,'if method == "rulegen_grad_full" else None','if method in ("rulegen_grad_full", "rulegen_same257") else None')
worker=replace_once(worker,'R.fit_rows(method, instance, evidence, fit_set)','R.fit_rows("rulegen_grad_full" if method == "rulegen_same257" else method, instance, evidence, fit_set)')
worker=replace_once(worker,'if method == "same257":','if method in ("same257", "rulegen_same257"):')
root=HERE/'grammar_support_cpu_epoch_v1';root.mkdir(exist_ok=False);(root/'drivers').mkdir()
qraw=(HERE/'grammar_support_qualification_v1/QUALIFICATION_RESULT.json').read_bytes();q=json.loads(qraw)
assert q['completed'] and q['outside_support_changes']==0 and q['optimizer_updates']==1 and q['dev_queries']==q['test_queries']==0
support_raw=(HERE/'grammar_support_qualification_v1/SUPPORT_ONLY.json').read_bytes();mask=json.loads(support_raw)
items=[]
for old in sorted((HERE/'rulegen_cpu_epoch_v1/drivers').glob('*.py')):
    t=ast.parse(old.read_text());v={n.targets[0].id:ast.literal_eval(n.value) for n in t.body[:3]}
    f=v['FROZEN'];source_prior=dict(f)
    assert f['lr'] in (.001,.01) and f['fit_rows']==2065 and f['score_fixed_wsp'] is False
    f.update(schema='hepta.scan.grammar-known-support-ablation.v1',method='rulegen_same257',permitted_coordinates=257,
      request_id='wsp-grammar257-cpu-r2-a467-lr'+str(f['lr_index']),profile='rog-grammar257-cpu1-as7g-group12g-v1',
      scientific_epoch='new adaptive-development support ablation; not a replay or part of original 48 queries',
      observed_prior_results={'original65_3000_updates':'all five families selected parent',
        'grammar_full_lr001_step300':'historical new2556/2568 old952/1000, 684 new test inputs in grammar fit',
        'published_WSP':'known support257, historical new2563/2568 old996/1000; not a newly discovered edit'},
      support_only=pin(support_raw),published_WSP_values_used_in_training=False,
      resource_qualification={'result':pin(qraw),'job':'1a29d52ce0b-d253-986f','one_discarded_step':True},
      source_grammar_full_driver=pin(old.read_bytes()),separate_added_queries=8,
      planned_check_queries=8,planned_optimizer_updates=600)
    v['WSP_PATCH']={'schema':'support-only-no-edited-values','changed_tensors':mask['tensors']}
    name='rulegen_same257_lr'+str(f['lr_index'])+'.py'
    source='\n'.join(k+' = '+repr(x) for k,x in v.items())+'\nASSET_ROOT = '+repr('/home/qian-qi/wsp_scan_strong_cpu_r2_20261222_a467/assets_stage_v1')+'\n'+support+'\n'+worker
    compile(source,name,'exec');(root/'drivers'/name).write_text(source)
    items.append({'id':name[:-3],'driver':'drivers/'+name,**pin(source.encode()),'method':f['method'],'lr':f['lr'],
       'fit_rows':2065,'permitted_coordinates':257,'checkpoints':[10,30,100,300],'budget_CPU_seconds':5000,'budget_wall_seconds':6000})
for n,b in [('cpu_support.py',support.encode()),('cpu_worker.py',worker.encode()),('coordinator.py',(HERE/'rulegen_cpu_epoch_v1/coordinator.py').read_bytes()),('RESOURCE_QUALIFICATION.json',qraw),('SUPPORT_ONLY.json',support_raw)]:
    (root/n).write_bytes(b)
p={'schema':'hepta.scan.grammar-known-support-ablation.v1','trajectories':items,'parallelism':2,'optimizer_updates':600,
   'check_queries':8,'selector':'official JointPatchCheckOracle/choose_final; combine all eight by score, count, global query index; include parent',
   'parent_sha256':mask['parent_sha256'],'fit_rows':2065,'fit_sha256':q['fit_sha256'],'permitted_coordinates':257,
   'updated_parameter_values':'learned by actual Torch autograd and original Adam; none copied from WSP',
   'information_scope':'oracle known support plus 2000 grammar labels and original65; adaptive development using already exposed tests, no fresh-generalization claim',
   'observed_previous_48_queries':True,'total_original_and_new_check_queries':56,
   'one_qualification_step_discarded':True,'new_wsp_reproduction':False,'no_automatic_replay':True,
   'group_CPU_percent':200,'group_memory_bytes':12<<30,'epoch_wall_seconds':6500,
   'CPU_limit_per_child_seconds':5000,'wall_limit_per_child_seconds':6000,
   'files':{str(f.relative_to(root)):pin(f.read_bytes()) for f in sorted(root.rglob('*')) if f.is_file()}}
raw=(json.dumps(p,sort_keys=True,indent=2)+'\n').encode();(root/'PROTOCOL.json').write_bytes(raw)
a=HERE/'GRAMMAR_SUPPORT_CPU_EPOCH_V1.tar.xz'
with tarfile.open(a,'w:xz') as z:
    for f in sorted(root.rglob('*')):
        if f.is_file():z.add(f,arcname=str(f.relative_to(root)),recursive=False)
print(json.dumps({'protocol':pin(raw),'archive':pin(a.read_bytes()),'files':len(p['files'])+1}))
