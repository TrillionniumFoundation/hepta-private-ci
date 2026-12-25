# A–D 数学与发布范围独立复核

审阅对象：任务开始时读取的 `cell_math_protocol.md` A–D；本代理没有修改该文件或任何主线文件。

## 1. 主体结论正确，建议补齐两处域假设

| 部分 | 独立复核结论 |
|---|---|
| A 的窗口 | 更新后的状态在 k+1，读取至多到 k；定义 `V(k)=max_(k-D<=s<=k) E(s)` 与该索引一致。无扰动时窗口单调性成立。相同输入、调度、读取版本及共同核版本假设均有必要。 |
| B 的 epoch | 任意起点 k 的 M 步覆盖使 `E(s)<=qV(k)` 对 s>=k+M 成立，再经过 D 步清除旧窗口，得到 `V(k+M+D)<=qV(k)`。首次 E 收缩在 M；`T_r=r(M+D)-D` 及 `floor((k+D)/(M+D))` 没有差一错误。q=0 的约定充分。 |
| C 的扰动 | `z_i=[e_i/w_i-R]_+`、`qR+epsilon=R` 的平移正确；未更新分量保持。两个独立 scalar cell、调度 (1,1,2) 的反例确实给 V(3)=1.5，否定无条件 epoch 加一次 epsilon 的式子。 |
| C2 的向量半径 | 非负 A 与 Aw<=qw 保证 rho(A)<1；`p=sum A^r epsilon` 有限非负，平移后的同一加权比较成立，给出的各分量界正确。 |
| D 的持久记忆 | 永久保留不同历史的状态不应被强制遗忘来满足全状态严格收缩。条件收缩、把 MEM 差异作为输入、独立验证记忆功能不变量这三个处理方案合理。 |

**必须补充的措辞一：C3 的不变球应位于增益有效域。**

当前写法强调 ball/box 完全落在合法 ABI 范围内，但仅此不足以应用声明域上才成立的 A 界。建议明确：初始历史在该 ball/box 中；该集合同时包含于 A2 增益界有效的声明域与合法 ABI 范围；c_i 对允许的 k/u、delta_i 对全部该集合上的真实计算统一成立。随后由 `A S+c+delta<=S` 归纳不变性。若核仅在小邻域有该增益，不能因为更大的球数值上不溢出就把同一增益外推过去。

**必须补充的措辞二：D 的单个对角项结论需要可独立改变 MEM。**

要从 `F_m(h)=h_m` 推出 `A_mm>=1`，须存在两个合法比较状态仅在 MEM 坐标不同，且该差异非零。非退化的完整乘积域是充分条件；选此两点代入 Lipschitz 式即可约去正的 MEM 距离。对强耦合约束域，单独的对角项断言未必成立，例如域中 x_1=x_2 时，F_1(x)=x_1 也可由增益行 `(0,1)` 描述。长期不同记忆与全状态收缩不相容的总体判断仍成立，但本文的逐项证明应写出上述可独立变化条件。

固定点说明还可明确为“非空、在加权 max 度量下完备、且共同全映射 F 将其映回自身的域”；这是 Banach 步骤的准确条件。在完整不变乘积域情形下无需另改证明。

## 2. 远端 main 更新范围

独立通过 GitHub compare 核对：

- base：`e55140041978c97454b0ba0d66f7b6b833e97850`
- head：`17568f4011b1947a3731dbc764689244b6ef0ac5`
- ahead 2 commits、behind 0，共返回 150 个变更文件。
- 全部属于 `research/hcsn_audit_20261222/` 或 `tools/hcsn/`；`codex-rs/` 与 `docs/` 变更数均为 0。

因此该次 main 推进没有改变本轮 canary、Rust Cell 生命周期或 canonical biomimicry 文档的被审源码路径。此判断针对上述精确 head，不自动覆盖后续 main 更新。

## 3. Canary 验证与格式化范围

已独立读取 `canary-evidence/candidate.stderr.txt`，结束摘要为 **86 tests run: 86 passed, 0 skipped**。旧逻辑的六项失败日志也已保留。

实际测试时 production canary 源 SHA-256 为 `3eda03301d9f596d1441cee48b98362777f4e8721f7eff36820436a2e9ea75f2`，本次复核本地最终源得到相同值，证明 fmt 后 production bytes 不变。

测试时 regression tests SHA-256 为 `fc217e859454791f0dc3ed503efde8f78e1e0ec4003831d1005c6bc89fd05a42`；最终文件为 `b09f464158de74ecb86820de7596ce624f931afed4e700659afbcac7dc73c171`。独立核算确认：最终文件仅添加一个尾部换行就精确恢复测试时 hash，因此差异仅为 rustfmt 删除一个多余文件末尾空行，没有测试语义变化。

根代理报告 `just fix` 触及 `generator_v3` 的既有 clone lint；该无关自动修改不纳入本次发布。本代理检查当前本地 diff，`generator_v3.rs` 无差异。本复核不把这件事写成全部 workspace Clippy 已通过。
