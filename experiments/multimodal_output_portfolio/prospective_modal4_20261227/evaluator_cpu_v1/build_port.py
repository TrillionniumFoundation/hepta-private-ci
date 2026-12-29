"""Create an explicit CPU upstream variant from the published N7 closure."""
import ast
import difflib
import hashlib
import json
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
OLD = WORK / 'hepta-private-ci/experiments/multimodal_output_portfolio/prospective_modal4_20261227/evaluator_v2r1'
CPU = WORK / 'runtime_hia_desktop_cpu_encoder_v1/source'
OUT = HERE / 'candidate'
CPU_SHA = '9279fbd4994e70a142cbbf3f79d42a672355d1223e0d7f396717ec707cae4825'
REMOTE = '/home/qian-qi/work/ndu-modal4-prospective-evaluator-29c21622-cpu-v1'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=True, indent=2, sort_keys=True) + '\n')


def replace(path, old, new):
    text = path.read_text()
    if old not in text:
        raise ValueError('Original source marker missing: '+str(path))
    path.write_text(text.replace(old, new))


def main():
    if pin((CPU/'SOURCE_MANIFEST.json').read_bytes())['sha256'] != CPU_SHA:
        raise ValueError('Exact reviewed CPU source manifest')
    cpu_files = json.loads((CPU/'SOURCE_MANIFEST.json').read_text())['files']
    for name, record in cpu_files.items():
        if pin((CPU/name).read_bytes()) != record:
            raise ValueError('CPU source identity: '+name)
    OUT.mkdir()
    root = OUT/'frozen_source'
    shutil.copytree(OLD/'frozen_source', root)
    shutil.copytree(OLD/'execution', OUT/'execution')
    shutil.rmtree(root/'dependencies/gpu')
    (root/'GPU_ADMISSION_PORT.json').unlink()
    shutil.copytree(CPU, root/'dependencies/cpu')
    shutil.copyfile(HERE/'n7_encoder_lock.py', root/'source/n7_encoder_lock.py')
    save(root/'CPU_ADMISSION_PORT.json', {
        'schema':'ndu.modal4.n7.cpu-admission-port.v1', 'frozen':True, 'backend':'desktop-cpu-f32',
        'module':'admit_encoder', 'function':'admit_encoder', 'entry_member':'admit_encoder.py',
        'source_manifest_sha256':CPU_SHA,
        'files':{**cpu_files, 'SOURCE_MANIFEST.json':pin((CPU/'SOURCE_MANIFEST.json').read_bytes())},
        'actual_encoder_success_claim':False, 'old_GPU_unknown_ledger_unchanged':True})
    p = root/'source/prepare_public_plan.py'
    replace(p, 'GPU_ADMISSION_PORT.json', 'CPU_ADMISSION_PORT.json')
    replace(p, 'Final GPU source port', 'Final explicit CPU source port')
    p = root/'source/n7_contract.py'
    replace(p, "PROFILE='ndu.modal4.prospective-evaluator.v2r1'", "PROFILE='ndu.modal4.prospective-evaluator.cpu.v1'")
    replace(p, '/home/qian-qi/work/ndu-modal4-prospective-evaluator-29c21622-20261226-v2r1', REMOTE)
    replace(p, '29c21622-v2r1', '29c21622-cpu-v1')
    plan = json.loads((root/'PLAN.json').read_text())
    plan['root'] = REMOTE
    del plan['GPU_source_port_must_be_frozen_before_final_manifest_and_G']
    plan['CPU_source_port_must_be_frozen_before_final_manifest_and_G'] = True
    for row in plan['stages'].values():
        row['normal_key'] = row['normal_key'].replace('29c21622-v2r1', '29c21622-cpu-v1')
    save(root/'PLAN.json', plan)
    p = root/'source/n7_upstream.py'
    text = p.read_text().replace('Join actual window/GPU provenance', 'Join actual window/CPU provenance')
    start, end = text.index('def gpu_admit('), text.index('\n\ndef admit_upstream(')
    p.write_text(text[:start]+(HERE/'cpu_admit_function.txt').read_text().rstrip()+text[end:])
    replacements = [
        ("'gpu_actual'", "'cpu_actual'"),
        ("encoded=gpu_admit(binding['cpu_actual']", "encoded=cpu_admit(binding['cpu_actual']"),
        ("output=output/'GPU_ADMISSION'", "output=output/'CPU_ADMISSION'"),
        ("encoded['schema']!='ndu.modal4.gpu-encoder-admission.v1'", "encoded['schema']!='ndu.modal4.cpu-encoder-admission.v1'"),
        ("or encoded['model_freeze_identity']!=freeze['identity'] or len(encoded['rows'])!=7",
         "or encoded['backend']!='desktop-cpu-f32'\n            or encoded['preparation_plan_identity']!=plan['identity']\n            or encoded['model_freeze_identity']!=freeze['identity'] or len(encoded['rows'])!=7"),
        ('The original28 successful GPU pairs', 'The original28 successful CPU pairs'),
        ("or len(row['observed'])!=4 or len(row['embeddings'])!=4):",
         "or len(row['observed'])!=4 or len(row['embeddings'])!=4\n                or set(vector['embeddings'])!={'text','image','audio','video'}):"),
        ("for m,(obs,emb,old,vec) in enumerate(zip(row['observed'],row['embeddings'],original['observed'],vector['embeddings'])):",
         "for m,(obs,emb,old,name) in enumerate(zip(row['observed'],row['embeddings'],original['observed'],('text','image','audio','video'))):\n            vec=vector['embeddings'][name]"),
        ("'window':window,'gpu':encoded,'transfer':transfer,", "'window':window,'cpu':encoded,'encoder_backend':'desktop-cpu-f32','transfer':transfer,"),
        ("'gpu_admission_schema':encoded['schema']", "'cpu_admission_schema':encoded['schema']")]
    for a,b in replacements:
        replace(p,a,b)
    dep = json.loads((root/'DEPENDENCIES_PINNED.json').read_text())
    del dep['dependencies']['GPU']
    dep['dependencies']['CPU'] = {'prefix':'dependencies/cpu','members':len(cpu_files),
        'source_manifest_sha256':CPU_SHA,'all_original_bytes':True,'new_encoder_success_claim':False}
    dep['schema'] = 'ndu.modal4.n7.dependencies.cpu.v1'
    save(root/'DEPENDENCIES_PINNED.json', dep)
    shutil.copyfile(HERE/'PROTOCOL_ZH.md', root/'PROTOCOL_ZH.md')
    (root/'FINALIZATION_NOTES_ZH.md').rename(root/'PRIOR_V2R1_FINALIZATION_NOTES_ZH.md')
    mf = {p.relative_to(root).as_posix():pin(p.read_bytes()) for p in sorted(root.rglob('*'))
          if p.is_file() and p != root/'SOURCE_MANIFEST.json'}
    for p in root.rglob('*.py'):
        ast.parse(p.read_text(), filename=str(p))
    save(root/'SOURCE_MANIFEST.json', {'schema':'ndu.modal4.n7.source.cpu.v1','files':mf})
    changed, inherited, added, removed, patches = {}, {}, {}, {}, []
    oldmf = json.loads((OLD/'frozen_source/SOURCE_MANIFEST.json').read_text())['files']
    for name in sorted(set(oldmf)|set(mf)):
        if name not in mf:
            removed[name] = oldmf[name]
        elif name not in oldmf:
            added[name] = mf[name]
        elif mf[name] == oldmf[name]:
            inherited[name] = mf[name]
        else:
            changed[name] = {'before':oldmf[name],'after':mf[name]}
            patches.extend(difflib.unified_diff((OLD/'frozen_source'/name).read_text().splitlines(True),
                (root/name).read_text().splitlines(True),fromfile='v2r1/'+name,tofile='cpu_v1/'+name))
    (OUT/'SOURCE_DIFFS.patch').write_text(''.join(patches))
    save(OUT/'SOURCE_HANDOFF.json', {'schema':'ndu.modal4.n7.cpu-source-handoff.v1',
        'source_manifest':pin((root/'SOURCE_MANIFEST.json').read_bytes()),
        'executor_manifest':pin((OUT/'execution/EXECUTOR_MANIFEST.json').read_bytes()),
        'executor_all_three_members_unchanged':True,'CPU_source_manifest_sha256':CPU_SHA,
        'changed':changed,'inherited':inherited,'added':added,'removed':removed,
        'source_only':True,'AST_files':len(list(root.rglob('*.py'))),'new_model_window_target_native_calls':0,
        'N7_ROG_interpreter_and_scientific_semantics_unchanged':True,'profile_remote_root':REMOTE})
    print(json.dumps({'root':str(OUT),'source_manifest':pin((root/'SOURCE_MANIFEST.json').read_bytes()),
        'changed':len(changed),'inherited':len(inherited),'added':len(added),'removed':len(removed)},sort_keys=True))


if __name__ == '__main__':
    main()
