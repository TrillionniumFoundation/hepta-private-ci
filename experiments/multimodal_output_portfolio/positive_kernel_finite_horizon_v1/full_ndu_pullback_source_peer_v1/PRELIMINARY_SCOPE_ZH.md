# Full NDU pullback：冻结前限定读审

状态：作者尚在补充纯资格入口。本文件仅对应 `DRAFT_READ_INDEX.json` 的 13 份原字快照，不是最终冻结包批准，不包含任何候选导入、数值、native、模型、目标、FD、VJP 或资格执行。

## 已核数学与链式位置

- 二原子 raw law 先除以总权重。`Z=(v_plus-v_minus)/(x_plus-x_minus)` 的权重独立性只用于这一个同律二原子模型，没有推广到多原子。
- `F(y)=mean-A*tanh(Z)^2` 的负风险符号进入 `z_bar`，三系数条为 `(-y,-y^3,-risk)*seed/D`；increment 的两条互为负号，raw-weight 条保留总权重的商法则。固定 h1 的零存储条没有被称作物理时间导数。
- 区间 child 的根前向使用有序下、上角；求风险导数的 Z 范围使用交叉角。共同盒正性门为 `min(p,q)*d^2-2*A*width>0`。带符号种子未被正性事实裁剪。
- raw CE 的 log bar 是 `-seed*posterior/4`；normalized CE 加 prior 项；controlled CE 再走同一 logits 所产生的 log-softmax 链。源码明确最多五坐标，不是现成 N7 context 接口。
- DAG 对每条使用边累加，在逆拓扑顺序中每个实际节点只 reverse 一次。current/outside fee 位于 C0 外；terminal fee 经 child credit，context fee 不被额外乘 C0 damping。
- 原 `modal_native_adapter.StatePullback.full_state` 已含系数 psi 的状态条。新 live 草稿只加这一个 full_state，另存 coefficient_derivatives 诊断，没有二次加回。
- 新 live 草稿逐 paid 输出接原 actuator/readout/16-tick reverse，把 previous-output carry 汇总后逆转四个 common actuator，最后每行 root readout、initial、input 各一次。原输入桥条与初值直接 embedding/missing 条各加一次。
- 原事件核消费 `core.actor(...)[0]` 的 boundary8、encoded5、clock2。未消费旧 actor 参数产生的 logits，旧 driver 由新 modal drive 替代；四个旧块的结构零仅限该已读图。

## 尚待冻结复核的事项

1. 纯实验脚本、完整返回保全、资源限制、固定计数和一次 runner 尚未在此快照中，不能据当前九个 Python AST 通过宣称资格可运行或通过。
2. 向量 live API 是新连续终端的源码接线，尚无完整 owner/normal/源/预算准入闭包，未实际执行。Affine/hard-constant 的纯标量 helper 也不是自动可直接调用的四数组 terminal provider。
3. `execution.validate` 验单帧内部；冻结前的 `_validate_common` 尚未逐条把 paid 帧的 input/initial/encoded、trace.initial、previous output 与本 row 的 root/common 连接核齐。真实 `generate_row` 的产生路径正确；未来必须由完整原件准入保证这一前置条件，或在新 live 模块加 exact 跨帧检查。此项已告作者；没有声称已发生科学错误。
4. 固定 continuous/affine 终端的梯度不能称作硬 codec、argmax、整数舍入、离散 mask/预算或 foundation encoder 的真实全程序梯度。普通 F64 live 路径不继承严格区间模块的 IEEE 全图外包能力。

最终报告须重新绑定作者停止改动后的 SOURCE_MANIFEST，逐项读取新增/变更文件和资格入口；本快照与上述历史结论保留原字。
