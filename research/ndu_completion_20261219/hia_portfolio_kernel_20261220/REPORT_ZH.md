# HIA 四动作预算选择核：实际编译、原生验证与有缺口的评估回收

## 1. 已完成什么，尚缺什么

本次已通过正式 HIA 工具完成独立 context 下的 source → canonical Core → 原生 ELF 共享库发射，取得 Core admission、同实现编码重发检查、独立 Core/x86/ELF 模型验证与已终态完成的功能评估回执。实际 `.o` 和共享库字节、Core、独立验证原件和评估回执已完整收回并与远端 SHA-256 匹配。没有调用 adopt，没有修改既有 slot，也没有执行云训练。[原件身份](publication/PUBLICATION_MANIFEST.json)和[结构化操作记录](publication/operations.derived.json)分别保留内容身份与调用经过。

**逐案例测量文件仍有一个明确缺口。** 原评估回执声明 `planned_workload_complete=true`、`report_complete=true`、`termination_confirmed=true`，但大型 measurements artifact 只收回按读取顺序保留的前七页，合计 458,752 bytes。每页绑定同一 artifact；部分输入 cursor 的原始参数文件未独立保留，因此不额外宣称全部输入分页链已逐项核验。第八页读取任务被受理后，原任务目录查询返回 FileNotFoundError；对同一请求再次观察得到 `HIA_OPERATION_UNKNOWN`，要求观察原任务并禁止分配替代任务。因此本发布不把该前缀叫作完整 measurements，也不声称已经逐项独立读回远端全部 376 行。[评估回执原件](originals/evaluation_receipt.json)与[读取缺口记录](publication/measurements_readback_status.derived.json)是不同证据，不能互相替代。

源码、工作负载与输入清单的 GitHub 提交是 `5d3443913e617a5de6616fc377854a217db4339b`。它发生在本地冻结和证明／评估启动之后；本次不称其为执行前外部登记。读取缺口出现后未改变 cursor、request key 或页大小来新建替代任务，也未重做原评估。

## 2. 与 output portfolio 的实际接口

核只有一个函数：

```text
choose(budget: u32, allowed: u8,
       p0: u64, p1: u64, p2: u64, p3: u64) -> u32
```

每个 `p_i` 的高 32 位存放非负 Q16.16 动作价值原始整数，低 32 位存放执行前已知的费用或预先成立的保守费用上界。`allowed` 的低四位来自调用者的公开可行性条件，高四位忽略。核从允许且费用不超过 budget 的动作中选最大价值；并列时选较小编号；全不可行时返回 `4`。返回 `4` 是无可行动作标记，不自动授权停止或输出。

已验证的数值范围为价值原始整数 `0..2^32−1`、费用和预算 `0..2^32−1`、打包字 `0..2^64−1`。实际价值是原始整数除以 `2^16`。本接口没有实现有号 NDU 到非负价值的变换；调用者若使用共同偏移，须另行证明其范围、单调性与量化误差。负价值、未观测随机费用和未保留的全局状态不在该核的已验证接口内。

打包的 u64 不能先经过 JavaScript Number：超过 `2^53` 后可能丢失整数精度。本次工作负载由 Python 任意精度整数序列化为 UTF-8 JSON 文本，作为完整字符串送入 artifact；候选程序常量同样是原始源文本。原件回收使用 UTF-8 文本或 base64 字节；数值解析只在 Python 中进行。[冻结协议](PLAN.json)、[案例来源](CASE_PROVENANCE.json)和[源码](source.hia)可直接检查这些边界。

与动态 Bellman 控制连接时，调用者须先提供同一公共状态、同一时钟和预算下的 continuation action values、预算可行 mask，以及可靠的费用上界。该核完成最后一步有限动作选择；它没有学习 encoder、联合生成核、NDU critic 或多模态语义评分。

## 3. 人可核对的功能推导

设高位部分为 `high_i = p_i & 0xffffffff00000000`，低位费用为截断到 u32 的 `cost_i`。源码给合法动作设置

