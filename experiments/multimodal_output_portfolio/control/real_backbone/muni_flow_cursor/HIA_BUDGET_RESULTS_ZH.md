# HIA 原生预算核接入逐步 flow 的实际结果

本轮复用已验证的 HIA query_guard.so，经 ctypes 四个 u64 输入的真实 ABI，
在每个 MUNI feature-flow 步骤前执行预算准入。Torch 继续执行张量图；
没有把 Python wrapper 或 Torch 算子写成 HIA 重写完成。

## 冻结合同与结果

[协议](HIA_BUDGET_PROTOCOL.md)、[wrapper](hia_flow_budget.py)、
[verifier](verify_hia_budget.py)、[实际结果](hia_results/summary.json) 和
[全清单](hia_results/artifact-manifest.json)。

| 核验项 | 实际结果 |
|---|---:|
| 固定配置 | 16：float32/64 × Euler/Heun × CFG1/4 × 1/7步 |
| native 调用 | 128 |
| 预算不足拒绝 | 64，全部0次额外网络执行、已接受状态不变 |
| 获准生成步骤 | 64 |
| 网络调用 | 132 个batch调用、264个样本调用 |
| 最终输出 | 与上轮保留的上游数组逐位一致 |
| 非法Python整数输入 | 5类，均在native转换前拒绝 |
| 科学程序耗时 | 0.602742527秒，单CPU线程 |

模型仍为确定性测试fixture。本次重用同一组上游保留数组，不算一个新的独立
模型效果实验。完整128条决策经root再次核对remaining、spent、next-cost和返回值，
无不一致。

## 为什么预算判断正确

先在Python域检查总预算与累计费用的类型、范围及spent≤budget；
接着以remaining=budget-spent调用原生函数

\[
\operatorname{can\_refine\_after\_query}(remaining,0,0,next\_nfe).
\]

既有HIA函数在其明确Core/x86/ELF语义与ABI假设下，已证明等价于无界整数的
多项费用可支付性；本次两个保留项为0，因此它精确判断next_nfe≤remaining。
wrapper确认cursor不是终态，next_nfe来自冻结采样计划，因此不会以空动作或负数
伪造可行步骤。调用被拒绝时不会进入sampler.step。

Python cursor内的同一维度预算检查继续保留，用于一致性检查；这不是移除其他
执行保护。若生成调用抛错，游标本身记录实际尝试调用并进入失败终态。

## 明确范围

只计同一种backbone的batch denoiser调用。输入编码、value模型、最终媒体渲染、
内存复制和物理时间需要单独预算；这里的0不表示它们免费。
不同backbone的一次调用也不能自动当作相同成本。

原生映像SHA256：
1a704ead2ee6d3a8db7689377301f58be96e78a37fa65c0a0014ea4024a41e37，
13,728字节。本轮没有新增HIA编译、没有换工具链、没有训练模型、没有adoption。
保留的机器码证明范围见[原核说明](../../hia/QUERY_GUARD_ZH.md)；
不会因为桥接成功而扩展为整个张量图或全部HIA程序的证明。

上述总耗时包含不同数量的验证工作，不能拿它与384配置实验的耗时相除声称提速。
这次关闭的是实际native准入与逐步生成接口之间的连接问题。
