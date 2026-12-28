# v2 参数场编辑器根审阅

审阅的 solver SHA-256 为 `19dd5d8e3ed192c513720c1174103b785585f78c8ea04ac5677e8bc72faf91ac`。根审计逐项验证了交付清单的 24 个文件及 1,202,932 字节，读取 solver、原 Shard 验证、资格器、完整报告及最终摘要；本次没有重复运行已经完成的两端科学资格。

## 三项修复的实际对应

最终 gate 之前先形成 `materialized`，并在该数组上应用精确可表示的单坐标 anchor。之后使用实际数组坐标减去原 prior 的 Fraction 差，逐项求 `sum(delta_i * M_ij * delta_j)`。最终返回数组由相同 materialized 字节拼接，接受后没有再改写系数。这直接处理了原先“检查中间 delta、发布另一个舍入值”的缺口。

设输入 binary64 所代表的精确有理数为 `theta0、M、rho`，最终存储数组为 `theta`。所有乘法和求和在 Fraction 内精确完成，因此通过 `0 <= q <= rho²` 就意味着这份实际数组满足声明二次型边界。M 为正定度量时，它对应真实度量范数的半径约束。Decimal 平方根只用于显示，不参与接受判断；正值显示不能转为非零有限 float 时用 null，避免假零。

原始 A 行缩放、Cholesky whitening、whitened 行缩放之后形成有界 Schur，原单位尺度 floor 已移除。RHS 使用精确缩放后才转 FP64。无法表示的非零 RHS、保留谱外残差和真正的零行／坐标 anchor 矛盾有不同拒绝原因。单坐标 anchor 仍须通过最终端点、stationarity 与实际半径检查，不能覆盖最终 gate。

## 已有执行证据

本地 Python 3.12.16 与 Pocket4 Python 3.14.4 均使用 NumPy 2.3.5、`python3 -O` 执行。每端 27 组完整有理 KKT 对照、162 个 owner 排列、三项原反例及修复、三组行缩放和三组极端度量正对照通过。原反例输入和 v1 响应未删除。

两端真实 provider 各执行 2 次物理事件、提交 6 条 journal 记录，完成 generation 1→2→3、冷恢复及原结果只读恢复。采用的 bank/provider 系数字节与 gate 的 weight digest 一致，事后系数修改为 0。编辑改变 emit 的预算可行性，选中动作仍为 hold；该实验验证权重联动与保存历史，不证明决策质量提高。执行、原始报告与数据库身份见 [SUMMARY.json](SUMMARY.json) 和 [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json)。

## 保证的适用范围

独立 exact trust gate 不把数值秩升级为精确秩，也不把端点容差升级为精确等式。模型输出若在参数场度量下还具有已证明的 Lipschitz 常数，才可进一步从半径推出输出变化上界；本实现没有提供一般深层网络的该常数，也未据此宣布旧语义任务全部保持。

该实现使用已声明的线性边界、有限坐标及 owner 内度量，跨 owner 通过共同残差协调。输入／最终输出对仍不足以唯一识别整个大模型参数；prior 与 metric 明确选择其中的一个扩展。CPU 构造和数值正确性是本阶段结果，开放知识、11 角色正迁移、完整 FBSDE 与生产采用分别仍需其自身证据。