\[
\mathrm{rank}_i=\mathrm{high}_i\;\mathrm{OR}\;(4-i),
\]

非法动作的 rank 为零；随后作 unsigned 最大值选择。已配置的独立原生验证 profile 不含 shift opcode，因此源码使用掩码与 cast 完成位域操作；共 52 个操作、一个 block、一个函数。

四点足以核对其选择规则：

1. `high_i` 的低 32 位全为零，`4-i` 只取 1..4；按位 OR 不进位，也不改变价值高位。
2. 价值原始整数相差至少一单位时，rank 相差至少 `2^32−3 > 0`；低位优先级不能反转真实价值次序。
3. 价值相同时，较小编号的 `4-i` 更大；合法零价值的 rank 至少为 1，严格大于非法 sentinel 0。
4. 最大 rank 的低 32 位只可能是 0..4。返回 `4−priority` 得到选中编号或全不可行标记 4；这里不会发生实际整数下溢。

`cost == budget` 被允许，所有比较均为 unsigned。这份逻辑推导说明规格与源算法的关系；它本身不代替编译器或机器执行证据。

## 4. 各层证据覆盖的范围

| 层次 | 实际结果 | 范围与限制 |
|---|---|---|
| 源逻辑审阅 | rank 选择规则和边界成立 | 依赖上节的明确输入表示 |
| Core admission | 已通过 | canonical Core 合法性，不是任意源程序功能正确性的总定理 |
| `encoding_check` | `proved` | 使用同一实现重发，可能保留共同实现缺陷 |
| `lowering_refinement` | `proved` | 独立 Python Core/x86/ELF 模型对指定最终 ELF 的全部输入验证，受列明假设约束 |
| 远端 376 案例评估 | 原回执终态完成，outcome `unchanged` | 完整逐行 measurements 尚未读回；不能据此构造缺失行 |
| 独立 17 状态 Bellman 接口检查 | 已另行发布并保留结果 | 有限合成动态问题；不是自然媒体或模型性能结论 |

独立验证的精确原件在 [native_refinement_evidence.json](originals/native_refinement_evidence.json)。它没有调用 producer re-emission 作为核心验证方法。记录的 Z3 版本为 4.15.4；模型包括 1 条 Core 终止路径、41 条机器终止路径、297 条解码指令和 2,418 个符号机器步，最大观察栈占用为 664 bytes。五项求解义务分别检查调用者假设非空、内存访问边界、SysV 栈与寄存器保持、模型终止以及返回／终止／调用者字节一致性；记录全部达到预期结果。

这些结论要求调用者遵守 SysV AMD64、提供不回绕的有效栈及向下 16 KiB 可用空间，要求 loader 装载被检查的 ELF 字节、按已声明语义绑定非返回的 libc abort，并信任已标识的 Python Core/x86/ELF 模型、canonical verifier 与 Z3 实现。它不是完整硬件 ISA 精化证明，也不证明 Python checker 自身可靠、整个 HIA 语言可靠、并发／信号／硬件故障／时间行为或侧信道性质。验证回执本身不授权执行或采用；本任务的执行授权来自用户任务和独立 context 工作范围。

## 5. 功能案例与同一产物比较

[冻结工作负载](workload.json)包含 376 个案例：256 个二值价值与允许 mask 组合、48 个预算边界、8 个特殊整数边界和 64 个固定种子宽整数案例。包含全 u64 max、u32 预算边界、免费零价值、全不可行、高 mask 位、量化并列以及一单位价值差。warmup 为 0、repetitions 为 1。

baseline 和 candidate 是同一份共享库，SHA-256 均为 `31229fdb90d170d9e0cd7089d5d2d3287dd2530f4c1732bfcf297692ca6c9206`。因此 `unchanged` 是该功能验证配置的正常结果；不存在独立性能基线，不能据此报告加速或优化收益。`net_optimization_benefit_proved=false` 保留在原件中。

