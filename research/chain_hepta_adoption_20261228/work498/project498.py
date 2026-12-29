"""Build a minimized static projection. Never import the upstream project."""
import ast
from hashlib import sha256, sha1
import json
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parent.parent
OLD = 'research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction/'
NEW = 'research/cell_system_review_20261229/image_artifact_v2/'
V1 = 'actual_rog_v1/'
V2 = 'run1/'

def check(ok, label):
    if not ok:
        raise ValueError(label)

def pin(b):
    return sha256(b).hexdigest()

def take(x, keys):
    return {k: x[k] for k in keys.split()}

def ref(x):
    return [x['bytes'], x['sha256']]

def read_sources():
    table = {}
    for folder in ('local359','local396','local443','local478','local489'):
        root = ROOT / folder
        rows = json.loads((root/'index.json').read_text())
        if isinstance(rows, dict):
            rows = rows['files']
        if folder == "local359":
            rows += json.loads((root/"numerical.json").read_text())
        if folder == 'local489':
            rows += json.loads((root/'supplement.json').read_text())
        for row in rows:
            if row:
                table[row['path']] = (root, row)
    legacy = {p for p in table if p.startswith(OLD)}
    modern = {p for p in table if p.startswith(NEW)}
    check((len(legacy),len(modern)) == (32,19), 'publication count')
    hashes = {}
    def raw(p):
        root, row = table[p]
        b = (root/p).read_bytes()
        oid = sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
        check((row['size'],row['sha'])==(len(b),oid),'blob identity')
        hashes[p] = [len(b),oid,pin(b)]
        return b
    # Public process metadata and logs are only needed as content identities.
    for p in sorted(legacy | modern):
        raw(p)
    def read(p):
        return json.loads(raw(p))

    old = read(OLD+'PUBLICATION_GROUPS.json')
    seen = set()
    for g in old['groups']:
        for item in g['files']:
            p = OLD+item['path']
            check(p not in seen and hashes[p][::2]==ref(item),'V1 entries')
            seen.add(p)
    check(seen == legacy - {OLD+'PUBLICATION_GROUPS.json'},'V1 coverage')
    base = read(NEW+'BASELINE_CHECK.json')
    spec = read(NEW+'SOURCE_MANIFEST.json')
    freeze = read(NEW+'SOURCE_FREEZE.json')
    r = read(NEW+V2+'COMPACTION_RECEIPT.json')
    exe = read(NEW+V2+'EXECUTION.json')
    tests = read(NEW+V2+'UNIT_RESULTS.json')
    status = read(NEW+V2+'PROCESS_STATUS.json')
    seen = set()
    for item in spec['entries']:
        p = item['path']
        check(p not in seen and hashes[p]==[item['bytes'],item['git_blob_sha'],item['sha256']], 'V2 manifest')
        seen.add(p)
    check(seen == modern - {NEW+'SOURCE_MANIFEST.json'}, 'V2 coverage')
    frozen = {**freeze['files'],NEW+'SOURCE_FREEZE.json':hashes[NEW+'SOURCE_FREEZE.json'][2]}
    check(set(frozen)==set(exe['sources_before']) and len(frozen)==19,'execution sources')
    for path, digest in frozen.items():
        b = raw(path)
        check(digest==pin(b) and hashes[path][::2]==ref(exe['sources_before'][path]), 'freeze')
    check(all(x['source_freeze_sha256']==frozen[NEW+'SOURCE_FREEZE.json'] for x in (spec,tests,exe,r)), 'freeze receipts')
    check(base['baseline_commit']==freeze['baseline_commit']==spec['baseline_commit'],'baseline')
    check(base['final_checked_main']==spec['final_checked_main'] and base['pre_edit_main']==freeze['pre_edit_main'],'commit')
    check(base['scoped_bundle_sha256']==spec['old_scoped_bundle_sha256'],'bundle')
    check(spec['old_publication_entries_verified']==31 and spec['old_files_including_manifest']==32,'old files')
    check(spec['original_scientific_records_rewritten'] is False,'new scope')
    check(tests['observations']['actual_compaction']==r,'duplicate observation')
    run = spec['execution']
    check(run['state']==status['state']=='succeeded' and run['exit_code']==exe['exit_code']==status['exit_code']==0,'execution outcome')
    check(not any(x['timed_out'] for x in (run,exe,status)) and not status['cancelled'] and status['output_complete'], 'completion')
    check(all(run[k]==exe[k] for k in ('python','numpy','torch','qualification_reruns','model_forward_calls')), 'environment')
    check(run['training_steps']==exe['scientific_training_steps']==tests['training_steps']==0 and tests['model_forward_calls']==0,'no training')
    check(tests['all_passed'] and run['tests']==tests['methods'] and all(run[k]==tests[k] for k in ('errors','failures','skipped')),'test reports')
    check(exe['sources_unchanged_after'] and not exe['original_scientific_records_rewritten'],'preserved')
    check(exe['private_archive_sha256_before']==exe['private_archive_sha256_after']==base['original_private_archive_sha256'],'V1 ZIP')
    check(exe['original_aggregate_sha256']==r['original_aggregate_sha256'],'aggregate')
    check(r['original_inputs_unchanged'] and not r['original_records_rewritten'] and r['strict_weights_only_snapshot_reload'] and r['cap_passed'],'receipt contract')
    check(r['schema']=='hepta.image-artifact-compaction-receipt.v2','V2 schema')

    def functions(source):
        return {n.name:n for n in ast.parse(raw(source)).body if isinstance(n,ast.FunctionDef)}
    orig = functions(OLD+'train_image.py')
    new = functions(NEW+'train_image_v2.py')
    check(orig.keys()==new.keys(),'training functions')
    same = [k for k in orig if ast.dump(orig[k])==ast.dump(new[k])]
    check(set(orig)-set(same)=={'train_arm','main'},'function changes')
    calls=[n for n in ast.walk(new['train_arm']) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='save_reconstructions']
    check(len(calls)==1,'training save')
    calls[0].func.id='save_tensors'
    check(ast.dump(new['train_arm'])==ast.dump(orig['train_arm']), 'training arm AST')
    test_names = [n.name for n in ast.walk(ast.parse(raw(NEW+'image_artifacts_v2_tests.py'))) if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')]
    check(len(set(test_names))==len(test_names)==tests['methods'],'method count')
    scopes = {}
    for p, field, entry in ((NEW+'pack_image_v2.py','compact_archive','snapshot_bytes'),(NEW+'image_artifacts_v2.py','save_reconstructions','snapshot_bytes')):
        scopes[field]=sum(isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id==entry for n in ast.walk(functions(p)[field]))
    check(set(scopes.values())=={1},'shared serializer')

    saved = OLD+V1
    agg = read(saved+'results/AGGREGATE.json')
    hist = read(saved+'RUN_RECEIPT.json')
    outer = read(saved+'ROG_RUN_RECEIPT.json')
    review = read(saved+'ARTIFACT_REVIEW.json')
    old_zip = ref(outer['outputs']['image_state_private_results.zip'])
    check(agg['schema']=='hepta.real-image-state-reconstruction.v1' and agg['completed'] and hist['execution_passed'],'historical scope')
    check(outer['exit_code']==review['original_transport_exit_code']==base['original_outer_exit_code'],'outer')
    check(old_zip[1]==review['private_reassembled_sha256']==base['original_private_archive_sha256'],'old archive')
    check(agg['subset_sha256']==hist['private_subset_identity']['sha256'],'subset')
    check(agg['source']['original_dataset_previously_exposed'] is True,'exposure')
    arms = {}
    for arm in agg['runs']:
        key = arm['kind']
        cfgpath = saved+'results/'+key+'.config.json'
        cfg = read(cfgpath)
        qual = read(saved+'results/'+key+'.QUALIFICATION.json')
        history = hist['qualifications'][key]
        check(cfg['checkpoint']==arm['checkpoint'] and cfg['selected_step']==arm['selected_step'],'config')
        check(cfg['subset_sha256']==qual['subset_sha256']==agg['subset_sha256'],'subset pin')
        check(hashes[cfgpath][2]==history['config_sha256']==qual['configuration_sha256']==arm['config']['sha256'],'config pin')
        check(qual['checkpoint_sha256']==history['checkpoint_sha256']==arm['checkpoint']['sha256'],'checkpoint')
        check(qual['reference_sha256']==arm['reload_reference']['sha256'],'reference')
        check(qual['passed'] and history['passed'] and history['exit_code']==0 and all(qual['gates'].values()), 'V1 qualification')
        arms[key] = {k:ref(arm[k]) for k in ('checkpoint','reload_reference','private_reconstructions')}
        arms[key].update(gates=len(qual['gates']), step=arm['selected_step'], train=arm['training_batch_index_sha256'],
                         validation=[[x['step'],x['validation']['mse']] for x in arm['validation_history']],
                         test=take(arm['test']['normal'],'images pixels mse'))
    ids = agg['source']['splits']['test']['files']['test.indices.u32le']
    materials = {}
    for prefix,label in ((OLD,'v1'),(NEW,'v2')):
        materials[label] = {p[len(prefix):]:v for p,v in hashes.items() if p.startswith(prefix)}
    materials['additional'] = {p.split('/')[-1]:v for p,v in hashes.items() if not p.startswith((OLD,NEW))}
    return dict(materials=materials, baseline=take(base,'baseline_commit pre_edit_main final_checked_main legacy_git_objects publication_manifest_sha256 scoped_bundle_sha256 original_private_archive_sha256'),
                freeze_n=len(frozen)-1, shared_serializer=scopes, same_training_functions=same, normalized_save_calls=len(calls),
                historic=dict(arms=arms,archive=old_zip,outer_exit=outer['exit_code'],subset=ref(hist['private_subset_identity']),
                              child_exits={k:v['exit_code'] for k,v in hist['phase_results'].items()},test_indices=ref(ids)),
                manifest=spec['artifact_result'], execution=take(run,'state exit_code torch python numpy tests errors failures skipped training_steps model_forward_calls qualification_reruns source_files_including_freeze'),
                elapsed=take(exe,'threads timeout_seconds elapsed_seconds'), training_entry=tests['observations']['training_entry'],
                synthetic=take(tests['observations']['synthetic_storage_reproduction'],'compact_storage_bytes original_storage_bytes tensor_bytes_unchanged'),
                compact=take(r,'arms training_steps model_forward_calls full_image_evaluations qualification_reruns elapsed_seconds original_aggregate_sha256 source_freeze_sha256 unchanged_cap_bytes subset_sha256 first_eight_raw_pixels_sha256'),
                archives=[ref(r['original_archive']),ref(r['compact_archive'])], index_prefix_sha256=pin(struct.pack('<8I',*r['first_eight_test_indices'])),
                retained={k.split('/')[-1]:ref(x) for k,x in r['unchanged_members'].items()})
if __name__=='__main__':
    print(json.dumps(read_sources(),sort_keys=True,separators=(',',':')))
