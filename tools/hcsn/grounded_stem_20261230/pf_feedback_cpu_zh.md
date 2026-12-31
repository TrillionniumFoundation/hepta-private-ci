# 混合角色的实物、Node 与整数下界复验

以[首个冻结提交](pf_feedback_protocol_zh.md)为唯一种子。Python 3.12.3、NumPy 2.3.5、Node 22.24.0，桌面 CPU，BLAS 单线程。两个实验都使用原 Stem 接口。

**首次留出**　[物理行为](pf_feedback_cpu.json)共 84495 个新事件，2737 个穿插旧事件。快慢母体各自生成两名共享核心的子代，以前一时刻的原始连续分数差作下一步输入。按协议对齐旧事件及中性步骤，87232 次 θ 比较通过，所有预定离散结果正确、幅值合格。在 HIA 另核 64 个边界和 257 个切换输入，分别 9920 和 39835 步。不能将其余 NumPy 步报告成 VM 调用。

[Node 原始输出](pf_feedback_node.json)与 V8 计算共 349455 个新事件，各项错误数和阈值判断相同。递归对比仅两个低增益失效对照的最低幅值存在小数差，位置为从零计的 cases[7] 和 cases[9] 的 state.weakGate.min，最大绝对差 1.39×10⁻¹⁷ 以下。三个长度、五种控制任务和对照结果见[首轮总表](pf_feedback_result_zh.md)。这次验证的是确定性流程规则能否在未见长度执行，增益 12 不变，计数单位为事件。查表、注意力与整数对照同样全对，未见 HCSN 独有的预测优势。

**事后压低门增益**　[新证书](pf_gain_zh.md)用 Node 重算与 V8 逐字节相同。[实机适配](pf_gain_cpu.json)共 3456 个探测，含预案中重复的首拍测试。两个核的 K=1 都在第四拍把预期负值翻正。合法反馈幅值取 5/16，接入冷载波，K=2 只有约 0.22874，K=3 约 0.32600。正式同源冷起可降到 2，任意允许时龄重接需 3。门矩阵平方范数分别从 19584 降到 544、1224。没有缩减底层参数个数，不能由范数推出速度或能耗。降低增益后没有重复使用原留出申请新资格。

```sh
sha256sum -c pf_feedback_cpu.sha256
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
FREEZE=d22b698bc03f3181d8adb59b7886800bba42da08
node pf_feedback.cjs "$FREEZE"
python3 -IB pf_feedback_physical.py "$CPU" "$FREEZE" --hia "$VM_ROOT"
node pf_gain.cjs | cmp - pf_gain.json
python3 -IB pf_gain_physical.py "$CPU"
```

与同一机器的实测数值比较时排除耗时。跨数学库逐项检查离散决策、一致性和误差范围。
