# 原 48 个开发世界的终端共同偏移诊断：独立静态审查

本审查只读取源文本、冻结协议及已有环境元数据，并复核文件摘要；没有导入实验模块、读取模型参数、重建世界、调用 Actor、运行拟合或计算新质量结果。审查对象为 `terminal_offset_v7`，初读协议 SHA256 为 `129cd3a0576e9cc48a7beceb28bf2ff60347cb21aae81edfdac98aeb71236cf2`。17 个源文件的字节数和 SHA256 与该协议逐一相同。

## 结论

**数学和信息流静审通过，适用范围为已暴露的 32 个 TRAIN 与 16 个 selection 世界的机制诊断。** 这不是新的留出检验、参数拟合、模型能力提升证明或生产接入。执行是否成功、是否达到原动作与精确 PMF 的跨环境桥接、程序是否改变正占用动作或开发集 J，必须等待一次实际运行的回执。

初读发现的三个记录边界均已在首次执行前修订并重新核对：文稿已更新执行器和 pins 状态；worker/汇总记录写收据时自己的 Linux 峰值 RSS，协调器记录回收子进程后的累计最大 RSS，明确不冒称单阶段独立峰值；16 MiB 明确为完成结果的验收门，不是操作系统对整个目录的绝对配额。最终审查绑定协议 30,079 字节，SHA256 `8dfc2f101e180eb71d4dd74ba598621f6183ded5576f6e1d010cfb82dde7cd9f`，17 源 pin 再次全部一致。`diagnostic_world.py` 与 `terminal_offset_program.py` 的科学计算源码未改。

最终版本另固定 Python 整数十进制转换上限为默认 4,300 位，并在子进程校验，未为得到结果放宽上限。旧文件中观察到最大分子／分母 720 位只是已有字符串的事实，不是新 PMF 或占用计算的长度上界；超限仍按失败合同停止。本审查未重跑该长度检查或增加任何计算资格。

## 输入和跨环境桥接

冻结输入是原 v6 的 8 个指定文件，没有新 seed 或 sampler。`worlds.graph` 重建完整的既有 public 图；不调用 `sample`、`prepare`、`encode`。原 `NumpyPolicy.predict` 对每个 physical state 调用一次，包括原始 `represent`，没有用手写 head 计算冒充原 Actor，也没有安装跨状态表示缓存。`OwnTableLaw` 读取原部署表；图构建的代价仍计入子进程成本。

每世界先比较增强状态数，再比较原策略全部增强动作的字节数/SHA，随后将本地精确 payoff PMF 和 inclusive calls 与原保存 PMF 逐项比较。两道桥接均通过之后才调用三个 offset 程序。任一不一致产生失败并停止，不能选择性删掉世界或把不一致解释成新的正确基线。

这些桥接约束很强，但未保存的原 ROG 逐状态 p/q 不是其中一部分。相同动作和基线 PMF 不证明所有反事实分支的浮点分数、图边概率或完整网络逐位一致。本次保存的 p/q、图身份属于当前本地环境；文稿已明确这个边界。

## 程序、费用与调用

三项 program eta 固定为 0、1 和原 TRAIN pooled eta，两组世界使用同一菜单，四个策略（E6 加三程序）均保留，不宣布 eta 赢家。程序只使用当前 physical state 的 F64 charges、原 Actor 的 Belief 与六个分数。它没有读取增强图的 exact accumulated fee 作为新输入，也不使用真实 law posterior 替换网络 Belief。

`terminal_offset_program.apply` 验证原 decoder，保持 STOP、三个 continuation 和原 Belief 的词值，并用精确 Fraction 合成后一次舍入得到两个新终端分数。零偏移要求所有六词一致；Call/Put 内部 first-argmax 次序有显式检查。该结构程序不属于原 147/4324 参数写回，不保证路径调用单调，也不声称完整 NDU 最优。

增强费用用于精确评价，physical charges 用于实际程序，两者差异单列审计。STOP 的结构排除、terminal-only 参照、正占用动作变化均分开统计；未访问状态变化不能当成根收益。Belief 的 Brier/后验误差参照来自同一 learned law，只能解释此有限模型域。

## 支持函数和全局 CVaR

令 `F_eta(pi)=E[u_eta(R)]−0.01 E[N]−0.25 eta`。`baseline_values` 在完整费用增强 DAG 上以原策略继续，包含每次动作（含终端）的调用费。因此对候选自身占用 d_pi，代码逐 Fraction 验证：

\[
F_\eta(\pi)-F_\eta(\pi_0)
=\sum_s d_\pi(s) A_{\pi_0,\eta}(s,\pi(s)).
\]

这里不是 teacher 最优 Q，也没有使用原策略占用替代新候选占用。负优势的全状态数量和候选可达数量分别保留，净支持增益允许正负贡献相抵。

每个分片只保存完整 PMF 和固定 eta 支持项；聚合器对完整的 32／16 世界分别等权混合，然后求该混合分布的 CVaR 与最优 eta。没有平均 per-world CVaR，也没有把八世界分片各自的 eta 当作全局阈值。

记 `g0=J(pi0)−F_eta(pi0)`、`g1=J(pi)−F_eta(pi)`，均非负。聚合器检查

\[
\Delta J=\Delta F_\eta-g_0+g_1.
\]

故 `Delta F_eta−g0` 是相同有限混合分布下的有效改进下界。旧 baseline eta、新程序 eta、用于 CVaR 的最优 eta 三种角色没有混淆；不同 eta 下 baseline slack 没有被漏掉。各程序的 J 都来自其完整 PMF，而不是支持函数的替代。

## 执行绑定和失败语义

每阶段复核完整 source pins、协议 authority、输入字节和实际 Python/NumPy/SciPy/threadpoolctl/BLAS pools；保持原 venv 入口，设置单核与一线程。每 worker 的 45/46 CPU 秒、60 秒计时器、1 GiB 地址空间、4 MiB 单文件上限由外层设置，额外 65 秒等待负责进程组兜底；协调器有 600 秒截止与自身 CPU 限额。没有重试或另换环境的回退路径。

六片的原 Actor 调用保守上限合计 25,965；成功汇总必须恰有 24,760 次原 Actor 调用与 48 次旧图重建。offset 计算复用一次原预测，没有新增网络前向。此计数不可改称 0 世界工作或 0 总计算。

完整原分数词和动作/图身份、所有 PMF 保留；最多 20 条 witness 只影响展示，不影响统计。异常可能发生于模型加载、限额或最终写出之前，这时不能保证内部失败 JSON 已生成，外层 exit/stdout/stderr 和阶段回执仍是失败证据。不得把不完整目录宣布为完成结果。完成输出门与失败后保留的诊断文件应按实际字节单列。

## 审查限制

本审查没有执行新的纯数学资格或实验，也没有验证本地机器一定能够在预算内完成所有 Fraction 算术。没有对不可见的外部依赖、原 ROG 未留存的 q/p 或模型真实环境质量作推断。输入、程序或 runtime 的任何修订均需新的 pin 回执，不能沿用本审查初读摘要冒充逐字相同。
