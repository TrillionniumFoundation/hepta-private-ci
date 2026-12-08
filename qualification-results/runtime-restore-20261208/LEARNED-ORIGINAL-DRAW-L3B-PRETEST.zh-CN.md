# L3b：唯一原始 OS 抽样与当前来源（PRETEST）

本阶段没有运行测试、真实抽样、模型、程序或任务。两项新增测试只向内部 reader 提供人工字节，验证完整四字节与部分读取失败的保留语义。

产品方法只接受真实 typed feature attempt、已完成数值/来源后检的 score attempt、同一 issued source session，以及 L2 的独有 ModelUse。重新建立原实际 Memory Replay、原 learning writer/Dataset cut、Artifact CURRENT/完整祖先撤回组合后，在最内层 ModelUse callback 取真实最终来源时间，再核原模型/Artifact/祖先窗口。

抽样前使用 descriptor-relative create-only `BEHAVIOR-DRAW-INTENT.json` 固定完整 plan、score proposal、四字节请求和实际打开的 `/dev/urandom` 设备身份。没有 caller seed、分布参数或重抽入口。任一既有 intent，包括崩溃后缺少原返回的 intent，都拒绝开始第二次操作。完整 OS word 的“均匀”是受信任 OS 随机源假设；模块没有证明物理熵，也没有把一次抽样记为科学独立样本。

实际读取最多请求四个字节，最多八次 syscall；EINTR 只是同一次有界操作。任何部分返回先捕获，然后才写原字节和完整读取错误/耗时。后续 Registry、Dataset、Memory、Artifact、归档或时间失败会保留这份实际返回；不会补读、重抽或让 UNKNOWN 自动变零成本。

完整 word 按 L1 预冻 u32LE 区间解释，保留全部三项 Q32 质量、实际 selected action 和实际 μ。`.75/.25/0` 支持下的最大重要性权重4只对有支持的目标与给定奖励条件成立；它不证明独立 N、性能改善或采用资格。

当前输出只是原始未校准 selection。Decision Generator、原生 ACK、FinalUse、真实 effect 与独立 Observer 仍是后续阶段；本阶段既没有调用它们，也没有返回这些权限。作用域保证当前调用入点复验，不宣称计算期间授权不可撤销。
