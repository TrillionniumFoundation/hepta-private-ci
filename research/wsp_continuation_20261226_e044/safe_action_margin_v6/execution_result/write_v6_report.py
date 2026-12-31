"""Render a report from immutable saved v6 receipts, without model execution."""
from pathlib import Path
import json,collections

def main():
    root=Path(__file__).resolve().parent
    summary=json.loads((root/'ALL20_RAW_SUMMARY.json').read_bytes())
    pipeline=json.loads((root/'result/PIPELINE_RESULT.json').read_bytes())
    delivered=json.loads((root/'LOCAL_ARCHIVE_DELIVERY_VERIFIED.json').read_bytes())
    lines=['# v6：原 147 权重安全动作编辑与同目标训练的完整结果','',
    '## 结论','',
    '本轮在真实 ROG 上一次完成 27 个冻结阶段。20 个原始候选全部保留；Direct、Head-Adam、APG 与两个机制消融的五个最终别名全部回退到原 E6。完整模型物化后逐字相同，因而按预注册的无差异出口，在测试熵产生之前结束。实际新测试世界数为零，不能把计划中的 1,024 世界描述成已执行，也不能给出总体等价或模型能力提高的结论。','',
    '训练域上 Direct 的三个有锚点候选确实通过全状态 Bellman 安全检查，并提高同一 pooled NDU J。数值优化证书非常紧；瓶颈发生在新 selection 世界的策略收益与安全验收，不是直接求解器未能降低所声明的凸 surrogate。','',
    '## 冻结范围与身份','',
    '- 科学预注册：`bae2d866c53472d1b113917fad95735e4e46caa6`；协议 SHA256 `ea3981b2befb5bf46ccaa443816633bf0468cc3be8c42e09bf357df32fada875`。27 个科学源文件保持不变。',
    '- Host 预注册：`f36123c1ea558187fd893dab88b332d9dec0e718`；依赖供应预注册：`3e58ae23c938c2e1cee4e65f210edb512cc5cb00`。',
    '- 原完整 E6：172,222 B，SHA256 `da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d`。编辑仅原 w2 的前三行和 b2 的前三项，共 147 个 F64 词，另外 4,177 个网络词受保护。',
    '- 32 个 TRAIN、16 个 selection。动作索引：STOP=0、WAIT=1、READ=2、REPAIR=3、SUBMIT_0=4、SUBMIT_1=5。原 Actor decoder、mask 与最低索引 argmax 均用于实际验收。',
    '- 原 J = mean − CVaR95(loss)/4 − 0.01 × inclusive calls。先混合全部世界 PMF，再求同一个全局 CVaR 阈值；不平均各世界或分片的 CVaR。',
    '- 同一 soft squared-hinge + ridge + ball 目标比较 Direct、Head-Adam4096 和 APG4096。此处的 Head-Adam 不是全 trunk BP；Direct 使用解析导数，不能称完全无导数。',
    '- 两个消融分别删除全部 safety rows、只保留旧 baseline 正占用 safety rows。其 selection 继承主 Direct 的 witness，不另行多重挑选。','',
    '## 求解与表达范围','',
    f"TRAIN 编译得到 {summary['compile']['classes']:,} 个隐藏/合法动作/终端分数别名类、{summary['compile']['safety_rows']:,} 条完整安全行、{summary['compile']['old_occupancy_safety_rows']:,} 条旧占用安全行和 {summary['compile']['positive_opportunities']:,} 个正优势机会。REPAIR 未找到规定的正优势锚点，五个 REPAIR 臂明确保存为零编辑；它们不是优化失败，也不是全参数域不可行证明。",
    '',
    '下表 objective 与 gap 均评价实际保存后的 F64 参数差；精确 Fraction 值在各 FIT 回执与 ALL20_RAW_SUMMARY.json 中。gap 是共同 surrogate 最优值的有效上界，不是全局策略 J 的最优性证书。Soft hinge 的非零残差不等同于硬约束失败，最终以实际 Actor 的 Bellman/J 门为准。','',
    '| 原始臂 | saved norm | base objective | saved objective | gap 上界 | TRAIN ΔJ | TRAIN unsafe 全/可达 | selection ΔJ | selection unsafe 全/可达 | solver CPU s |',
    '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in sorted(summary['rows'],key=lambda x:(x['family'],x['anchor'])):
        lines.append('| '+ ' | '.join([r['label'],f"{r['saved_norm']:.9g}",f"{r['base_objective']:.9g}",f"{r['realized_objective']:.9g}",f"{r['realized_gap_upper']:.9g}",f"{r['train_J_gain']:.9g}",f"{r['train_unsafe_all_states']}/{r['train_unsafe_reachable_states']}",f"{r['selection_J_gain']:.9g}",f"{r['selection_unsafe_all_states']}/{r['selection_unsafe_reachable_states']}",f"{r['solver_CPU_seconds']:.6f}"])+' |')
    lines += ['', '所有 15 个非零原始臂都成功保存，实际 Fraction 范数在原球内；没有把序列化或舍入失败藏成零结果。主要三方法各 147 词改变；两个消融的非零臂各 98 词改变。原始臂保存的是隔离 nominal 的 fit checkpoint；只有预声明的最终别名在 seal 后物化为完整原始 checkpoint，因此不声称 20 个原始臂均执行了完整模型物化门。','',
    '## 回退原因与 all-state / candidate-reachable 的区别','',
    '冻结主选择门要求：锚点可用、TRAIN 全状态安全且 J 严格改善、selection 全状态安全、selection J 严格改善。Direct WAIT 和 READ 在 selection 各有一个不可达 unsafe 状态，可达 unsafe 为零；但是它们的 selection ΔJ 也精确等于零。因此，即使未来独立预注册改成候选可达安全门，这两臂依然会因严格改进门平手回退。不能只把本轮失败归咎于不可达状态拒绝。','',
    'Direct terminal 在 selection 有一个候选可达 unsafe 状态，ΔJ = −0.01940637443；它同时违反安全与收益门。Adam/APG 的 terminal 亦有可达问题且收益下降。APG terminal 还未通过 TRAIN 的可达安全；Adam terminal 虽 TRAIN 可达 unsafe 为零，但有两个全状态 unsafe，所以被冻结 TRAIN 门拒绝。全部具体拒绝字段保留在 JSON/CSV。','',
    '安全改进恒等式本身只要求候选自己的所有正占用增强状态动作具有非负 baseline 优势；在同一 law、同一 pooled baseline eta 下，该条件比全状态门弱。未来可研究这个更精确门，但必须覆盖新候选自身新增可达状态，不能退化为只检查旧 baseline occupancy。有限 TRAIN 或 selection 证书不自动覆盖新的 IID/OOD 世界或市场。','',
    '## 基线指标','',
    '| 域 | mean | CVaR95 loss | calls | J |','|---|---:|---:|---:|---:|']
    for name,m in summary['baseline'].items():lines.append(f"| {name} | {m['mean']:.12g} | {m['cvar']:.12g} | {m['calls']:.12g} | {m['J']:.12g} |")
    lines += ['', '## 实际成本与资源','',
    '正式 Colab/Kaggle 六账户 readiness 不可用后，按已发表的 ROG 后备路径执行。ROG 缺少 threadpoolctl 时，仅在本任务独立路径供应现有官方 3.6.0 纯 Python 字节；系统 Python/NumPy/SciPy 未改。实际环境是 Python3.14.4、NumPy2.3.5、SciPy1.16.3、zlib1.3.1、单线程 OpenBLAS0.3.32。没有云科学执行或本地科学重复。','',
    '每个子阶段真实绑定 45/46 CPU 秒、60 秒墙钟、1 GiB 地址空间、4 MiB 单文件、单 CPU 与 nice15。全部阶段在限额内完成，无重试、无更换随机种子、无生产采用。总 coordinator 期限仅作上界，任务在约 79 秒自然完成。','',
    '| 阶段 | 次数 | child CPU s | stage wall s 合计 |','|---|---:|---:|---:|']
    phase=collections.OrderedDict()
    for r in pipeline['stage_records']:
        d=phase.setdefault(r['phase'],[0,0.,0.]);d[0]+=1;d[1]+=r['child_total_CPU_seconds'];d[2]+=r['wall_seconds']
    for name,v in phase.items():lines.append(f'| {name} | {v[0]} | {v[1]:.6f} | {v[2]:.6f} |')
    lines += ['', f"科学 children CPU {pipeline['completed_science_child_CPU_seconds']:.6f}s；含依赖资格全部 children CPU {pipeline['all_children_CPU_seconds_including_failed_stage_and_dependency_preflight']:.6f}s；协调进程 CPU {pipeline['coordinator_CPU_seconds']:.6f}s；整体 wall {pipeline['wall_seconds']:.6f}s。求解器-only CPU 不能冒充完整 pipeline 成本。",'',
    '名为 entropy 的最后阶段先检查全五个完整 checkpoint 的 byte identity，命中 exact-zero 分支，实际没有生成 test seed。它不是看过测试后的早停。','',
    '## 交付与可复核边界','',
    f"完整私有包 `{Path(delivered['archive_path']).name}`：{delivered['archive']['bytes']:,} B，SHA256 `{delivered['archive']['sha256']}`。内层 MANIFEST 映射 1,735 原路径到 407 个 SHA256 对象；所有去重对象解压与原文件身份均核验。覆盖完整原始启动、所有阶段输入/输出、全部原始候选、封存、完整模型、资源与依赖文件。",
    '',
    'Controller transport/status/UNKNOWN 原请求身份在 execution_recovery_20261226 中单独交付；从未把旧 discovery UNKNOWN 擅自重派为新科学任务。真实 science job 是 `1a2b2bda28a-d253-301c9`，唯一 key `e044-v6-safe-margin-rog-pipeline-20261226-r1`。完整审计需同时检查原包及这个传输证据目录。',
    '',
    '本报告和摘要脚本只读已保存证据，零新 Actor、零新 world、零拟合。独立结果审计由 root 单独执行并记录；本报告不预先声称其已经通过。未验证项包括：新测试总体效应、OOD/市场收益、全 trunk 可达能力以及固定表示之外的改进。本轮是可信的负选择结果，同时给出训练内正改进与紧 surrogate 证书。','']
    (root/'V6_RESULTS.zh.md').write_text('\n'.join(lines))
    print(json.dumps({'report':str(root/'V6_RESULTS.zh.md'),'bytes':(root/'V6_RESULTS.zh.md').stat().st_size,'new_Actor_calls':0,'new_fits':0,'new_worlds':0}))
if __name__=='__main__':main()
