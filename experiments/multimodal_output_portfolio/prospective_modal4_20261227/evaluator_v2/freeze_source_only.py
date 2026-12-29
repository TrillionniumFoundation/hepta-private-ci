"""Exact source assembly, AST/compile-only and immutable templates; no imports."""
import ast
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
DEST=ROOT/'frozen_source'


def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def encoded(value):return (json.dumps(value,sort_keys=True,indent=2)+'\n').encode('utf8')


def put(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        if path.read_bytes()!=raw:raise ValueError('Refuse different existing frozen member: '+str(path))
    else:
        with path.open('xb') as out:out.write(raw)
    if path.read_bytes()!=raw:raise OSError('Full source readback')
    return pin(raw)


def members(root):
    result={}
    for path in sorted(root.rglob('*')):
        if path.is_symlink():raise ValueError('No inherited symlink')
        if path.is_file():result[path.relative_to(root).as_posix()]=pin(path.read_bytes())
    return result


def main():
    port=json.loads((ROOT/'GPU_ADMISSION_PORT.json').read_bytes())
    if port['frozen'] is not True:raise ValueError('Final exact GPU dependency must be present first')
    dependencies=json.loads((ROOT/'DEPENDENCIES_EXACT.json').read_bytes())
    bridge=json.loads((ROOT/'BRIDGE_REUSE.json').read_bytes())
    files={};scope={}
    def copy(name,expected=None):
        raw=(ROOT/name).read_bytes();actual=pin(raw)
        if expected is not None and actual!=expected:raise ValueError('Frozen original differs: '+name)
        if name in files:raise ValueError('Duplicate declared source')
        if len(raw)>1<<20:raise ValueError('Inherited strict per-source-file cap')
        files[name]=put(DEST/name,raw)
    for path in sorted((ROOT/'source').rglob('*.py')):copy(path.relative_to(ROOT).as_posix())
    for name,row in bridge['files'].items():
        if files[name]!={k:row[k] for k in ('bytes','sha256')}:
            raise ValueError('Exact six unchanged bridge helpers')
    scope['bridge']={'source_manifest_sha256':bridge['bridge_source_manifest_sha256'],
        'files':{k:{x:v[x] for x in ('bytes','sha256')} for k,v in bridge['files'].items()}}
    for kind,row in dependencies.items():
        raw=(ROOT/row['destination']/'SOURCE_MANIFEST.json').read_bytes()
        if pin(raw)['sha256']!=row['source_manifest_sha256']:raise ValueError('Original '+kind+' manifest')
        actual=json.loads(raw)['files']
        if actual!=row['files']:raise ValueError('Complete original '+kind+' inventory')
        for name,rec in actual.items():copy(row['destination']+'/'+name,rec)
        copy(row['destination']+'/SOURCE_MANIFEST.json',pin(raw))
        scope[kind]={'source_manifest_sha256':row['source_manifest_sha256'],
            'members':len(actual),'prefix':row['destination'],'all_original_bytes':True}
    for name,rec in port['files'].items():copy('dependencies/gpu/'+name,rec)
    raw=(ROOT/'dependencies/gpu/SOURCE_MANIFEST.json').read_bytes()
    if pin(raw)['sha256']!=port['source_manifest_sha256']:raise ValueError('Current GPU source manifest')
    declared=json.loads(raw)['files']
    if any(port['files'][r['name']]!={k:r[k] for k in ('bytes','sha256')} for r in declared):
        raise ValueError('GPU complete source-member equality')
    scope['GPU']={'source_manifest_sha256':port['source_manifest_sha256'],'members':len(declared),
        'copied_members_with_original_manifest_and_metadata':len(port['files']),
        'prefix':'dependencies/gpu','actual_science_or_environment_passed_claim':False}
    for name in ('GPU_ADMISSION_PORT.json','PLAN.json','FINALIZATION_NOTES_ZH.md'):copy(name)
    draft=(ROOT/'PROTOCOL_DRAFT_ZH.md').read_text()
    old='最终冻结尚需继承 runtime 负责的 GPU 完整只读准入源码；`GPU_ADMISSION_PORT` 必须绑定该真实源，缺失或 `frozen=false` 均拒绝。'
    new='最终闭包已逐字继承独立 GPU 源；准确版本见 `GPU_ADMISSION_PORT.json`。这不是环境或科学成功声明；实际 lock/normal/输出未知均拒绝。'
    if draft.count(old)!=1:raise ValueError('Exact original draft transition text')
    draft=draft.replace(old,new)
    anchor='## 7. 尚未完成的具体准入\n'
    if draft.count(anchor)!=1:raise ValueError('Exact old pending-state paragraph')
    draft=draft.split(anchor)[0]+anchor+'\n'+(
        '已存在 G/R/T/S 完整源；准确 GPU 原件/接口、source inventory 和 source-only 验证见 manifest 与 FINALIZATION_NOTES_ZH.md。'
        '实际 checkpoint exporter 已成功并由根准入；本目录只读四份返回 JSON 元数据，固定四臂及735/353矩阵，未恢复NPZ。'
        '后续仍须实际 encoder lock、前置计划、七窗口、28 F32及四个独立正常阶段。源码/AST不是任何后续实际通过。\n')
    draft+='\n## 8. 最终接线附注\n\n请同时阅读 `FINALIZATION_NOTES_ZH.md`；其准确说明实际checkpoint、源布局、单向lock及后续身份门。\n'
    put(ROOT/'PROTOCOL_ZH.md',draft.encode('utf8'));copy('PROTOCOL_ZH.md')
    raw=encoded({'schema':'ndu.modal4.n7.dependencies.v2','dependencies':scope,
        'all_inherited_original_bytes_unchanged':True,'candidate_imports':0})
    put(ROOT/'DEPENDENCIES_PINNED.json',raw);copy('DEPENDENCIES_PINNED.json')
    if len(files)>192:raise ValueError('Do not widen inherited192-member manifest bound')
    if members(DEST)!=files:raise ValueError('Exact scientific inventory before manifest')
    source_manifest=put(DEST/'SOURCE_MANIFEST.json',encoded({'schema':'ndu.modal4.n7.source.v2','files':files}))
    executor_files={name:pin((ROOT/'execution'/name).read_bytes()) for name in
        ('execute_n7.py','n7_supervise.py','SUPERVISION_REUSE.json')}
    observed=members(ROOT/'execution')
    if observed!=executor_files:raise ValueError('Exact separate three-member execution inventory')
    executor_manifest=put(ROOT/'execution/EXECUTOR_MANIFEST.json',encoded({
        'schema':'ndu.modal4.n7.executor.v2','files':executor_files}))
    python=[]
    for prefix,base,inventory in (('frozen_source',DEST,files),('execution',ROOT/'execution',executor_files)):
        for name,rec in inventory.items():
            if not name.endswith('.py'):continue
            raw=(base/name).read_bytes();text=raw.decode('utf8')
            ast.parse(text,filename=prefix+'/'+name);compile(text,prefix+'/'+name,'exec',dont_inherit=True)
            python.append({'name':prefix+'/'+name,**rec})
    if members(DEST)!=dict(files,**{'SOURCE_MANIFEST.json':source_manifest}):
        raise ValueError('Scientific source changed after compile-only')
    templates={}
    for path in sorted((ROOT/'templates').glob('*.json')):
        if path.name=='GPU_ADMISSION_PORT.template.json':continue
        value=json.loads(path.read_bytes())
        if path.name.startswith(('ROOT_BINDING_','ROOT_PUBLICATION_')):
            value['source_manifest_sha256']=source_manifest['sha256']
            value['executor_manifest_sha256']=executor_manifest['sha256']
        if path.name.startswith('PENDING_NORMAL_'):
            values={'PENDING_FINAL_SOURCE_MANIFEST':source_manifest['sha256'],
                    'PENDING_FINAL_EXECUTOR_MANIFEST':executor_manifest['sha256']}
            value['args']=[values.get(x,x) for x in value['args']]
        templates[path.name]=put(ROOT/'templates_frozen'/path.name,encoded(value))
    raw=(ROOT/'dependencies/gpu'/port['actual_admission_template_member']).read_bytes()
    templates['GPU_ACTUAL_ADMISSION.template.json']=put(ROOT/'templates_frozen/GPU_ACTUAL_ADMISSION.template.json',raw)
    report={'schema':'ndu.modal4.n7.static-source.v2','source_manifest':source_manifest,
        'executor_manifest':executor_manifest,'source_members':len(files),'executor_members':len(executor_files),
        'python_AST_and_compile_only':python,'templates':templates,
        'all_inherited_bytes_checked':scope,'candidate_imports_or_calls':0,'new_data_reads':0,
        'normal_STARTs':0,'AST_not_scientific_qualification':True}
    report_pin=put(ROOT/'STATIC_SOURCE_REPORT.json',encoded(report))
    print(json.dumps({'source_members':len(files),'executor_members':len(executor_files),
        'AST':len(python),'source_manifest':source_manifest,'executor_manifest':executor_manifest,
        'report':report_pin,'candidate_imports_or_calls':0}))


if __name__=='__main__':main()
