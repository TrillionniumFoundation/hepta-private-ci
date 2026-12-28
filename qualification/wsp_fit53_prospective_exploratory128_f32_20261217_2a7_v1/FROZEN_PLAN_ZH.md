# Fit53 新 128 世界：固定完整 F32 候选的前瞻探索方案

日期：2026-12-17（America/New_York）。本文与 `PROTOCOL_FROZEN.json`、全部源码、模型摘要、输入清单和实际数值环境一起，在第一次获取随机字节之前发布。此刻真实新世界、原 Actor 前向及新熵调用均为零。

## 研究问题与统计边界

前次 Fresh128 已完整执行其四个主检验，每项 alpha=1/128，声明的 family 总预算为 1/32，四项均未通过。该协议没有给下一批实验预留预算，也没有证据能证明更大研究 family 尚有可用余额。因此本次 **新增 alpha=0**，只作事前固定的前瞻探索性比较，不计算置信区间、显著性检验或覆盖声明，不授予部署资格。不能把均值为正、无观测损害或机制臂按构造保值改称新的统计通过。

这不是重用旧 Fresh128。固定排除集为最初 3,440 个已曝光 physical signatures，加前次已曝光 Fresh128 的 128 个，合计 3,568 个互异签名。未知外部历史不在本地证据覆盖范围内。前次失败结果、暴露账本和完整来源 SHA 都保留。

## 冻结候选与公平比较范围

| 实际 checkpoint 臂 | 参数来源 | 预先明确的边界 |
|---|---|---|
| parent | 既有完整 parent_F32 文件 | 原模型完整四张量量化后的固定基线 |
| reference_f32 | 既有 improved reference_F32 文件 | 先前设计集有 3 个动作量化变化，不能声称等同 FP64 reference |
| v2_f32 | 既有最小范数 v2_F32 文件 | 保留其已知单根量化损失，不替换旧负结果 |
| robust_f32 | 实际 F32 hidden、unsafe 余量 2^-14 编译后仅舍入一次的候选 | 已在 design33 完整保住 FP64 reference；本次观察其外推 |
| raw_autograd_f32 | 冻结 2,048 步 Torch autograd 原始 FP64 终点，完整四张量仅做一次 F32 转换 | 原始终点价值门通过、范数门失败；无最佳步选择；量化后结果尚未知 |

每个文件含 network.w1、b1、w2、b2 全部 4,324 个 F32 词。Actor 每臂读取四个完整张量并转为 FP64，执行原始预测代码。这里是 **F32 存储、原 FP64 算术**。所有非 network 物理 core、confusion、schema、接口和任务字段都与 parent 模板相同。

BP 在原 design33 的门禁失败只因 head 距 parent 的范数 0.1959418435 超过 reference 的 0.1059177985；实际原 Actor 的 fixed-witness、逐状态安全、完整 reference 保值、参数区域均通过。设计门回退到 reference 的文件与 raw BP 不是同一候选。本次保留 raw，另公开 `gated_f32_alias=reference_f32`，可直接引用该同字节臂的结果，不额外重复前向，也不把 F64 门禁判定冒充对量化后 BP 的资格。

BP 和连续 QCQP 面向同一个固定 design reference 保值及最小 head 距离问题，但 BP 用原非线性 sigmoid score 约束，QCQP 使用保守内近似；F32 robust 另外采用实际量化 hidden 与更大余量。训练预算、可行域内近似和存储变换均不同。本次比较质量和代价，不能单凭赢家把原因归为“梯度”或“无梯度”。没有全模型训练对照或通用 GPT 理解任意权重的结论。

## 一个已知 law 的机制臂

第六个报告臂 `robust_duallaw_gate` 复用 robust_f32 的动作提案与 parent 的动作，用本世界两套 **完整已知** law 和 parent 的全部精确状态价值计算

\[
A^P_\ell(s,a)=Q^P_\ell(s,a)-V^P_\ell(s),\quad
Q^P_\ell(s,a)=\sum_{s'}P_\ell(s'|s,a)[V^P_\ell(s')-c(s,a,s')].
\]

终止动作直接使用该 law 的终端收益。仅当两套 law 都有 $A^P_\ell(s,a)\ge0$ 时保留提案，否则使用 parent 原动作。门槛固定为零，不能根据新观测调阈值。未改变动作不需重复优势计算。

在终止状态，此规则直接给出价值不降。倒推时，假设所有后继满足 $V^G_\ell\ge V^P_\ell$，转移概率非负、同一费用固定，则 $Q^G_\ell(s,a)\ge Q^P_\ell(s,a)\ge V^P_\ell(s)$；回退 parent 时也由其 Bellman 等式成立。有限时域逐层归纳得两 law 的全部状态都保值。实现会再次独立完整 DP 验证该结论。

