"""Build the report from completed immutable results; no experiment execution."""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "delivery"
OUT.mkdir(exist_ok=True)
audit = json.loads((ROOT / "record_audit_result/RESULT.json").read_text())
boot = json.loads((ROOT / "paired_bootstrap_once/RESULT.json").read_text())
assert audit["status"] == boot["status"] == "PASS"
table = "\n".join("| " + r["row"] + " | " + " | ".join(f"{r[m][t]:.3f}" for m in ("success", "strict")
    for t in ("new", "old", "d")) + " |" for r in audit["rows"])
ci_rows = []
for r in boot["metrics"]["success"]:
    if r["row"] not in ("ALTER-N (AlphaEdit)", "ALTER-R(0.3)", "Best session (s=0.5)", "Mean of the four sessions"):
        continue
    vals = []
    for t in ("new", "old"):
        e = r["paired_differences"][t]
        vals.append(f"{100*e['est']:+.3f} [{100*e['ci95'][0]:+.3f}, {100*e['ci95'][1]:+.3f}]")
    ci_rows.append("| " + r["row"] + " | " + ", ".join(r["reference_arms"]) + " | " + " | ".join(vals) + " |")
text = r'''# ALTER 算子复现、25 个公开 Checkpoint 记录核验与 Hepta 应用判断

研究日期：2026-12-21（America/New_York）；本包采用各实际事件的 UTC 原始时间戳。任务标识：0b80。所有结果来自已结束的唯一执行事件，失败和通信异常保留在证据中。

## 1. 结论

本轮实际完成了 ALTER 官方闭式算子的复现、四个发布 Agent 程序及其消融关系核验、25 个已发布 Checkpoint 的 15,000 条原始评测记录完整性与计数复算，以及两种成功口径下的配对 cluster bootstrap。固定解析修复显著恢复旧任务能力；Agent 最佳程序接近固定解析方案，但四个程序的平均新任务表现明显低于其共同 LoRA 起点。这支持在 Hepta 中采用有结构、可验证的局部编辑，同时要求用完整闭环任务收益验收，不能把一次最佳 Agent 程序当成普遍能力。

实际复现范围分为三层：官方合成算子/程序已在本环境执行；公开真实模型记录已逐条复算；原 3.8B 机器人模型、全部激活矩、真实 GPU 策略前向和 LIBERO 新 rollout 未在本轮重跑。下面的质量数字是原已发布 Checkpoint 的记录复算，不是本轮重新训练或重新采样得到的成绩。原始 79,139,517 字节记录已固定下载并校验，完整输入身份及下载代码在本包中；压缩后的 15,000 条结果投影也随包交付。

## 2. 固定来源与公开方法的边界

| 来源 | 固定身份 | 用途 |
|---|---|---|
| [ALTER 官方仓库](https://github.com/lzrbit/ALTER/tree/770e482888011db216801645a3971f4627831254) | `770e482888011db216801645a3971f4627831254` | 官方算子、四程序、统计函数、评测记录语义 |
| [ALTER 官方数据发布](https://huggingface.co/datasets/lzrbit/ALTER/tree/34349f603323864809f3b44d037432250d21ef9c) | `34349f603323864809f3b44d037432250d21ef9c` | Table II 的 25 arm、25 strict 报告、600-unit 计划 |
| [论文 v1](https://arxiv.org/html/2612.16706v1) | arXiv:2612.16706v1 | 作者的实验叙述与整体方法 |
| [项目页](https://lzrbit.github.io/ALTER/) | 本轮检索页面 | 发布入口；具体数字以固定数据和代码为准 |

代码与数据发布均声明 MIT；原代码 LICENSE 原样保留。公开论文版本属于预印本，不能改称已经同行评审确立的结论。

该方法先得到 LoRA 更新，再用局部输入二阶矩计算解析修复。Agent 接收模块、矩统计、算子与试跑接口，组织和选择权重变换。官方任务说明已经提供 ridge 等候选工具和特殊 time-MLP 分支要求；因此复现不能解读成 GPT 在完全无结构提示的情况下，自行从数值权重中发现新算法。解析修复阶段可以没有梯度更新，前置 LoRA 学习及基础模型训练的成本仍然存在。依据：固定仓库 README、ARTIFACTS、四个 `programs/*/program.py` 与 `wsp_cl` 源码。

## 3. 解析结构：为何可直接编辑，也为何不能推出端到端收益

设已有低秩更新为 \(D=BA\)，新任务及保护任务输入二阶矩为 \(C_n,C_g\succeq0\)。对 \(\mu>0\) 和 \(s\ge0\)，考虑层级局部目标

\[
J_s(T)=\operatorname{tr}((T-D)C_n(T-D)^\top)
 +s\operatorname{tr}(TC_gT^\top)+\mu\|T\|_F^2.
\]

令 \(M=C_n+sC_g+\mu I\succ0\)。正规方程是 \(T M=D C_n\)，所以

\[
T^*=D C_nM^{-1}=B\bigl[A C_nM^{-1}\bigr].
\]

因此保持 B 不变即可实现稠密目标的唯一最优更新；更新矩阵的秩不超过原低秩预算。它保持矩阵形状与秩上界，**不保证数值秩始终等于原 r**。本段是根据发布公式和源码作出的直接推导；`examples/minimal_ridge.py` 已实际核对低秩实现与稠密求解的一致性。

当 μ 固定，增大 s 会使保护能量 \(T_g\) 非增，使 \(T_n+\mu\|T\|_F^2\) 非减。这个结果来自两个 s 的最优性不等式相加，不等价于“所有任务成功率单调改善”。若让 μ 随 s 变化，不能直接套用同一单参数路径结论；广义特征向量也不必是欧氏正交基，不能把逐系数收缩直接解释成所有参数范数都下降。

四个发布程序确实有不同细节：s3 使用按样本数扣除 a 任务后得到的 anchor 矩，再按 0.25/0.75 混合；s=0.5 程序以 pooled guard 与 a 矩作另一种混合；其 time-MLP 处理也不同。s4a/s4b 的阻尼依赖系统矩 trace。不能将四个程序概括为只更改一个 s 的完全相同算法。本轮程序测试保留原字，验证它们与各自指定算子及单项消融的一致性；未把四程序的差异抹平。

对 Hepta，局部矩目标有三个直接限制。第一，状态表示或第一层改变以后，旧的输入矩未必仍代表新模型实际访问的分布。第二，First-Passage、Reset、Call/Put、Continuation 的动作或触发边界是离散分支，局部输出误差变小仍可能改变整条路径。第三，NDU 与尾部风险是全局目标；只保护平均层输出不能代替路径成本、累计费用状态、终止条件和 CVaR 的验证。

## 4. 实际执行及成本

| 独立事件 | 已执行内容 | 结果 | fsync 后内部 CPU / wall |
|---|---|---|---|
| `wsp0b80-alter-official-toy-once-v1` | 原 `minimal_ridge.py` 一次；原 `test_programs.py` 四项一次 | PASS | 1.170352 / 1.174605 秒 |
| `wsp0b80-alter-table2-record-audit-once-v1` | 固定 51 文件；全部 15,000 条记录与动作首块、积分状态；9,282 strict 行 | PASS；H durable exit 0 | 1.804775 / 1.805779 秒 |
| `wsp0b80-alter-released-paired-bootstrap-once-v1` | 原统计模块；两种口径；14 行；10,000 次 cluster 重采样；84 个点估计独立核对 | PASS | 4.016767 / 4.046978 秒 |

这些时间是本轮小型算子与已保存数据复算的内部成本，不是完整 3.8B 机器人模型编辑、LLM 推理、数据收集或训练成本，也不包括全部工具通信时间。下载 79,139,517 字节的独立事件使用 1.095325 CPU 秒和 79.393641 wall 秒。元数据读取、准备和归档另有原始回执。

合成算子与统计环境为 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0，单核、BLAS 单线程。远端原始记录核验为 ROG Python 3.14.4，单核 nice15，峰值 RSS 70,952 KiB。bootstrap 峰值 RSS 189,032 KiB。它们是明确记录的复现环境，不冒称作者完整硬件/软件锁定环境。

算子核验的具体误差：低秩闭式结果与稠密最优解 Frobenius 差 `6.27e-13`；正规方程残差 `2.53e-14`；广义特征路径最大误差 `2.94e-10`；保护子空间投影残差 `5.96e-15`；指定 RegMean 等价关系差 `2.25e-12`。四个程序一致性测试全部通过。这些都是合成矩阵合同检查，不能当成真实模型成功率。

原始记录核验任务 `1a29c0e1c90-d253-7d1e` 的第一次 status 读取遇 SSH deadline，随后只读取原任务身份，取得完整 durable exit 0 和相同结果；没有重派实验。最初下载任务 `1a29c0555f1-d253-7c6a` 同样保留完整唯一身份。

## 5. Table II：全部行与两种成功口径

每个 arm 的 600 个单元由 new 300、a 100、b1/b2/c/d 各 50 组成。new 是 100 个布局各 3 个噪声种子；a 是 25 个初始状态各 4 个噪声种子。旧任务列为 a、b1、b2、c 四个成功率等权平均，d 单列。两 seed 方法对两个固定模型取均值；四程序均值不等于四倍独立新任务覆盖。

标准成功是任务在 rollout 中达到目标。strict 从保存的首次成功积分状态恢复，固定机械臂并给出 10 步开爪、零平移/旋转动作，检查目标是否保持；接触信息只记录，不参与这一版本的成功判定。本轮验证这些作者保存的状态字节、strict 行关联和汇总算术，没有重启 MuJoCo 去再次验证目标真值。依据：固定 `wsp_eval/strict.py`。

单位为 %。

| 方法 / 发布表行 | 标准 new | 标准 old | 标准 d | strict new | strict old | strict d |
|---|---:|---:|---:|---:|---:|---:|
''' + table + r'''

四次 Agent 会话标准 new 的精确平均为 54.333333%。论文印为 54.4%，固定 `arm_map.json` 已明确注明原因是先对各会话取一位小数再平均，并标记 `matches_paper=false`。本轮独立重算得到同一差异；不是新发现的缺失记录或实验造假证据。

## 6. 配对不确定性与公平比较范围

我们直接调用固定官方 `EpisodeIndex`、`joint_bootstrap` 和 `summarize`，对每个任务按布局/初始状态 cluster 有放回重采样；同一次重采样对所有模型使用相同 cluster 次数，两种成功口径也使用相同确定性种子。new 的三个噪声 episode 留在同一布局 cluster，避免把它们当三个独立布局。原始计划、全部 600 对单元和模型身份均已核对。

下表是标准成功率相对相应 LoRA 起点的百分点差和描述性 95% 区间。S 是 seed1000，S2 是 seed2000；单 seed 编辑与四个 Agent 程序均比较 S，两 seed 方法比较 S/S2 均值。完整 14 行、两口径、95% 与 97.5% 区间在 `paired_bootstrap_once/RESULT.json`。

| 方法 | 固定比较起点 | new 差 [95% CI] | old 差 [95% CI] |
|---|---|---:|---:|
''' + "\n".join(ci_rows) + r'''

这些区间以已经发布的模型和六个任务为条件，未覆盖训练 seed、Agent 设计会话或任务抽样的不确定性，也没有作整张表的家族错误率校正。它们是在已阅读公开结果之后冻结的描述性复算，不声称事前注册的确认性实验。最佳会话这一名称来自作者发布；因此必须同时保留四会话均值，不能只展示最佳值。

还有一个实际复核到的边界：相对 base，其他 arm 有 441–478/600 个起始 observation hash 不同；对应的模型/布局 pose hash 和 render_offsamples 设置全部相同。官方实现本身说明 MSAA 渲染可非逐位复现。这些证据支持按同一计划配对，但不支持“所有模型输入像素逐位相同”的额外声明；本轮没有保存像素差规模，不能进一步判断这些差异是否造成方向性偏差。

![固定公开 Checkpoint 结果与条件配对区间](Hepta_ALTER_Released_Checkpoint_Comparison_20261221_0b80.svg)

## 7. 对 Hepta Neuron / Pocket4 / HIA 的具体含义

**适合移植的是有边界的解析编辑算子与验证协议。** 对冻结上游表示的线性头或低秩模块，可以用 development 激活构造修复矩和保护矩；Agent 输出模块定位、矩来源、变换公式、字节改动清单与预计作用。原生 HIA 执行确定性矩/参数运算，完整记录实际 F32/F64 改动，而不是把“LLM 生成了代码”当作权重已被正确修改。

**当前优先级是表示和闭环目标的一致性。** 本工作区先前已发现 Pocket4 的标量 scorer 被跨位置共享，不能按“七分类输出矩阵七行”直接编辑；Hepta Neuron 的 Continuation 近似拟合改善也曾伴随路径收益下降。相关原始结果见 [Pocket4 与全体研究进展](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/67841793654b2df9997670db54e58e4b2f6d3de7)、[196 维编辑与 PGD 对照](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ee71992b317f7af6de27b6fd554d91e5303804c3) 及[首次分支差异归因](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/928d13efaf144b373169080e5778ca9c830dfaa5)。ALTER 的层级二阶矩目标无法自动消除这两类语义错配。可操作顺序是先核 state/position/共享参数的实际计算图，再在 development 侧做有明确假设的局部干预；对 First-Passage/Reset、Call/Put、Belief 和 Continuation 分开保存轨迹级变化，最后用 NDU 的完整成本与风险门判断。

**保护集必须与选择集分开。** 已曝光的 305 Neuron 场景及 Pocket4 的已有验证标签不能再被包装成全新盲测。后续新增数据或 rollout 应在编辑规则冻结后取得；若数据角色、完整前向基线或计算资源尚未满足，就保留明确未闭合项。直接编辑与 BP 比较还需记录各自使用的目标信息、样本数、模型前向、LLM token、梯度更新、保护评估和选择次数，不能只比较“最后一次矩阵求逆”与“整个训练”。

**自动接受依赖实际闭环质量。** 原生参数事务需要父 Checkpoint/epoch/CAS、有效元素类型、编辑支持集、前后权重 hash、验证结果和失败时完整恢复。此次 ALTER 算子 PASS 没有替代这些系统要求，也没有给当前 Hepta Trader 权重发放上线许可。本轮未修改生产权重、交易服务、broker 或资金配置。

## 8. 尚未完成的原方法重建

公开发布具备代码、程序、LoRA 参数与评测记录，但原主实验的全部 130 模块输入矩没有直接随数据集发布；按官方说明重建会涉及大型基础模型、多个 LoRA 文件、激活采集与 GPU 前向。另一个训练对照的完整原驱动也未发布。因而此包没有把算子复现和记录复算升级表述为全部论文流程的独立重建。

下一项真正有价值的工作是在现有 Hepta development 样本上，先保存符合实际 scorer/位置语义的激活，再冻结与同样信息、同样保护集相比较的解析编辑和 BP 方案。应保留零改动完整前向、随机/打乱编辑、单模块、组合模块和失败回滚；以独立数据下的端到端效用为主指标，层级矩能量作为机制解释。

## 9. 包内复核入口

- `official_toy_once/RESULT.json` 与 outer receipts：官方算子和四项程序检查原始 stdout。
- `record_audit_result/RESULT.json`：25 arm 的每 tier 整数计数、strict 汇总、输入 SHA、GPU/渲染元数据。
- `record_audit_result/COMPACT_RECORDS.jsonl.gz`：全部 15,000 条结果投影，包括原 source_line、episode 身份、模型与状态 hash、两种成功判定。
- `paired_bootstrap_once/RESULT.json`：完整 14 行的条件配对区间，84 个独立点估计核对。
- `*_PROTOCOL_FROZEN.json`、执行回执与下载 manifest：唯一执行、资源、来源和角色约束。
- `upstream/`：固定 MIT 源码；`SOURCE_PINS_COMPLETE.json` 给出每文件字节与 Git blob / SHA256。
- `audit_released_records_once.py`、`bootstrap_records_once.py`、`run_official_toy_once.py`：本轮准确执行源码。输出目录采用 create-only；在本工作区重跑会拒绝，干净复现须使用新的隔离工作区并明确建立相同输入目录。

结果身份：原始记录复算 `d5840730b91395ce5dcb8f35a0172a2f7fece967832d01ac1ad32caf15d67b5d`；配对 bootstrap `fe6b6aa44f067003cdba0e7ea5718bc658adb93216f908b0daecab8998dee0d3`；结果投影 gzip `86bd7396506e6d22b3da6c6551b506a5fdb5d2505a52926d1246a9fdc10f5487`。这里的 hash 证明文件身份，不证明任务机制或未来收益。
'''
(OUT / "Hepta_ALTER_Replication_20261221_0b80_ZH.md").write_text(text)
tree = {r["path"]: r for r in json.loads((ROOT / "GIT_TREE.json").read_text())["tree"]}
pins = []
for path in sorted((ROOT / "upstream").rglob("*")):
    if not path.is_file():
        continue
    name = path.relative_to(ROOT / "upstream").as_posix()
    b = path.read_bytes(); item = tree[name]
    assert len(b) == item["size"] and hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest() == item["sha"]
    pins.append({"path": name, "bytes": len(b), "git_blob": item["sha"], "sha256": hashlib.sha256(b).hexdigest()})
(ROOT / "SOURCE_PINS_COMPLETE.json").write_text(json.dumps({"repository": "lzrbit/ALTER",
    "commit": "770e482888011db216801645a3971f4627831254", "files": pins}, indent=2) + "\n")
print(json.dumps({"report_bytes": len(text.encode()), "source_files": len(pins), "source_bytes": sum(x["bytes"] for x in pins)}))
