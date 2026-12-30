"""Package sealed observations without invoking any tested implementation."""
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import argparse
import csv
import hashlib
import io
import json


def new(path, data):
    with path.open('xb') as out:
        out.write(data.encode() if isinstance(data, str) else data)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', type=Path, required=True)
    run = ap.parse_args().run.resolve()
    dst = Path(__file__).resolve().parent
    r = json.loads((run/'REFERENCE_RESULT.json').read_text())
    e = json.loads((run/'EXECUTION.json').read_text())
    source = 'd9288f9126b23abc85752b122e901fc3321a6ba0'
    assert r['passed'] and r['checks'] == r['checks_passed'] == 1246
    assert e['complete'] and e['source_commit'] == source
    assert all(p['exit_code'] == 0 for p in e['processes'])
    for name in ('REFERENCE_RESULT.json', 'EXECUTION.json'):
        new(dst/name, (run/name).read_bytes())
    for name, rows in [('WIDTH_COMPARISONS.csv',r['direct_comparisons']),('TREE_COMPARISONS.csv',r['tree_comparisons'])]:
        out = io.StringIO(newline='')
        w = csv.DictWriter(out, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
        new(dst/name, out.getvalue())
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    matplotlib.rcParams['svg.fonttype'] = 'none'
    rows = r['direct_comparisons']; y = list(range(len(rows)))
    fig, ax = plt.subplots(figsize=(9.5, 9))
    ax.barh([v-.18 for v in y], [float(x['continuum_width']) for x in rows], .34, color='#8192a4', label='Continuous support box')
    ax.barh([v+.18 for v in y], [float(x['finite_width']) for x in rows], .34, color='#087f8c', label='Actual finite child support')
    ax.set_yticks(y, [x['case'] for x in rows]); ax.invert_yaxis()
    ax.set_xlabel('Enclosed action-value width (smaller is tighter)')
    ax.set_title('All 25 feasible frozen cases; 14 strict reductions')
    ax.grid(axis='x',alpha=.2); ax.legend(loc='lower right')
    fig.text(.1,.015,'Synthetic exact-moment qualification. Widths below 1e-45 appear zero on this linear scale.',fontsize=9)
    fig.tight_layout(rect=(0,.035,1,1)); fig.savefig(dst/'FINITE_WIDTHS.svg',metadata={'Date':None}); plt.close(fig)
    pair = [x for x in r['tree_comparisons'] if x['case']=='T02']
    fig, ax = plt.subplots(figsize=(7.5,3.7))
    values = [float(x['actual_root_policy_value']) for x in pair]
    ax.barh(['Continuous box: action 1','Finite support: action 0'], values, color=['#8192a4','#087f8c'])
    ax.invert_yaxis(); ax.set_xlim(-1.8,0)
    ax.set_xlabel('Independent exact-model policy value (larger is better)')
    ax.set_title('Frozen T02: policy value improves by 0.3938033591')
    for i,v in enumerate(values): ax.text(v-.025,i,f'{v:.9f}',ha='right',va='center',fontsize=9)
    ax.grid(axis='x',alpha=.2); fig.tight_layout(); fig.savefig(dst/'T02_CHOICE.svg',metadata={'Date':None}); plt.close(fig)
    archive = dst/'FINITE_EXTREMA_EXECUTION_d9288.zip'; members=[]
    with ZipFile(archive,'x',compression=ZIP_DEFLATED,compresslevel=9) as z:
        for p in sorted(run.rglob('*')):
            if not p.is_file(): continue
            data=p.read_bytes(); name=p.relative_to(run).as_posix()
            info=ZipInfo(name,date_time=(2026,12,30,0,0,0)); info.compress_type=ZIP_DEFLATED; info.external_attr=0o100644<<16
            z.writestr(info,data,compresslevel=9); members.append({'path':name,'bytes':len(data),'sha256':sha(data)})
    with ZipFile(archive) as z:
        assert z.testzip() is None and len(z.namelist())==len(members)
        for m in members:
            data=z.read(m['path']); assert len(data)==m['bytes'] and sha(data)==m['sha256']
    data=archive.read_bytes()
    manifest={'schema':'hepta.finite-child-extrema-evidence.v1','source_commit':source,'archive':archive.name,'archive_bytes':len(data),'archive_sha256':sha(data),'raw_files':len(members),'raw_bytes':sum(x['bytes'] for x in members),'zip_timestamp':'deterministic packaging metadata; execution times remain in raw records','postprocessing_candidate_calls':0,'entries':members}
    new(dst/'EVIDENCE_MANIFEST.json',json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    table='\n'.join(f'| {x["case"]} | {float(x["continuum_width"]):.10g} | {float(x["finite_width"]):.10g} | {"是" if x["strict_reduction"] else "否"} |' for x in rows)
    timing='\n'.join(f'| {p["name"]} | {p["elapsed_seconds"]:.9f} | {p["exit_code"]} | {p["stderr_bytes"]} |' for p in e['processes'])
    report=f'''# 有限子节点支持上的 NDU 精确矩极值：实际执行结果

## 结论与冻结来源

预先冻结的 36 个直接案例、5 棵有限树及拒绝控制，经独立参考检查 **1246/1246 通过**。25 个可行直接案例中 14 个严格收紧动作价值区间；全部新区间包含独立参考值，并在预定舍入余量内包含于原连续支持区间。冻结 T02 将保守选择从动作 1 修正为动作 0，实际已知模型的策略值由 −1.4746694664311927 提升到 −1.080866107376659，增量 **0.3938033590545337**。

输入与定理先冻结于 `10794f7617fe35105792213f06d749e7580c4dee`；完整候选、独立参考及执行器冻结于 `{source}`，11/11 文件内容和 Git blob 在执行前回读。原 core、旧兼容门和新 overlay 的精确身份保留于 `SOURCE_MANIFEST.json`。本整理程序在执行后创建，候选调用数为零。

## 推导及范围

对实际子节点 critic 集合 t_i∈[−4,0]，矩的可行域为 conv{{(t_i,t_i²)}} 与输入矩盒的交集。下边界由相邻点弦线组成，上边界是两个极端点的弦线。原 IEEE β 满足 4β<1，故 Φ(μ,s)=μ−β(√(1+s−μ²)−1) 对均值递增、对二阶矩递减；沿两条非增矩边界对均值仍递增。可行均值两端对应的矩给出尖锐极值，再使用原 P256 向外舍入及原收费逆函数。完整证明及位宽界见 [PROTOCOL_AND_THEOREM_ZH.md](PROTOCOL_AND_THEOREM_ZH.md)。

每动作仍为两次风险函数、两次平方根和一次原逆函数；新增扫描至多 7 段，计数器上限 448。总工作限额 8192 和原预算未放宽。兼容门先拒绝与实际支持不相容的矩，包括未选动作。有限支持兼容与极值推导不证明真实转移概率、校准或训练数据来源。

## 全部可行直接案例

| 案例 | 原连续支持宽度 | 有限支持宽度 | 严格收紧 |
| --- | ---: | ---: | :---: |
{table}

![全部可行案例](FINITE_WIDTHS.svg)

完整精度在 CSV 和 REFERENCE_RESULT.json。图为线性轴，1e−45 以下宽度视觉上接近零；仍保留向外舍入误差。

## 策略结果与尚存价值界损失

T02 的新策略达到该已知模型的最优值；T03 保留用户指定的较差策略。T04 使用非拓扑编号两层树，T05 保留并列时首个动作规则。

![T02 实际策略值](T02_CHOICE.svg)

原残差传播仍以 critic 为中心保留单侧误差。T02 虽选最优动作，根遗憾上界仍为 **0.4191338926233410**。T01 上界由 0.1217596273 降到 0.0888838853；T04 由 1.1791729919 降到 0.9660876119。动作矩极值已收紧，端到端价值界的 critic 锚定损失仍需单独推导和验证。本轮记录保持不变。

## 实际执行

| 进程 | 实际秒数 | 退出码 | stderr 字节 |
| --- | ---: | ---: | ---: |
{timing}

原进程实际进入 35 个公开调用，全部 COMPLETE；有限支持进程实际进入 52 个调用：35 COMPLETE、12 EMPTY_MOMENT_SET、1 INPUT_REJECTED、1 UNKNOWN_INPUT、2 TIMED_OUT、1 WORK_LIMIT。包括受控晚到、持久过期时间和真实新增计数器超额拒绝。两者各完成 34 个动作逆函数。

独立参考使用 110 位 Decimal 与 Fraction 多边形裁剪、顶点和边中点；不导入候选、不复用候选的均值端点公式。实际 172 次逆函数、49920 次二分、50264 次 h 求值；预定参考容差 1e−70，包含余量 1e−45。两组调用记录分别封存后才运行参考。每个进程外层限制为 120 秒墙钟、1 GiB 地址空间、120/121 秒软硬 CPU、16 MiB 文件大小、128 文件描述符和单线程环境。

这些秒数是单次受限主机观察，有限支持进程本轮较慢，不能据此宣称性能优势。模型前向、训练和原生运行均为 0；自然总体覆盖和实际主机费用仍未知。权限保持 DENY_ALL。

## 完整原始证据

`{archive.name}` 保存 {len(members)} 个原始文件，共 {manifest['raw_bytes']} 字节，包括每次 entered/returned、封存清单、进程元数据、逐项参考检查和全部日志。压缩包 {len(data)} 字节，SHA-256 `{manifest['archive_sha256']}`；写后逐成员解压、核对大小及 SHA-256 全部一致。ZIP 固定日期仅为打包元数据，实际时刻保留于原记录。

实际命令：

```sh
python -B run.py --repository /workspace/scratch/b9492ff2017b/finite-child-gate-464092f-run01 --output /workspace/scratch/b9492ff2017b/finite-child-extrema-d9288-run01 --source-commit {source}
```

复现需要清单所列原始 core 与兼容门，并指定新的空输出目录；执行器不覆盖已有运行。证据成员清单保留于 EVIDENCE_MANIFEST.json。
'''
    new(dst/'RESULTS_ZH.md',report)
    print(json.dumps({k:v for k,v in manifest.items() if k!='entries'},ensure_ascii=False))


if __name__=='__main__': main()