这个机制臂不修改 checkpoint、不增加 Actor，不是未知市场的可部署保证。它使用父策略完整价值表和完整 law，真实运行时如何获得可信模型、误差界和状态值仍是另一问题。其 belief 预测保持原 robust Actor；均匀状态 Brier/logloss 直接注明复用，不能冒充门控校准改进。

## 新世界采样

严格复用已 pin 的原 `run_kaggle_holdout.py` 单提案 AST、六次原 choice 及原 validator；不运行旧批量去重逻辑。一次 `os.urandom(131072)` 提供两域各 4,096 个互不重叠的 128-bit seed 槽。先 fsync entropy intent，再取唯一 tape，再保存 tape/SHA；SHA 证明身份，不证明随机源独立均匀。

依次 IID、OOD，每域取首 64 个不在固定 3,568 排除集内的提案。新接收签名不加入 rejection，重复新世界仍保留并报告，以免事后改变声明的条件分布。若任一域 tape 耗尽就整体失败，不补熵、不扩大样本、不更换世界。所有 128 个公开世界及新曝光清单在任何 Actor 评价前保存。

## 全状态评价与预声明指标

沿用原完整 legal-state 枚举、T=6、带 charges 的状态身份；每个世界构造一份 learned/stored law 和一份 independent law，所有臂共享。原合法 mask 与首个最大值 argmax 保持不变。每个原 Actor 前向保存 q、belief、logit、mass、bank；公共 mass/bank 只有在全部臂逐词相等后才合并存储。

每个原始二进制64概率转为精确有理数并按整行质量归一化，保留原 fee/reward 的二进制64词，完成全部状态的精确倒推。保存公开任务、完整状态、legal masks、raw law、全部预测、动作以及完整 Fraction 值。状态值采用无损有理数 intern 表与索引数组，写出后逐值解码核对。

每域每 law 报告五 checkpoint 及机制臂相对 parent 的根收益均值、描述性标准误、负/零/正根数、负/正状态数、出现任一状态损害的世界数、动作变化、均匀状态期望 Brier/logloss。标准误没有置信或显著性含义；logloss 不裁剪，真正无限的情况显式保留。

另固定四个逐状态与根值比较：robust−reference、robust−旧 v2、robust−raw BP、gate−robust。所有比较均完整报告，不按新结果增加、移除或选取候选。BP design-gated 别名直接等于 reference_f32。每世界先等权于该域汇总，状态校准先在世界内均匀平均再按世界等权；不能把所有状态当独立样本。

## 资源、不可重试和保全

本轮已优先尝试 HeptaRuntime cloud：独立官方复现成功在 Colab 执行，但这里完整私有 physics/truth 超出已验证 source transport 容量，按既定本地 CPU fallback 单次执行，不宣称这批世界在 Colab 运行。`/var/tmp` 解析后仍是 `/tmp`，并非新增容量。固定根目录取 resolve 后的 `/tmp/hepta-fresh-next-design-2a7-v1`。

实际 NumPy2.3.5、SciPy1.17.0、Python版本、映射中的 BLAS/libm/libc 二进制 SHA 和 CPU profile 在新熵前冻结并运行时逐项比较；六个线程环境变量和实际 BLAS 均为 1。主动检查 Linux x86_64 FE_TONEAREST，不能只看编译期 `float_info.rounds`。

预算为总状态≤100,000、每世界≤25,000、五 checkpoint 共≤500,000 Actor、六策略双 law 共≤1,536 完整 DP/1,200,000 状态更新、门控≤200,000 优势检查。科学 cooperative wall≤480秒，独立拥有的 supervisor 外部 hard wall≤600秒；峰值 RSS≤1GiB，开始可用空间≥512MiB，始终保留≥64MiB，所有 world archives≤128MiB、单世界≤30MiB。计算不等待填时、不训练、不再求解，不以运行时长冒充持续研究。

create-only launch intent、scientific claim、固定输出目录拒绝同副本重入。跨机器复制仍需原 owner/idempotency 对账，不能把本地文件当全局 exactly-once。任何不完整、profile漂移、非有限数、图/界限或资源问题都中止，保存 tape、已生成世界、已完成 archive 及可捕获的当前半成品，不跳过不利世界、不自动重跑。第一次准备排除文件曾因共享 tmp 满而失败，发生在冻结与任何新熵之前；空部分文件及 ENOSPC 记录保留。

13项 data-free 资格覆盖序列化、无损大分数存储、只作描述统计、固定排除/新重复保留、tape耗尽、双 law gate 的反例与全状态倒推、原生产 Actor 初始化失败时的半成品归属，以及源码全局名称。只使用人工合成控制流与小 DAG；真实 Actor、原世界提案和新熵均未执行。
