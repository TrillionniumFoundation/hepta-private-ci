# Fit53 完整 F32 参数存储与原 Actor 精度资格

日期：2026-12-17（America/New_York）。此协议在四臂原 Actor / 完整值计算之前冻结。

本阶段回答一个具体问题：已得到完整 reference 保值证据的共享权重修复，转为原生编辑器接受的 F32 参数文件后，是否仍保留原动作和完整价值？这里的 F32 仅指权重存储。读取文件的四个网络张量全部精确扩展为 FP64，随后执行未经改写的原始 `NumpyPolicy.predict`、原物理算子和合法动作 mask。不能据此声明 F32 算术、HIA 全模型推理或生产部署已通过。

## 固定四臂

| 臂 | 参数来源 | 执行 |
|---|---|---|
| parent_fp64 | 原 Fit53 A JSON 的原始数值 | 原 Actor FP64 |
| parent_f32 | 原 A 的四个张量逐字转 F32 并保存完整 safetensors | 读全部张量、转 FP64、原 Actor |
| reference_f32 | 既有 improved reference 的四张量 F32 文件 | 同上 |
| v2_f32 | 新 reference-value QCQP 候选的四张量 F32 文件 | 同上 |

另外使用已经保存且哈希绑定的原 reference/v2 FP64 前向和精确值作为量化对照，不追加它们的 Actor 调用。原 parent_fp64 本次重新逐状态运行，并单列与旧前向缓存的逐 bit 一致性。所有 cached values 都要在本次输入的真实双 law DAG 上做 Bellman 直接代入核对。

每份 safetensors 必须含 `network.w1[48,85]`、`network.b1[48]`、`network.w2[4,48]`、`network.b2[4]`，共 4,324 个 F32 字。输入层、head、bias 全部从实际文件读取，不能只检查被编辑坐标。三个原始模型的所有非 network 字段逐项相同，规范化完整物理模板、源 JSON、全部目标文件、参数映射分别绑定 SHA256。parent_f32 到 reference_f32 或 v2_f32 各有 244 个字改变；实际字差保存在私有补丁清单中。

## 数据和完整比较

仅使用已曝光 33 个设计世界：old 368 状态，以及既有 16 train、16 validation 世界，共 13,452 个状态。每臂在全部状态调用原 Actor，按原合法 mask 和最小动作编号的 first-argmax 规则选动作，再在 independent / learned 两套固定规律上计算完整 T6 expected utility。该线性目标包括终端收益及全部原始费用，使用保存的 binary64 概率词精确转 Fraction 后逐行精确归一化。

明确记录以下比较：parent 的 F32 量化；reference 的 F32 量化；v2 的 F32 量化；两种 F32 修复相对 parent_f32；v2_f32 相对 reference_f32；两种 F32 修复相对原 parent_fp64。逐世界保存全部 score、动作、最大值平局集合、合法次优 margin、Belief、logit 和精确状态值。物理 mass / bank 必须跨臂完全一致。

所有结果完整保留，不选择最好的精度版本，不因负面结果重新调参。原 32 test 与 Fresh128 均不读取；这不是新的统计泛化证据，也不消耗新测试熵或新 alpha 资格。

## 预算、故障与下一条链

单次科学执行；53,808 次原 Actor 调用；264 次完整固定策略 DP；107,616 次精确状态值更新；80,712 次旧值 Bellman 代入。零训练、零优化器、零神经反向传播、零新世界、零新种子。单线程 CPU 数值环境和前次 v2 完全一致，科学墙钟上限 300 秒，外层进程组强制上限 330 秒。输入与源码执行前后都检查身份。

前置软件资格仅包含小型合成张量的完整存取、四类损坏输入拒绝；第一次导入缺少原 common.py 依赖的 limits.py，在读取模型或世界前失败，依赖已补齐并保留 PREFLIGHT_LOG。确定性 F32 转换没有执行 Actor 或值计算。

后续原生编辑器集成单独冻结：真实完整文件 → HIA/Rust owner 多张量修改 → 本 provider 全张量加载 → 固定已曝光世界的完整 episode → 原 Campaign / alpha ledger → 失败恢复。该后续环节不会把公开固定种子的软件资格当成 fresh 实验，且会绑定实际读取的 Actor、物理代码、模板与 world 的完整依赖闭包。
