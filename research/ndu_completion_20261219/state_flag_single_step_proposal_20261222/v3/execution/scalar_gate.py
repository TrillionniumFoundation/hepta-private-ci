"""Selected byte/runtime pins and original checkpoint/cache provenance; no science imports."""
import ast
import json
from pathlib import Path
import sys
from legacy_gate import identity,inventory,save,need,runtime_check

SEEDS=(7103,8207,9301)
SCIENCE_MODULES=('interval_math','proposal_math','qualify_intervals','model_bridge','cache_io',
                 'law_validation','batch_validation','run_scalar')
REFERENCE_MODULES=('model','path_law','positive_midpoint','score_math')


def literal(path,name):
    tree=ast.parse(path.read_text())
    found=[n.value for n in tree.body if isinstance(n,ast.Assign)
           and any(isinstance(t,ast.Name) and t.id==name for t in n.targets)]
    need(len(found)==1,'one_literal_plan:'+name)
    return ast.literal_eval(found[0])


def check_modules(root,complete):
    actual={}
    for names,folder in ((SCIENCE_MODULES,root/'source'),(REFERENCE_MODULES,root/'source/references')):
        for name in names:
            if not complete and name not in sys.modules:continue
            need(name in sys.modules and Path(sys.modules[name].__file__).resolve()==folder/(name+'.py'),
                 'scientific_import_location:'+name)
            actual[name]=str(Path(sys.modules[name].__file__).resolve())
    return actual


def snapshot(root,freeze_sha256,publication,receipt,receipt_sha256):
    need(root.is_absolute() and root==root.resolve(strict=True),'canonical_frozen_root')
    fid=identity(root/'SOURCE_FREEZE.json');need(fid['sha256']==freeze_sha256,'frozen_source_identity')
    frozen=json.loads((root/'SOURCE_FREEZE.json').read_text())
    need(frozen['schema']=='hepta.scalar-c.freeze.v1','freeze_schema')
    need(str(root)==frozen['locations']['frozen_root'],'declared_frozen_root')
    expected=frozen['files']
    need(all(not Path(n).is_absolute() and '..' not in Path(n).parts for n in expected),'local_member_names')
    actual=inventory(root);need(actual==expected|{'SOURCE_FREEZE.json':fid},'exact_source_directory')
    need(frozen['plan']==literal(root/'source/run_scalar.py','RUN_PLAN'),'literal_run_plan')
    need(frozen['boundary_plan']==literal(root/'source/qualify_intervals.py','PLAN'),'literal_boundary_plan')
    bindings=json.loads((root/'source/INPUT_BINDINGS.private.json').read_text())
    oldroot=Path(bindings['frozen_root']);need(oldroot==oldroot.resolve(strict=True),'original_canonical_root')
    parent=identity(oldroot/'SOURCE_FREEZE.json');need(parent==bindings['old_frozen_identity'],'original_freeze')
    oldfreeze=json.loads((oldroot/'SOURCE_FREEZE.json').read_text());external={}
    need(set(bindings['fixed_inputs'])=={'inputs/data.npz'}|
         {'inputs/'+str(s)+'/'+n for s in SEEDS for n in ('actor.npz','generator.npz','STEP600.npz')},'ten_original_inputs')
    for name,row in bindings['fixed_inputs'].items():
        path=Path(row['path']);need(path==oldroot/name and path==path.resolve(strict=True),'original_input_location')
        actual_id=identity(path);need(actual_id=={k:row[k] for k in ('bytes','sha256')}==oldfreeze['files'][name],
                                       'original_input_bytes:'+name)
        external[str(path)]=actual_id
    need(set(bindings['baseline_cache'])==set(map(str,SEEDS)),'three_original_caches')
    for seed in SEEDS:
        old=bindings['baseline_cache'][str(seed)];folder=oldroot.parent/'search_v1/science'/str(seed)
        path=Path(old['result']['path']);need(path==folder/'RESULT.json','original_result_location')
        rid=identity(path);need(rid=={k:old['result'][k] for k in ('bytes','sha256')},'original_result_bytes')
        result=json.loads(path.read_text());external[str(path)]=rid
        need(result['passed'] is True and result['seed']==seed and result['c_accept']==old['old_c_accept']==0,
             'original_stateflag_completed')
        need(result['source_checkpoint']==old['source_checkpoint'] and
             result['identity_before']==old['identity_before']==old['identity_after']==result['identity_after'],
             'original_checkpoint_identity')
        need(len(old['batch_files'])==len(result['batch_files'])==16,'sixteen_cache_members')
        for index,(row,source) in enumerate(zip(old['batch_files'],result['batch_files'])):
            name='BATCH_'+str(index*32).zfill(3)+'.npz';path=Path(row['path'])
            need(path==folder/name and path==path.resolve(strict=True) and source['path']==name,'fixed_cache_order')
            actual_id=identity(path)
            need(actual_id=={k:row[k] for k in ('bytes','sha256')}=={k:source[k] for k in ('bytes','sha256')},'cache_identity')
            external[str(path)]=actual_id
    need(identity(root/'execution/RUNTIME.json')==bindings['runtime_pin'],'retained_runtime_pin')
    runtime=runtime_check(json.loads((root/'execution/RUNTIME.json').read_text()))
    need(identity(receipt)['sha256']==receipt_sha256,'publication_receipt_bytes')
    pub=json.loads(receipt.read_text())
    need(pub['schema']=='hepta.scalar-c.publication.v1' and pub['publication']==publication
         and pub['files']==actual and pub['readback_all_equal'] is True
         and pub['actual_ls_remote']==dict(exit_code=0,observed_commit=publication),'actual_published_source')
    return dict(files=actual,external=external,old_freeze=parent,runtime=runtime,
                publication=publication,publication_receipt=identity(receipt))
