# 76 个 QVI body 参数：实际语义与可训练约束

状态 SOURCE_ONLY。全文读取的是原 native v21 的 `hcsn_qvi.rs`（18,313 B / SHA256 `dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28`）及原 `capture.rs`（4,294 B / `7ca3708252675605cde915aaafbf8e3f40b42ab6db64da697c651d5ff72555c4`）。没有读取另一个模型来补齐本模型语义，没有执行新候选、native、forward、backward、provider 或编译器。

## 完整字节布局

HCSNQ001 文件固定 1,526 B。前 198 B 包括 magic、版本/scalar/topology、六个 topology 字段、11 个逐 f64 word 固定物理常数和七个 shape 描述。随后 166 个 little-endian f64 参数，共 1,328 B。故原 head-only 冻结的前 806 B 恰为 `198 + 76*8`，不是 806 个参数或 76 个神经元。

| native 索引（半开） | 数量/形状 | 实际作用 | 可训练域与不能改变的部分 |
|---|---:|---|---|
| `[0,20)` | 4×5 | 前四个 lower cell 对每个时间步的五个输入做线性 drive 投影 | raw f64 必须 finite；并非一次性 encoder cache，后续每步仍接收 raw 五向量 |
| `[20,28)` | 8 | 八个 cell 的 drive bias | finite；无自动 clipping 或符号限制 |
| `[28,44)` | 8×2 | raw Call/Risk 增益，decode 时经 softplus；drive 中为 `-gain0*Call + gain1*Risk` | raw 参数不要求正；转换后的两 gain 必须 finite 且严格大于 0。极负 raw 在真实 libm 下可能 underflow，被原 NonpositiveGain 拒绝，不能改门或替换 softplus |
| `[44,52)` | 8 | 各 cell 对自己旧 normalized boundary 的反馈 | finite；可正可负 |
| `[52,68)` | 4×4 | 四个 upper cell 对四个 lower cell **旧 boundary** 的连接 | finite；原循环先读同一旧 state，不是同 tick 的原地层间递推 |
| `[68,76)` | 8 | learned initial boundary logits | `LOW+SPAN*sigmoid(raw)` 得 boundary，随后 B3 deposit 得初始 active mass；age 与 escape 初始为 0 |
| `[76,156)` | 8×10 | feature-major readout W | 本次始终冻结为已接受 head 更新之后的原 80 words |
| `[156,166)` | 10 | readout bias | 本次始终冻结原 10 words |

新的 body 基线固定为已接受 head 实验的 `AFTER.hcsnq`：1,526 B / `1f87cab3767633a8507537cd05d489c1585b2b9bdfded8023daf748b2ee6fc42`。其 body 与旧 trained_raw 相同，但 head 已完成那一次 90 参数更新。本方案不把已更新 head 换回旧 head，也不把原 head 梯度当 body 梯度。

## 真实 forward 与物理约束

`Model::from_parameters` 先拒绝任何 nonfinite 参数，再算 16 个 softplus gains 并核 strictly positive。`initial_state` 从 `[68,76)` 构造八个 boundary，并调用真实 B3 deposit。每个 cell 的 state 是 40 个 active 槽、8 个 remaining-age 槽和单独 escape ledger；边界是另外的动态值。

每步先验证原 state，再用完整 active/age law 求两路 phase observations，算 drive、sigmoid target 与 relaxation velocity，最后调用 Euler/FIFO `law_step`。upper cell 只收到四个 lower boundary 消息，不收到跨 cell 的 Call/Risk 标量。每个 old age[0] 在 **新 boundary frame** 释放；当步进入 age[7] 的事件不再演化该 tick 的剩余时间。`events=DT*kill*old_active[0]` 是质量；累计 event_count 不是单路径 spike 计数。

固定的 MU、SIGMA、R、Q、RESET、TAU、LOW、HIGH、RELAXATION、LENGTH、SPACING、DT 以及 topology 全都不训练。输入合同只有 finite 五向量，并不含全域幅值归一化证明。代码逐步检查 boundary、velocity、左右跳率和 stay 非负性；更新参数不能绕过这些原门。源码的 `State::validate` 允许约 `-2e-14` 的概率浮点松弛、`1e-9` 的质量误差和 boundary 松弛。其 minimum_probability 监测扫描 active/age，不含 escape。因此不得把“native 成功”升级成所有底层质量在精确实数中非负或完整连续 first-passage 模型正确。

forward 读固定输入序列的全部 ticks，输出四个 upper boundary 的时间均值和末值共八个 features。readout 以 bias-first、八项逐项 add(mul) 产生十个 logits。head 无反馈到状态。body 更新后必须允许 features 改变，旧 head-only 的 `require_same_features` 门不适用于本方案；相反，header 和整个 90-word head 必须逐字不变。

## 两种目标不能混淆

本方案判定的是实际 native 输出 f64 logits 的精确实数提升，经固定 positive-square joint decoder 后的固定 NDU 目标。它不证明原连续 QVI 的无限精度解、事件时间、真实物理成本或该 Euler/FIFO 的长期误差。HCSNPD01 的解析 ODE/hit-time/remainder 属于另一个模型，不能作为本 QVI 的时间核证明。

同样，当前代码每步仍接收五个输入 raw 向量。本次全 body 候选不是“encoder 只在开头执行、之后完全从 typed Z0 自主 forward”接口的实现。将一次编码的完整 context cache、clock/pointer 和 neuron state 合为 Z0 可以作为独立后继，但不能靠本次端点证书宣称已经完成。
