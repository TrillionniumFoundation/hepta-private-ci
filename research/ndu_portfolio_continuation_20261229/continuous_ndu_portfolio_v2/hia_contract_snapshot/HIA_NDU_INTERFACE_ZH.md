# HIA 在当前 NDU / HCSN 路径中的作用

本次只读发现的 HIA manifest 原始 SHA256 为 e9525cc95adda2b6a3600f56c1f710dad75708733dfd114104622cf754a68e53；原文保存在 MANIFEST_RAW.json。没有执行编译、原生候选或模型。

服务声明 hia-direct、x86_64-unknown-linux-gnu、object/shared 和 Core v1–v9。当前选定 frontend/worker 仍声明 hosted-python、whole_worker_self_hosted=false、whole_native_delivery_qualified=false。这是本会话服务的实际选择，不是对整个仓库或语言能力的上限判断。

当前独立原生验证覆盖选定无符号无环程序：单函数 profile 为16块、64操作、6 ABI参数字；另一个标量调用 profile 覆盖2–4可达直线函数及无环调用图，最多128展开调用和256展开操作。该声明没有提供完整NDU浮点求根、矩阵运算或整网训练的机器精化结论。

| 部分 | 可实现内容 | 本任务所需验证 |
|---|---|---|
| 动作可行性 | 余额、模态mask、16支持面枚举、终止/版本检查 | 与真实owner相同的状态、成本和拒绝行为 |
| NDU数值核 | 矩、方差、sqrt/log-cosh、括区间求根、隐式导数 | 实际浮点ABI、稳定性与边界/退化输入 |
| HCSN推进 | 持久C、快态、事件与reset接口 | 同参数同输入的参考轨迹与梯度 |
| 候选代次 | 只读权重、验证、提交与回滚 | 代次/epoch、缓存兼容与原子恢复 |
| 成本 | 核、内存和输出计量 | 编译、执行、复制、持久化及反向的实际费用 |

HIA可明确这些接口并支持机器码优化。状态充分性、条件联合分布、真实reset适定性、策略最优性与语义质量仍由模型和控制问题决定。实施时应从已发现的opcode/ABI生成可审Core，逐项验证实际浮点路径，再按同一工作负载比较参考结果和总成本。当前四臂训练及Torch迁移保持各自冻结，本次契约观察不改变其科学条件。
