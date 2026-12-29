# Native24 数值迁移检查

固定 [Neuron 实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/78a324f0bf0d4018ecab17714bf819d481b805a2/codex-rs/hepta-neuron/src/hcsn_native24_cyclic.rs)、[已发布终值](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b4247e5f3bfa96ffbb15f55c4e1ae170db0de29/codex-rs/hepta-neuron/src/hcsn_native24_cyclic_tests.rs)、[Agentd 读取范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b4247e5f3bfa96ffbb15f55c4e1ae170db0de29/codex-rs/hepta-agentd/src/hcsn_native24_model.rs)。三组各五个结果的平方误差和须分别不超过 1e−26，另用稠密方程验证半网格边界和中心。只研究 48 字节数值部分。禁止借用会话、外部记录、签名或 200 字节头，不给出可加载的身份声明。

固定[三批、三档](../hcsn_brier_guard_20261228/RESERVE_RESULTS_ZH.md)的 23,865 行 F32 投影系数。每行不读结果标签。逐行把 MEM 和 LEARN 假定为第一和第二坐标，用 F64 计算原仿射并限到 [0,1]。这是假想接口检验，原仿射在这些点可能未曾使用。计数真实输入中正好落在合法上下文内的行，并复算原 F32 发布值。评测不会把连续值舍入到就近离散点。

- 直接复制对照。调序为偏置在前，限幅至 ±3，两个 Cell 写相同系数。
- 三点反解。固定相同的两个 Cell，先对 (0,0) 在 [−3,3] 反解，再对 (1,0) 和 (0,1) 各在偏置上下 3 的区间反解。越界取可达端点。使用 52 次二分，不做梯度训练。另两点 (1,1) 和 (2,0) 不参与求解，单列误差。
- 另验当前点能否单独补救。只在本地计算连续延拓，两个 Cell 共同修改偏置，斜率保持三点解。用原发布 F32 为该步的唯一约束，计非常规点误差及五点受损程度。这一步超出 V1 接口，只检验数值代价。

报告误差均值、最大值、0.5 决策变动、边界不可达次数。所有数值行均经大端 F64 序列化后重新读取。全行全点偏差至多 1e−7、决策完全保持且输入全覆盖，才可声称通过这项必要条件。即使通过也缺新模型真实来源与运行资格。
