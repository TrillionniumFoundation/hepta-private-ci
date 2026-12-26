# 最新 main 与历史 fit53 科学结果的范围核对

核验时点：**2026-12-17 22:18:27，America/New_York**（UTC 2026-12-18 03:18:27）。这是只读源码与 Git 身份核验，0 科学调用、0 Git 写入，没有全仓克隆。

## 当前结论

hepta-private-ci 的 main 在首次读取与结束复查时均为 **8e49e8b6d8ce994d898e19e336b2aa9c6884374c**。相对此前已审的 **76b8786461a4e63ea1aca1c279d16a79f3677e2b**，比较结果为 ahead 16、behind 0，返回 12 个净变化文件。它们全部位于 hepta-evidence 与 hepta-supervisor；**Hepta Neuron 和 NDU crate 的当前全部直接条目及子树身份与旧审查点一致**。[固定比较](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/76b8786461a4e63ea1aca1c279d16a79f3677e2b...8e49e8b6d8ce994d898e19e336b2aa9c6884374c)

这项结论额外用两端的目录内容身份核验，而非只依赖文件名搜索。Hepta Neuron 的 9 个直接条目和 NDU 的 5 个直接条目逐 name/type/SHA/size 相同；其中目录条目的 Git tree SHA 绑定各自完整后代。

| 范围 | 两端相同的关键 tree SHA | 核验结果 |
|---|---|---|
| codex-rs/hepta-neuron/src | 9473350a4fabfd77fb2bb4407bd82c74ef4baec9 | HCSN 等该目录中的源码未发生净变化 |
| codex-rs/hepta-neuron/fixtures | c2914a3859910feb326e32cee476d83b993daab7 | fixture 子树未变化 |
| codex-rs/hepta-neuron/tests | dd2bd56b70ce83fdfe2a9b52c65a2321d21b5139 | 测试子树未变化 |
| codex-rs/hepta-ndu/src | 02c4bb8fbfaa1263390dcc46e790a0f91c81b409 | NDU 源码子树未变化 |

两个被比较的 source tree 相同，足以说明当前源码的身份相同；这里没有对 16 个中间提交的每个瞬时状态作额外历史结论，也没有声称所有运行机器已经部署此 main。

## 发生了什么变化

12 个净变化文件包括 canonical.rs，以及 supervisor 的 control/control_admission、lease/lease_removal、lib、release、runtime、supervisor、tick 和两组退出清理测试。只读查看的当前 canonical 实现使用 serde_json 对对象排序；新 control admission 检查已观察到的主进程退出；lease-removal 实现绑定原进程/root 身份，区分成功 unlink 与后续 durability 重试。这些是证据规范化和进程生命周期可靠性的修改，可能影响运行时管理；它们没有修改上述 Neuron/NDU 子树内的数学实现。[canonical](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-evidence/src/canonical.rs) · [control admission](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-supervisor/src/control_admission.rs) · [lease removal](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-supervisor/src/lease_removal.rs)

## 本轮 fit53 结论不能覆盖的当前模块

科学实验绑定的 fit53 是 4,324 个网络参数、196 个 head 参数、六动作的完整四张量 checkpoint。候选以 F32 safetensors 存储，经固定原 Python/NumPy FP64 Actor 执行；研究中的完整有限图和两条 known law 属于该冻结任务。它没有被自动改写为当前 main 的其他模型格式。

当前 hcsn_qvi.rs 的源头明确为 research-only CPU profile，声明 166 参数、8 cells、40 active cells、8 age cells、10 logits，文件格式 HCSNQ001、f64le，推理使用 native CPU F64；兼容性和 admission/publication 均有单独边界。这与 fit53 的架构、动作语义和执行路径不同。本核验只读取该源文件第 1–135 行来确认这些格式与运行边界；其整个所属 source tree 已另行核验与旧审查点相同。[固定 QVI 源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/src/hcsn_qvi.rs)

Hepta Neuron 的 EXECUTION.md 还界定了 Q24 sparse temporal/homeostasis、快照身份与 host commit 的不同责任，并把实模型资格、calibration 和产品激活分别列为证据/集成工作。不能因某个 pure kernel 有测试或某份规范完成，就把 fit53 已验证的参数编辑结论扩成整个神经底座已经通过端到端收益门。[执行边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/codex-rs/hepta-neuron/EXECUTION.md)

当前 NDU_FBSDE_SPEC.md 明确区分文档范围完成与实现状态。它要求固定外部 objective、已声明 filtration/单位/协方差约定、完整训练/推理/评估/迁移成本，以及独立未来结果与下一快照选择。文档中的 joint action-and-parameter control 是有界优化目标，不能据此声称已找到全局最优。fit53 的精确有限图 root floor 证书只覆盖其既定线性期望/known-law任务；它没有自动实现或验证任意随机递归 NDU/FBSDE。[当前规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/docs/learning/NDU_FBSDE_SPEC.md)

## 对下一步研究的影响

这次 main 复核没有发现需要推翻或重跑旧 fit53 实验的新 Neuron/NDU 数学代码。可继续按已经冻结的输入恢复只读分析，但报告必须保留历史 checkpoint、当前 main 以及运行机器实际模型三种身份。

尚需单独解决的是真实新模型适配：为当前主线模型的完整状态、算子、通道与价值目标建立独立参数映射和证书，再预注册同数据、同目标的质量对照。目录 SHA 相等只是一项版本事实，不是该适配已经完成的证据。

本核验不覆盖其他仓库、未合并分支、远端工作树或 Pocket4 正在写入的 checkpoint；这些现场身份由各自实时取证另行绑定。完整 Git 读取回执和目录身份保存在 MAIN_SCOPE_READ_RECEIPTS.private.json，精简结构结果在 CURRENT_MAIN_SCOPE_SUMMARY.json。