根代理在旧工作树曾另外报告对同一共享库的 376 案例独立读回全部相符；但其两个本地原始文件随后随临时工作树丢失，本代理没有保留其 exact bytes。本发布明确记录这一损失，不重建文件并冒充原运行原件，也不把该报告当作可下载的独立检查产物。

仍有完整保留的独立连接证据：另一个 [Bellman → HIA 接口研究](../hia_portfolio_bridge_20261220/)在执行前发布了源码和协议，实际检查 17 个可达状态，所选完整策略指数矩为 `5065/8192`，等于 28 个完整计划的枚举最小值。那里所有参考量恰好可用 Q16 精确表示，最大量化误差为 0；它没有新增非零舍入误差的实验验证。[接口结果原件](../hia_portfolio_bridge_20261220/bridge_results.json)与本目录 376 案例工作负载互相独立。

## 6. 成本、失败与遗漏

完整成本原件已收回：400,981 bytes，SHA-256 `bc712bbadd3c4755a3f9268f4bbdd4c3fb8c9b305c520c11d9d017b2c9ff8c0e`。其中 1,803 条 `context=null` 的历史记录无法归属于本研究，公开派生记录将它们排除，仅保留本 context 的四条记录和原报告阶段汇总。[过滤后的成本记录](publication/context_costs.filtered.derived.json)给出确定过滤式、原始身份及纳入／排除数量；未公开历史明细留在私有原件中。

| 可明确归属的阶段 | 记录时间 | 如何理解 |
|---|---:|---|
| candidate、Core verify、emit、native verify 四条上下文记录 | 22.392406808 s | 评估前的工具执行合计 |
| evaluation through report | 7.350094056 s | 该评估阶段的整体记录 |
| native child | 0.259438977 s | 包含在评估内，不再加到整体时间上 |
| 独立模型验证 | 21.267822599 s | 包含在 native verify 内，不是新增阶段 |
| 外部 discovery、模型 token、模型 wall time | 未知 | 保持 null，不能当作 0 |

三次 schema 拒绝保留在[操作派生记录](publication/operations.derived.json)：第一次 Core verify 缺少 canonical lowering subject 的 backend profile；第一次 native verify 及随后的 encoding-only 修复使用了错误 native subject 字段。随后按正式 contract 修正请求，候选源码和 376 案例均未改变。拒绝请求的独立服务时间不可知，不能并入已有四条记录假装完整成本。

远端读取还发生过 SSH 超时、连接关闭和分页观察失败；[保留下来的失败观察](publication/retained_failures.derived.json)公开了可恢复的记录，并明确其中可能有重叠观察，不能把 occurrence 数当作独立尝试数。一部分仅保存在旧临时盘上的输送层记录已经丢失；`all_original_transport_observations_recovered=false`。原成本记录的 `external_costs_complete=false` 和 `full_search_cost_complete=false` 均未改变。

## 7. 原件、脱敏派生物与恢复规则

本目录公开六项 byte-identical server artifacts：Core、context、evaluation receipt、独立验证 evidence、`.o` 与原生共享库。它们逐一以 SHA-256 核对。build receipt 原件含账号目录，因此公开的是明确标注的[脱敏派生文本](publication/build_receipt.sanitized.derived.json)，同时给出原 byte count、原 SHA-256、替换规则和派生文本 SHA-256；不把脱敏内容标成原件。

[prepare_publication.py](prepare_publication.py)只做保留数据的完整性核验、过滤、脱敏和报告打包。它不加载原生库，不调用 compiler／solver，不联网，也不产生任何新模型或实验结果。它需要私有 retained session-store 与原件输入，公开仓库仅凭派生物不能反向恢复被隐去的个人路径或无关历史。完整公开文件身份见 [PUBLICATION_MANIFEST.json](publication/PUBLICATION_MANIFEST.json)。

该结果支持 HIA 作为一个有明确整数、预算和动作契约的有限控制核。encoder 状态是否充分、学得联合生成核是否接近真实过程、全局 NDU critic 误差、硬预算与停止契约，以及真正的多模态训练改进，仍需对应模型与实验验证；本研究没有把这些问题缩减成四个整数比较。
