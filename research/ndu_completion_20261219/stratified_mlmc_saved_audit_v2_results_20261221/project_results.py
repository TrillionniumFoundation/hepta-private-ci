"""Project completed saved-audit evidence; do not re-evaluate numerical checks."""
import argparse
import hashlib
import json
from pathlib import Path


def identity(path):
    assert path.is_file() and not path.is_symlink()
    data=path.read_bytes()
    return {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}


def read(path):
    return json.loads(path.read_bytes())


def closed(root,expected):
    assert identity(root/'MANIFEST.json')['sha256']==expected
    files=read(root/'MANIFEST.json')['files']
    assert {str(p.relative_to(root)) for p in root.rglob('*') if p.is_file()}==set(files)|{'MANIFEST.json'}
    assert {n:identity(root/n) for n in files}==files
    return identity(root/'MANIFEST.json')


def same(a,b):
    assert type(a) is type(b)
    if isinstance(a,dict):
        assert a.keys()==b.keys()
        for k in a:same(a[k],b[k])
    elif isinstance(a,list):
        assert len(a)==len(b)
        for x,y in zip(a,b):same(x,y)
    elif isinstance(a,float):
        assert a.hex()==b.hex()
    else:
        assert a==b


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw',type=Path,required=True)
    args=parser.parse_args();raw=args.raw.resolve();out=Path(__file__).resolve().parent
    assert {p.name for p in out.iterdir()}=={'project_results.py'}
    own=identity(Path(__file__).resolve())
    before=closed(raw,'0abc2170f065b81e159e636614f25b53d8cf3f64f789b6a3890967cb45fdc616')
    run,execution=raw/'run',raw/'execution'
    a=read(run/'audit/AUDIT.json');o=read(run/'RESULT.json')
    receipt=read(execution/'ACTUAL_EXECUTION_RECEIPT.json');tool=read(execution/'ACTUAL_TOOL_TERMINAL.json')
    assert tool['exit_code']==receipt['actual_external_exit_code']==o['actual_child_exit']==0
    assert a['passed'] is True and a['stage']=='completed' and a['failures']==[]
    assert o['passed'] is True and not any(o[k] for k in ['errors','io_errors','interrupted_signals','timed_out'])
    assert o['descendant_cleanup']=={'complete':True,'final_waitid':'ECHILD','live_polls':0,'observed':[]}
    assert a['source_before']==a['source_after'] and a['input_before']==a['input_after']
    assert sum(map(len,a['input_before'].values()))==51 and o['identity_before']==o['identity_after']
    assert a['states']['saved_states_verified']==76035 and a['states']['legal_candidate_inequalities']==7325130
    assert a['comparisons']['rows']==75 and a['comparisons']['methods_per_row']==4
    zero=('newly_solved_dp_tables','new_dp_optimum_values','new_atoms','new_random_draws','new_native_calls','new_model_calls','optimizer_updates')
    assert all(a[k]==0 for k in zero)

    def save(name,value):
        data=(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
        same(value,json.loads(data))
        assert all(x not in data for x in [b'/workspace/',b'/tmp/',b'launch_nonce'])
        with (out/name).open('xb') as f:f.write(data)

    summary={k:a[k] for k in ['schema','passed','exit_code','stage','publication','source_freeze_sha256',
        'original_publication','author_scope','scope','moments','states','comparisons','main_elapsed_ns','timing_scope',*zero]}
    summary.update(public_projection=True,source_and_51_inputs_unchanged=True,
        original_v1_actual_exit=1,original_v1_failure_preserved=True,
        original_v1_failure_publication='b544a76f0b60b14ec8b8c50022b22d0bf11f6c24',
        raw_run_manifest=identity(run/'MANIFEST.json'),raw_execution_manifest=identity(execution/'MANIFEST.json'),
        raw_audit=identity(run/'audit/AUDIT.json'),raw_bundle_manifest=before,
        bounds_scope='Saved finite laws, costs, budgets and objective; no future-distribution or wall-time advantage claim')
    save('SUMMARY.json',summary)
    for name in ['LEVEL_RECHECK.json','STATE_RECHECK.json','COMPARISON_RECHECK.json']:
        save(name,read(run/'audit'/name))
    assert len(read(out/'LEVEL_RECHECK.json'))==15 and len(read(out/'COMPARISON_RECHECK.json'))==75
    save('ACTUAL_EXIT_PUBLIC.json',dict(schema='hepta.stratified-saved-audit.actual-exit-public.v2',
        actual_external_exit=tool['exit_code'],actual_child_popen_wait=o['actual_child_exit'],
        actual_processes_started=o['actual_processes_started'],timed_out=o['timed_out'],
        final_cleanup=o['descendant_cleanup'],errors=[],io_errors=[],
        science_publication=a['publication'],source_freeze_sha256=a['source_freeze_sha256'],
        execution_publication=receipt['execution_publication'],execution_freeze_sha256=o['execution_freeze_sha256'],
        initial_tool_chunk=receipt['initial_chunk'],terminal_tool_chunk=receipt['terminal_chunk'],
        raw_actual_receipt=identity(execution/'ACTUAL_EXECUTION_RECEIPT.json'),
        science_main_elapsed_ns=a['main_elapsed_ns'],outer_main_elapsed_seconds=o['main_elapsed_seconds'],
        timing_is_not_inference_latency=True))
    save('RAW_RUN_MANIFEST.json',read(run/'MANIFEST.json'))
    save('RAW_EXECUTION_MANIFEST.json',read(execution/'MANIFEST.json'))
    text='''# 分层硬预算保存结果：V2 审计通过，负结果不变

唯一 V2 外部 OS 退出0；实际 Popen.wait 0、normal kernel exit 0、最终 ECHILD，未超时，日志与清理无错误。
75层矩、76,035已保存状态、7,325,130局部候选不等式及字典序选择、27,510最终状态不等式和75组四方案完整账本通过。
这里只读取保存 Fraction 矩和状态，核合法性、局部 Bellman 条件及归纳最优性；没有重跑原solver、求新最优表、生成atoms/RNG、模型/native或训练。

三个非direct方法的全部75项对照均为higher、0 lower；affine的15项分层负结果完整保留。
完整15组层矩、75组成本及差值在三个RECHECK JSON，不以审计通过掩盖方法没有优势。
结论只涵盖冻结有限目标、分布、成本和预算，不声称真实wall-time优势或未来任务最优。

V1唯一运行真实退出1：把动态loaded_runtime观察集当成固定文件身份，数值审核前被误拒；旧失败包和公开提交b544a76f完整保留。
V2数学三源原字不变，只校正provenance范围：frozen首末相等、已有加载路径不删不改，新增12模块和4映射按原保存AFTER精确绑定；不是未来通用白名单。
科学源67b54fb1b61e85e9758a868382d67c4b3601d157，执行源a6b1ce05517799580d4b7d9bc6194ef2e53bc508；全部51输入和源前后相同。

science main为17.799143333秒，outer main为18.251421286秒；作用域不同且有包含关系，不能相加或当估计器推理延迟。
这是原分层solver的另一路保存结果核查，审计作者参与上游saved-cost工作；不冒称所有环节作者独立。
投影只读已完成结果，JSON保留类型、列表顺序和浮点精确表示；私有路径/PID及详细原件留完整归档。
'''
    with (out/'RESULTS_ZH.md').open('x') as f:f.write(text)
    assert closed(raw,before['sha256'])==before and identity(Path(__file__).resolve())==own
    files={p.name:identity(p) for p in sorted(out.iterdir()) if p.is_file()}
    save('PUBLIC_MANIFEST.json',dict(schema='hepta.stratified-saved-audit.public-results.v2',
        files=files,projection_only=True,inputs_unchanged=True,scientific_rerun=False))
    lines=sum(len(p.read_bytes().splitlines()) for p in out.iterdir() if p.is_file())
    assert lines<500 and all(len(p.read_bytes().splitlines())<800 for p in out.iterdir() if p.is_file())
    print(json.dumps(dict(passed=True,files=len(files)+1,total_lines=lines,
        public_manifest=identity(out/'PUBLIC_MANIFEST.json'),scientific_rerun=False),sort_keys=True))


if __name__=='__main__':
    main()
