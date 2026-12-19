# HIA 查询前预算核：正确性、原生证明与作用边界

这个新增核解决一个具体成本漏洞：先支付 critic，再发现所有 refinement 都不可行，只能 STOP。它只判断预算可行性，不预测动作价值；原神经执行源和已冻结实验均未因此改写。

## 1. 合同与全输入代数证明

入口为 `can_refine_after_query(remaining, reserved_emit, query_cost, min_action_cost) -> u64`，四个输入均为 u64。其合同是返回 1 当且仅当下面的不等式按无界非负整数成立：

\[
\mathrm{reserved\_emit}+\mathrm{query\_cost}+\mathrm{min\_action\_cost}
\le \mathrm{remaining}.
\]

源码见 [query_guard.hiaasm](query_guard.hiaasm)，独立可读参考与 512 个冻结样例见 [query_guard_reference.py](query_guard_reference.py)、[query_guard_workload.json](query_guard_workload.json)。

令输入为 r,e,q,a。程序先计算 `r>=e`，并使用模 2^64 减法产生 u=r-e；再检查 `u>=q`，产生 v=u-q；最后合取三个条件 `r>=e && u>=q && v>=a`。证明分三种情况：

1. 若 r<e，则非负总成本必大于 r。首条件为假，后续回绕值不会改变最终返回 0。
2. 若 r>=e 但 r-e<q，则第二条件为假；首个差没有回绕，成本 e+q 已超过 r，仍正确返回 0。
3. 若前两条件均真，则两次减法都没有回绕，v=r-e-q。第三个条件等价于 e+q+a<=r。

因此对所有四元 u64 输入，Core 表达式符合无界整数成本合同；不需要先做可能溢出的三项加法。这个短证针对函数语义，与有限样例测试及机器码验证是不同证据层。

调用方必须保证 min_action_cost 来自非空且满足其他限制的动作集合，或自行处理空集；不能用 UINT64_MAX 假装空集。深度上限、状态限制等仍由调用方执行。返回 0 也可能表示连最终输出保留额都不足，因此它本身不授权 emit；返回 1 只表示仍有动作付得起，不表示值得查询或值得执行该动作。

## 2. 已执行的原生验证

实际 shared ELF 为 13,728 bytes，SHA-256：

`1a704ead2ee6d3a8db7689377301f58be96e78a37fa65c0a0014ea4024a41e37`

保留 Core 的 canonical SHA 为 `0d63a28360b19a85bb683def65d053d35def59dc33319b4aa7149785ae4d1e8e`；object SHA 为 `c4fef6b00b80775db7233ea3712654b626445164d963bec2be49ab6cf3e3bbd2`。直接机器码 backend 生成 object，再使用系统 linker；未使用 LLVM codegen、外部 assembler 或 C/Rust 代码生成。工具链不是 HIA 自举。

原生 verification 分开记录两种检查：

- `encoding_check` 由相同实现重新生成并比对字节。它独立不足以排除共同实现错误。
- `lowering_refinement` 使用独立 Core/x86/ELF 模型检查已保留的最终 ELF，结果为 `proved`。本函数属于当前 Agent 入口支持的单函数、无环、无符号标量域：至多 6 个 ABI word、64 个 Core 操作、16 个 block，不含 borrowed 或 foreign 入口。

第二项检查绑定实际 Core、object、最终 ELF 与重定位；模型解码 85 条指令，执行 91 个符号步骤，最大观察栈为 280 bytes。五项 SMT 义务分别得到 `sat/unsat/unsat/unsat/unsat`：调用者合同非空；不存在模型内存越界；不存在 SysV 栈/保存寄存器违反；不存在未终止输入；不存在 Core 与最终映像的返回、abort 或调用方字节不一致。

这里的 proved 依赖明确假设：合规 SysV 调用方提供存活且不回绕的 16 KiB 栈；loader 映射所检查字节；abort 绑定符合模型；Python 检查器、Core/x86/ELF 语义及 Z3 4.15.4 受信。它不是完整硬件 ISA 的内核证明，也没有证明任意 HIA 程序、并发、信号、侧信道、时间或资源耗尽性质。

另已执行 512 个冻结边界/随机输入的正式 native evaluation，完成与终止字段均为 true，结果为 `unchanged`。baseline 与 candidate 是同一映像；这提供执行和合同样例证据，不是速度提升试验，也不等于 runtime 已采用了新的策略。旧 11 参数 selector 不因本核四参数证明而自动获得同一全输入保证。

## 3. 与神经轨迹的关系

[独立分析](../neural/QUERY_SHORTCIRCUIT_REVIEW_ZH.md) 覆盖原始反馈与因果修正版中的旧反馈、privileged 两阶段及 causal 两阶段策略，共 3,072 个请求。实际调用上述 native guard 3,191 次，与参考结果 0 mismatch，原账本重算 0 错误。

其中 119 次付费查询发生在支付 critic 后所有 refinement 都不可行的时刻。原 profile 的最终输出已包含在初始及各动作解码中，所以 reserved_emit=0；query_cost=1,632、min_action_cost=2,352。在固定生成轨迹的条件下，省去每个这样的查询减少 1,632 dense MAC，按固定 κ=.01/18,336 增加净效用 0.000890052356。

这个条件结论还要求 critic 不改变生成/偏好状态与随机源，查询期间时间或共享资源变化不改变终端效用，检查使用原 runner 的相同合法集合；省下的预算不再重新用于动作。改变 batch 形状可能改变浮点内核，所以轨迹反事实不等于运行了新 GPU runner，也不证明逐位输出相同或实测速度更快。guard 的整数操作不在 dense MAC 口径内，不声称零延迟。

短路后 causal 的 IID 平均净效用仍弱于强固定：Hepta 约 -0.000794524、ordinary 约 -0.000711416；有限 OOD 的正均值仍只由 seed23 驱动。因此这个核闭合了一个确定的预算判断问题，没有消除生成器/critic 收益不足，也没有证明全局 NDU 最优控制。

## 4. 工件身份

[汇总收据](query_guard_receipt.json)与[15 项工件清单](query_guard_proof/manifest.json)绑定 [Core](query_guard_proof/core.json)、[object](query_guard_proof/query_guard.o)、[共享库](query_guard.so)、[verification](query_guard_proof/verification_receipt.json)、[独立 proof](query_guard_proof/proof_evidence.json)、[evaluation](query_guard_proof/evaluation_receipt.json)、五份 SMT 查询及[完整原生测量](query_guard_proof/measurements.json.gz)。测量解压为 1,919,729 bytes，SHA-256 为 `98c70044f161d3e642c61d927b7a66e0210191038639d38f164d2990ad613369`；本次根审查逐项核对了全部清单成员与解压后的原字节。

[公开 build 收据](query_guard_proof/build_receipt_public.json)明确标为删改投影并保留原始哈希；原版本包含主机私有路径，故没有把公开 JSON 冒充原字节。verification、proof 和 SMT 原文未改。

神经反事实的基础参考 JSON 与实际 native JSON 分开保留。它们和正式 512 样例并非独立重复的模型效果实验，计数不能相加后称为生成任务准确率。
