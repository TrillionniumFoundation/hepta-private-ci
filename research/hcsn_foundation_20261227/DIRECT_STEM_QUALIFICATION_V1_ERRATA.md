# Direct HCSNStem frozen v1 qualification：勘误与证据边界

日期：2026-12-27，America/New_York。

本说明记录资格运行已启动后，独立复核发现的三个报告与 fixture 问题。冻结实现见 [9f30703313a5e8f9f50860792524c18e8f3fc642](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9f30703313a5e8f9f50860792524c18e8f3fc642/tools/hcsn/direct_stem_20261227)。三档历史执行保持原始 v1 源码，未应用下列后续建议；不能把建议说成已经运行的修复。本文件从工作区故障前已完成的审阅记录重建，具有新的文件身份，不声称是丢失文档的逐字恢复。

## 1. CPU/GPU 数值比较没有参与顶层 passed

在 [qualify.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9f30703313a5e8f9f50860792524c18e8f3fc642/tools/hcsn/direct_stem_20261227/qualify.py) 中，`cpu_vs_requested_device` 位于 `checks` 字典之外。顶层 `passed` 汇总的是 18 项配置内功能门，因此理论上可以出现功能门全部通过、CPU/GPU 诊断失败的情况。不得仅凭顶层 `passed` 宣布跨设备一致性通过。

本次三档实际诊断均通过，最大绝对差依次为 7.450580596923828e-7、1.0132789611816406e-6、2.384185791015625e-6。该发现不使已完成的配置内通过失效；本次跨设备结论另有实际诊断支持。

后续版本应明确写入 `diagnostic_only` 与 `contributes_to_pass`。如要把跨设备比较升级为强制门，应先冻结新 protocol；不要改写历史通过口径。

## 2. 异常路径没有保证保存已经积累的 raw 数组

v1 只在成功路径序列化原始数值 NPZ。若模型前向后发生异常，错误 JSON 可以保留，而内存中已积累的 raw 数组可能没有落盘。这不满足“任何失败均保留全部可用中间数值”的强表述。

本次 0.1B、0.5B、1B 均正常完成；各自原始 NPZ 已保存并在回执中记录 SHA256，分别为 6,495,015、15,469,735、23,807,933 字节。因此此异常路径缺陷不解释或推翻这些成功结果。

后续可在共同收尾路径尝试保存可用 raw，并独立记录保存失败；对 JSON 不可表示的 NaN/Inf 应作显式状态表达，同时保留 NPZ 原始数值。该建议尚未作为本次执行代码运行。

## 3. 微型 head fixture 曾创建临时随机权重

[test_qualification.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9f30703313a5e8f9f50860792524c18e8f3fc642/tools/hcsn/direct_stem_20261227/test_qualification.py) 的一个小型保护编辑测试先创建 CPU `nn.Linear`，再将权重与偏置清零。构造时默认临时随机初始化不会进入实际大模型 checkpoint，也不参与优化训练，但会使“整个测试进程从未生成随机权重值”这一绝对表述不准确。

应分别陈述：实际模型构造采用 CPU 解析赋值；consumer 使用 meta 分配与 CPU 值填充，并检查 RNG 状态未变；训练梯度和 optimizer steps 为零。上述事实不意味着测试 fixture 从未调用任何随机初始化。未来 fixture 可改成 meta→CPU empty→显式填零；本次历史测试保持原样。

## 对三档已完成运行的判断

[独立功能审阅](direct_stem/INDEPENDENT_FUNCTIONAL_REVIEW.md) 核对了三份原始 JSON、外部进程计时、参数计数与 checkpoint／源码身份。三档各 18/18 功能门通过，独立 CPU/GPU 诊断通过，冷加载和回滚重放最大差为零。没有发现上述勘误改变任何已完成数值门的实际结果，因此未要求额外运行或覆盖旧回执。

“冷加载和回滚重放”是默认初态下的新 consumer 重放，不是跨进程恢复进行中的 recurrent-state 会话。局部保护 head 编辑不是生产 owner fence、generation 单调性、route cutover 或任意旧任务保持的替代证据。

本次结论限定为有限数值合同下的可执行事件 stem；七个四维坐标 probe 不构成语义、校准、NDU 收益或通用 foundation 能力验证。
