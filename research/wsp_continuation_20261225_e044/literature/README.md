# WSP 文献增量与公开工件核验

日期：2026-12-25（America/New_York）。已对照主线当前报告 主线既有研究报告，不将其已有的 LoopedWSP、ALTER、WeightCode、Diagnosis9 与 Pythia 实验再记为新增进展。

## 1. 最新资料对方法命名的约束

### LoopedWSP：将已知步骤写进权重，不是发现市场信号

[Looped Weight-Space Programming](https://arxiv.org/abs/2612.41432) 于 **2026-12-24** 首次提交 arXiv；[作者研究博客](https://mbzuai-oryx.github.io/LoopedWSP/index.html) 为 11 月 23 日，因此应区分早期博客和最新论文。其核心是先规定隐藏状态语义，再写一个可重复执行的算法步骤；依靠近确定查找和具有余量的离散状态复位避免循环误差积累。正文要求固定权重在 R、2R、4R 循环下输出一致。作者明确限定于已知算法，受表大小、精度和循环规则约束；多模块组合仍待研究。[论文方法与局限](https://arxiv.org/html/2612.41432v1)

对 Hepta 的推论：适合把已经证明的状态更新、合法动作、边界与 reset 编译成确定模块；不能把已知算法的构造成功外推为发现未知行情规律，或把“该写入架构的训练失败”外推为一般 BP 不可行。主线已有官方权重的 Colab 机制复现，后续应使用其已有结果，不追加同一迷宫演示凑数。

### CoreTab / CoreWSP：禁止闭式模型拟合，仍允许开发反馈

[Neural Engineering with Weight-Space Programming](https://arxiv.org/abs/2612.01168) 于 **2026-12-01** 首次提交，摘要称 CoreTab，正文和实验称 CoreWSP。它的合同明确禁止优化器、迭代拟合、闭式模型拟合、自动配置搜索、拟合/预训练估计器和记忆样本；允许 Agent 选取描述性统计，逐权重赋值。Agent 可看到开发标签及至多 20 轮交叉验证反馈，最终模型按预先固定规则锁定并只测试一次。其他外层 split 也被隔离，因为它们可能泄漏本 split 的测试行。论文同时报告构造成本与推理成本。[合同与评估协议](https://arxiv.org/html/2612.01168v1)

因此：

- LS159 的共享球乘子、Gram/RHS 谱求解属于**无优化梯度步骤的闭式统计拟合**；它不满足 CoreTab 的严格“禁止 fitting”合同。
- 使用标签算分桶正例率并据此逐权重赋值，可以属于 CoreTab 的工程范式，但仍使用了训练信息；不应叫零数据。
- 有开发 AUC 反馈的 20 轮编程属于有预算的适应过程；不应叫没有任何搜索或适应。
- CoreTab 从零构造表格分类器，不能替代对当前 Laya checkpoint 的修复证据。若迁移到交易任务，必须重新使用时序 purge/embargo，不能照搬普通随机 CV。

### WISP：可见传感状态的小策略，从零构造而非读透大模型

[WISP](https://arxiv.org/abs/2612.29333) 于 **2026-12-17** 首次提交；搜索索引的近期页面日期不是首次发表日。它让 Agent 在 rollout 间观察图像/传感日志并写小型神经策略，执行时策略以传感反馈运行。作者明确指出目前限于短时接触操控、控制器不接收视觉；目标物在执行中移动时可能失败，长序列和快速动作未解决。项目页目前显示代码尚未公开。[作者项目页](https://um-arm-lab.github.io/wisp/)

对 Hepta 的推论：明确状态/动作含义的小控制模块更适合直接构造。已有 Laya 的稠密表示、ACT 分类输出与 E6 的解析控制接口仍需独立桥接；WISP 不证明这种桥接已存在。

### REA、ReAgent 与 REAgent 名称不能混用

| 名称 | 已核验对象 | 对当前工作的意义 |
|---|---|---|
| REA | [morluto/rea — Reverse Engineer Anything](https://github.com/morluto/rea) | 软件逆向分析的证据、观察、假设和操作流程；不是通用权重编辑算法 |
| ReAgent | [Closed-Loop Self-Healing for Open-Weight Tool-Calling Agents](https://arxiv.org/abs/2612.02795)，2026-12-01 | 规则分类器定位错误、teacher 提供经验证修正、QLoRA 重训、预注册门禁决定是否部署。可借鉴验收和拒绝失败候选，但不属于无梯度直接编辑 |
| “REAgent” | 若 Hepta 内部以此指特定组件，应依仓库引用定位 | 不能仅凭缩写认定为上述任一论文或项目 |

ReAgent 中“幻觉减少但任务成功未提高”的候选被拒绝，说明验收必须针对目标任务。对应 Hepta：局部 Q loss、动作分类准确率或模块数值正确率不能代替成本后 NDU 质量门。

## 2. 本工作线新增的可核验结果

### Sparks 官方实验 4：独立重建公开编辑工件

取得作者 [RikiyaT/lm_understand-logs](https://github.com/RikiyaT/lm_understand-logs/tree/main/exp4_fix_car) 的原始 PPO、发布的编辑 actor、原 prompt、51 条编辑及结果 JSON。以自编的受限 AST 解释器重建原 prompt 展示的舍入权重，再执行编辑；没有使用任意 `exec`。

- 14 张 actor tensor 与官方发布值全部逐数值一致；发布前新增的字节检查发现 3,145 个正负零符号不同，不能称逐位一致。原 prompt 未保留这些符号信息。
- 相对 prompt 展示的舍入 actor，修改 6,073 / 171,664 个数值坐标，比例 3.5377248579%；不是对原始未舍入 PPO 的完整改动计数。
- 全局相对 Frobenius 改变量 **25.6560791806**。
- 结果在 `sparks/sparks_car_reconstruction_result.json`；全部下载工件的 Git blob 标识已逐字核对。
- 作者报告的 1,024 回合物理成功没有在这里重跑；范围明确为编辑工件重建。

最初用 `np.array_equal` 的结果曾被误标为 bit-exact，发布前已纠正。现在结果分别记录 numeric equality=true、byte identity=false、signed-zero mismatches=3145；不从官方编辑输出倒灌零符号来制造字节一致。所有下载工件本身的 Git blob 身份验证与这个重建差异是两个不同检查。

这一新检查为 Hepta 提供具体依据：少量参数修改可以有很大的范数改变，必须同时记录支持集、扰动范数、行为保留与风险目标，不能把“稀疏”直接当成“影响小”。

### 复用项：ALTER 数学核验

在得知主线已有复现前，本工作线也执行了官方小矩阵示例；现将它标为重复独立核验，不算新方法进展。代码与 MIT 许可证保存在 `alter_corroboration/`，文件与官方 blob 对齐。

全 dense 最优解与低秩解差 6.27e-13；最优性残差 2.53e-14；rank=4 且 B 不变；广义特征路径与直接求解最大误差 2.94e-10；保护响应单调性、零空间响应、RegMean 等价均通过。日志 `alter_corroboration/run.txt`。这是数学组件，不是 Hepta 或机器人收益。

## 3. 额外方法辨析

- [ALTER](https://arxiv.org/abs/2612.16706) 先用 LoRA 梯度训练新任务，再编辑更新保旧任务。其 `A'=A C_new(C_new+s C_guard+mu I)^(-1)` 只对指定二次代理最优，不对 NDU 直接最优。作者披露 ss0 的 s=0.3 曾在留出强度扫描后选取；Hepta 必须在独立测试前锁定强度。[官方代码](https://github.com/lzrbit/ALTER)
- [WeightCode](https://arxiv.org/abs/2611.25476) 的可复用对象是“根据当前网络重新测量并构造修改的程序”，不是固定数值差分。其 [官方仓](https://github.com/Gen-Verse/Weight-Intelligence) 明确标记 bundled ridge-head 为示例而非论文程序，toy 为植入故障工作流演示。
- [ROME](https://github.com/kmeng01/rome/blob/main/rome/compute_v.py) 的官方目标隐向量构造含 Adam 与 backward；不能把整个方法归为严格零梯度。闭式最终写入与无梯度全过程不同。
- [WEBench](https://arxiv.org/abs/2611.37841) 与 [权重阅读审计](https://arxiv.org/abs/2611.08070) 支持加入功能保持神经元置换、盲标签置换与真实数据留出。张量范数或熟悉的名称只产生假设，不构成因果定位。

## 4. 与当前真实模型合同的关系

当前主报告明确区分 Laya、E6 和新增 159 参数动作头。不能将 ACT/ESCALATE 标签解释为金融 Call/Put，也不能假定六个 adapter tensor 含独立 First-Passage/Reset 控制。公开方法应分配到已经绑定的接口：

| 模块 | 可迁移思路 | 合格结果必须包括 |
|---|---|---|
| 状态表示 | 已知标准化的精确仿射换基、通道置换；保留统计 | 真实输入语义、时间因果性、固定 checkpoint 的前向检查 |
| First-Passage/Reset | 已知边界/复位规则编译与显式状态传递 | 触界、重复 reset、终止 mask、数值极限和真实执行顺序 |
| Call/Put | 按正式契约成对通道干预 | 标签语义与合法动作绑定，不能凭名称施加金融恒等式 |
| Belief | 概率校准与更新一致性 | simplex、条件校准、盲置换及新世界质量 |
| Continuation Q | 固定 encoder 上的受约束读出求解 | 表达能力、半径、terminal decoder 可控性、实际动作排序 |
| NDU | 候选在完整原目标上接受/拒绝 | 成本、风险、调用预算、完整 PMF 与独立 world 配对评估 |

