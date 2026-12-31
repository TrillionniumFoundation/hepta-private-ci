# 阶段 C 实现与审查入口

本目录接续已完成的 A（原模型 TRAIN 捕获）及 B（固定捕获 z 的严格标量求解）。当前实现已通过本地标准库数值控制，尚未执行真实 checkpoint 矩阵。父代理负责独立源码审查、原环境合成控制和一次实际派发。

## 已定位的对象与可修复问题

Pocket4 的 Laya/RowLoRA、E6 有限决策任务和 HCSN 参数场是不同模型。既有 116 臂 Laya 实验已显示原预算内小编辑不能改变历史分类；再跑相同目标不能补足新的端到端证据。本目录选择真实 HCSN 图像/语音 NDU 四臂 checkpoint 中的 speech 末层，并保留同代 image 终值。

实际 speech 读出是 Linear(128,64) → Tanh → Linear(64,4096) → Tanh。完整参数族不是仿射二次问题，早先线性/二次 SOCP 推导不能直接套入。阶段 B 已利用所有有效 TRAIN z 的解析域，为同一标量 k ∈ [0,1] 求出严格全局差距 ≤ 10⁻¹² 的捕获代理解。缺口在真实参数 RN64(kW)、RN64(kb) 的原执行器效果和恢复，以及同族训练对照。

阶段 B 的最优 k 非零，但零输出已经解释原总改进约 99.663% 或 99.947%。这使 k=0 成为必要机制对照。正的 TRAIN 效用差首先解释为输出幅度修复，不能写成状态表示、First-Passage/Reset、语义能力或新市场收益已经改善。

## 实现分工

| 文件 | 作用 |
|---|---|
| run_stage_c.py | 同源 A/B 准入、四 checkpoint × 四方法矩阵、完整结果与失败记录 |
| edit_model.py | 原 Predictor 完整回放、观测 hook、512 步单标量自动微分、实际两张量写回与字节恢复 |
| edit_scalar_math.py | 精确有效前缀 M2、曲率界、向上 L 与向下倒数、已舍入终值 F 的 Q128 包围 |
| capture_io.py / capture_sources.py / capture_models.py | A 阶段原字节复用；原文件、安全 weights_only 载入、原导入图和初始模型身份 |
| scalar_arithmetic.py / scalar_io.py / scalar_input.py | B 阶段原字节复用；精确有理数、缓存来源、行序和字段验证 |
| test_stage_c.py | 12 项标准库数值控制及 3 项 Torch 合成事务控制 |
| freeze.py | 生成源/输入 pin 和一次派发请求；自身不派发任务 |

原准备中的 edit_scalar_math.py 在最后函数中被截断。这里保留前部完整算法并补全末尾；新文件取得独立身份，不覆盖旧半截原件。原 A/B 科学任务不重跑。

## 相同容量与预算的比较含义

每个 checkpoint 的四方法是 unchanged、原 B selected_k、projected_gradient_512、zero_endpoint。PG 从 k=1 开始，512 步、完整相同 TRAIN、同一 F、相同一维参数族，步长仅依赖事前定义的 TRAIN z 二阶矩。只有 k 有梯度，完整网络参数 backward 为 0。它是同族自动微分训练对照，不能称完整模型最佳微调基线。方法计算成本分别实测，不宣称耗时匹配。

每个编辑后都执行原 Predictor 上游、状态过程与读出；不把 tanh(kz_A) 代理当实际模型结果。实际 h 必须逐位等于 A。实际 z 与 kz_A、实际重建与代理重建、终值和 MSE 的差均报告。后两者不使用事后容差决定是否更换方法。

## 恢复及错误边界

只改 decoder.2 的 weight/bias。每次从同一 CURRENT 原副本计算候选，保存实际私有参数工件，完整模型中其他张量必须不变。finally 使用原保存字节 copy_ 恢复，随后完整回放原 64 行，要求 h/z/Y/MSE/reconstruction 全部逐位恢复。Tensor 内部 version 合法递增，不声称逆恢复 version。

恢复在隔离进程内执行；原 CURRENT 文件不写入，不触发 production active pointer。本目录不继承 Rust 工件事务、断电恢复或跨进程 owner 协议的资格。若执行在候选时失败，已完成数和恢复结果会如实保留；未知任务终态须按原作业 ID 查证。

## 计数及本地验证

预声明完整矩阵为 4 次 CURRENT 载入、224 次原 batch8 Predictor（96 次属于恢复重放）、2,048 次标量 autograd、2,064 次 proxy Tanh、12 次参数编辑与 12 次字节恢复。四臂共用 64 个 TRAIN 输入，不是 256 个独立样本。VAL/TEST、新行情、图像 forward、隐式 NDU 求根均为 0。

本地执行 `python3 -B test_stage_c.py`：12 项数值测试通过；3 项模型事务测试因本环境无 Torch 跳过。数值控制包含有效长度加权、padding NaN 排除与有效域 NaN 拒绝、定向 IEEE 邻居、subnormal/overflow、精确步长上界、独立 Decimal 对照的 F 包围、同字节精确零差、真实正负质量分类。Torch 控制应在原 CPU 环境运行：实际修改/完整回放/恢复、上游改变拒绝并移除 hooks、未选参数被改时恢复拒绝。

原 150 秒内部、180 秒外部、2 GiB、单 CPU 的资源提案沿用。总私有候选约 25.6 MB，保持在 ROG，工作区只回收公开结果与小身份回执。科学结果尚未产生，本文不提前填写收益数值。
