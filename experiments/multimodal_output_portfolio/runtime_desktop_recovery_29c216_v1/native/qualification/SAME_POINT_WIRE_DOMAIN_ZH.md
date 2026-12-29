# same_point_v1 的八个实际 native 调用：源码域审计

本审计只读固定源码并手工推导；没有执行新 F/N2/native、读取新目标或检验未来数值。原 same_point_v1 MF 为 `bb12fbb200c09b80db8fca4c0b2183a003e97d4d706e5c1669b2976ecdc8c516`，原件不改。

## 实际路径

`eg_load.run` 创建一次真实 NativeClient，经 `eg_point.run_point` 调用原 `gc_objective.evaluate`。后者严格两行，每行4模态，均调用 `_native_forward`，共8 LINEARIZE。`gc_reverse.consume` 的 J 列对同一 issued primal 调用8 VJP；四质量列没有另外伪造 native handle。实际会话账仍 HELLO+8LIN+8VJP+QUIT=18。

`gc_objective._native_forward` 绑定两枝同 p 原词与 owner，提取实际 hard joint child 并扣原 terminal fee，然后唯一入口是 `ModalNativeAdapter.forward`。该原 adapter 在任何 LINEARIZE 前检查：p 有限且在 `[1/16,15/16]`；child 经原 `ContinuationBox(-.35,1).value`，该函数先拒绝非有限值，再检查原盒；`q=1.0-p` 直接产生发给 wire 的同一 F64 补权；`xm=-sqrt(p/q),xp=sqrt(q/p)`，正比值使符号严格相反且有限。因 p 远离0/1，不存在下溢到零的平方根输入；此处源级关系足够保证 FixedInteriorLaw，不需把实际未发出的8组数据说成已经运行通过。

Rust 的 q 门比较的正是 `bits(1.0-p)`，不是要求数学上 q+p 恰好1，也不是仅比较近似相等。本接口没有把 native 归一权返回反过来拼造新 primal。

VJP 入口要求同一个 issued NativeScalarStep、原 handle/request digest。它只发送两个有限种子与该 handle；没有重新发送或重新归一 law。概率反传已有 `weight_plus-weight_minus` 加两 increment bars 乘真实保存 `dx/dp`，因此保留规范 q=1-p 与标准化 increment 两条路径；完整 state bar 已含固定 state-dependent ψ，诊断 coefficient bars 不能再加一次。

## 明确剩余边界

上述结论是“实际 source 只有先通过原域门才会发 LINEARIZE”，不是承诺新 F 生成的全部 future children 一定在盒。域/数值/资源失败仍应真实保留。Rust 的 covariance/profile/residual 等后续门仍独立；六命令有限资格不是统一 IEEE 或全模型保证。

冻结 same_point_v1 另外包含未被 `eg_load` 导入或调用的 `eg_worker_check.py`，与旧六命令函数同字，仍含非法旧 Row B；它的文稿/先决来源指向已失败的六命令V1R1。因此完整包需要独立最小版本更新这个辅助函数与先决来源/namespace，再由 root/peer 核新身份；不能在旧包上静默替换。实际 eight-LIN/VJP 的 GC/adapter 数学源无须为这个问题改变。

本文件的来源 hash 记录见 `metadata/WIRE_SOURCE_IDENTITIES.json`。所有原3个科学文件、原MF/失败历史均由各自冻结包保存；本报告未扩展为 actual N2 准入。
