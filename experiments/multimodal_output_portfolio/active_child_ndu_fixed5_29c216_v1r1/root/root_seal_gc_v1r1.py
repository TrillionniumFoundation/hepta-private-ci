"""Freeze the explicit row-context repair; never import candidate code."""
from pathlib import Path
import ast, base64, difflib, hashlib, json, zipfile

BASE = Path('/workspace/scratch/29c21622cfa1')
OLD = BASE / 'ndu_gain_continuation_graph_v1'
ROOT = BASE / 'ndu_gain_continuation_graph_v1r1'
DELIVERY = BASE / 'ndu_gain_continuation_graph_v1r1_delivery'

def pin(b):
    return {'bytes':len(b), 'sha256':hashlib.sha256(b).hexdigest()}

def body(value):
    return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()

def write(path, raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f:f.write(raw)
    assert path.read_bytes()==raw

def main():
    assert not (ROOT/'SOURCE_MANIFEST.json').exists()
    DELIVERY.mkdir()
    previous=json.loads((OLD/'SOURCE_MANIFEST.json').read_bytes())
    peer=BASE/'repo_audit_gain_continuation_graph_peer_v1'
    for name in ('HANDOFF.json','REVIEW_ZH.md','READ_LIST.json','STATIC_METADATA_CHECK.json'):
        write(ROOT/'provenance/v1_peer'/name,(peer/name).read_bytes())
    oldstatic=(ROOT/'metadata/STATIC_CHECK.json').read_bytes()
    write(ROOT/'provenance/GC_V1_STATIC_CHECK.original.json',oldstatic)
    syntax=[]
    for p in sorted(ROOT.rglob('*.py')):
        raw=p.read_bytes();name=p.relative_to(ROOT).as_posix()
        tree=ast.parse(raw,filename=name);compile(tree,name,'exec',dont_inherit=True)
        syntax.append(dict(path=name,lines=len(raw.splitlines()),AST_compile_only=True,**pin(raw)))
    assert len(syntax)==151
    new=[p for p in syntax if not p['path'].startswith('dependencies/')]
    assert len(new)==21
    for name,wanted in previous['files'].items():
        if name.startswith('dependencies/'):
            assert pin((ROOT/name).read_bytes())==wanted,name
    delta=[];patch=[]
    for name,wanted in previous['files'].items():
        raw=(ROOT/name).read_bytes()
        if pin(raw)!=wanted and name!='metadata/STATIC_CHECK.json':
            delta.append({'path':name,'before':wanted,'after':pin(raw)})
            if name.endswith(('.py','.md','.json')):
                patch.extend(difflib.unified_diff((OLD/name).read_text().splitlines(True),
                    raw.decode().splitlines(True),fromfile='v1/'+name,tofile='v1r1/'+name))
    allowed={'source/gc_reverse.py','source/gc_qualification.py','source/gc_contract.py',
             'source/gc_runtime_contract.py','PROTOCOL_ZH.md','PROTOCOL.json',
             'templates/NORMAL_PREFLIGHT_REQUEST.template.json',
             'templates/NORMAL_SAVED_READER_REQUEST.template.json',
             'templates/NORMAL_SCIENCE_REQUEST.template.json',
             'templates/NORMAL_SOURCE_INSTALL_REQUEST.template.json',
             'templates/ROOT_BINDING.template.json','templates/SAVED_READER_BINDING.template.json'}
    assert {x['path'] for x in delta}==allowed
    revision={'schema':'ndu.active-child-C0.revision.v1r1','source_only':True,
        'old_manifest':pin((OLD/'SOURCE_MANIFEST.json').read_bytes()),
        'closed_source_blocker':'GC-B01: actual row packet passed to retained reverse phase',
        'protocol_correction':'GC-P01: per-row Recorder.call 194, including eight full_rollout calls',
        'scientific_matrix_unchanged':True,'old_source_not_executed':True,
        'independent_root_key_profile':True,'candidate_imports':0,'science_calls':0,
        'changed_existing_files':delta,'unchanged_existing_payloads_excluding_static':
            len(previous['files'])-len(delta)-1}
    write(ROOT/'metadata/REVISION.json',body(revision))
    write(ROOT/'REVISION.patch',''.join(patch).encode())
    write(ROOT/'REVISION_ZH.md',('''# 同图 V1R1：恢复反向保存的真实行身份

本版独立修复 GC-B01：reverse 必须接收现有 set_phase 回调，在每行开始时按该行真实 packet.identity 恢复 center_reverse 上下文，并在跨行聚合前清除。qualification 显式传入同一个保存器回调。数字 stencil 的原始归属门保持不变，所有原请求/返回仍完整保留。

GC-P01 的文案改为每行194次 Recorder.call，其中包含八次完整 gc.full_rollout。科学函数、固定五个 N2 forward、五列反向、费用、方向、步长、阈值和资源上限未变。仅作业根、key 与 profile 使用独立 v1r1 身份。

旧源码、静态检查和独立 HOLD 报告在 provenance 原字保留；旧版没有科学执行。当前仍为源码修复，实际正常作业及独立保存数据回读须另行取得结果。
''').encode())
    static={'schema':'ndu.active-child-C0.source-check.v1r1',
        'all_python_AST_compile_only':len(syntax),'all_sources':syntax,
        'new_Python':len(new),'new_files':new,'new_source_lines':sum(x['lines'] for x in new),
        'candidate_imports':0,'candidate_function_calls':0,'new_target_reads':0,
        'science_native_FD_interval':0,'all_readable_top_markdown_at_most_500_lines':
            all(len(p.read_bytes().splitlines())<=500 for p in ROOT.glob('*.md'))}
    (ROOT/'metadata/STATIC_CHECK.json').write_bytes(body(static))
    payload={p.relative_to(ROOT).as_posix():pin(p.read_bytes()) for p in sorted(ROOT.rglob('*')) if p.is_file()}
    mf={k:v for k,v in previous.items() if k!='files'}
    mf.update(schema='ndu.actual-active-child.same-N2-C0.source-manifest.v1r1',
              payload_count=len(payload),files=payload)
    mraw=body(mf);write(ROOT/'SOURCE_MANIFEST.json',mraw)
    zp=DELIVERY/'SOURCE_ORIGINALS.zip'
    with zipfile.ZipFile(zp,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name in sorted(list(payload)+['SOURCE_MANIFEST.json']):
            item=zipfile.ZipInfo(name,date_time=(2026,12,25,0,0,0));item.compress_type=zipfile.ZIP_DEFLATED
            item.external_attr=0o100444<<16;z.writestr(item,(ROOT/name).read_bytes())
    expected=dict(payload,**{'SOURCE_MANIFEST.json':pin(mraw)})
    with zipfile.ZipFile(zp) as z:
        assert len(z.infolist())==len(expected) and set(z.namelist())==set(expected)
        for name,wanted in expected.items():assert pin(z.read(name))==wanted
    zraw=zp.read_bytes()
    handoff={'schema':'ndu.active-child-C0.handoff.v1r1','status':'FROZEN_SOURCE_ONLY_PENDING_FINAL_PEER',
        'root':str(ROOT),'source_manifest':dict(path=str(ROOT/'SOURCE_MANIFEST.json'),**pin(mraw)),
        'source_zip':dict(path=str(zp),**pin(zraw)),'payloads':len(payload),'zip_members':len(expected),
        'python_AST':len(syntax),'new_python':len(new),'science_calls':0,'candidate_imports':0,
        'old_original_profile_not_run':True,'revision':revision,
        'normal_root':'/home/qian-qi/work/ndu-active-child-ndu-fixed5-29c21622-v1r1',
        'matrix':json.loads((ROOT/'PROTOCOL.json').read_bytes())['matrix']}
    write(DELIVERY/'HANDOFF.json',body(handoff))
    packet={'schema':'ndu.active-child-C0.complete-source.v1r1','source_manifest':pin(mraw),
        'archive':dict(pin(zraw),base64=base64.b64encode(zraw).decode()),'handoff':handoff}
    write(DELIVERY/'SOURCE_PACKET.json',body(packet))
    print(json.dumps({k:v for k,v in handoff.items() if k not in ('revision','matrix')},sort_keys=True))

if __name__=='__main__':main()
