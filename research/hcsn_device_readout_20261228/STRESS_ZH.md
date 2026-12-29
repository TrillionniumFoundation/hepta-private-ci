# 设备选择分歧与 HIA 暂缓

**CPU 与 GPU 即使逐项分数差小于 0.00001，仍能选出不同动作。** [最初面板](README.md)的 384 次选择没有翻转。这次专门构造三个面板寻找反例，先后冻结了[预测费用](MARGIN_PROTOCOL.md)、[实际 ACT 残差修正](REFINE.md)、[双通道竞争](TIE_PROTOCOL.md)规则。每档使用同一份经校验的首层直接写入版，权重只在 CPU 生成和验证，GPU 只运行前向。第一轮 CPU 和 GPU 在同一主机。第二、三轮使用不同主机的 CPU 与 RTX 4060，严格核对输入字节与模型标识，结果包含主机及实现差异。

| 面板 | 每档事件 | 0.1B 翻转 | 0.5B 翻转 | 1B 翻转 | 每档单端暂缓 | 最大绝对误差 |
|---|---:|---:|---:|---:|---:|---:|
| PRED 估价 | 156 | 0 | 0 | 0 | 0 | 8.35e−6 |
| ACT 修正 | 156 | 15 | 21 | 24 | 132 | 3.34e−6 |
| 两个行动接近平局 | 234 | 37 | 59 | 39 | 198 | 5.25e−6 |

完整观测见 [STRESS.json](STRESS.json)。第一轮所有档位最小绝对 ACT 大于 0.00077，未覆盖预期边界，故保留失败结果。第二轮每档都达到 ACT=0。第三轮两路 ACT 与 VERIFY 始终为正，最小 CPU ACT 大于 0.228，仍出现 135 次翻转。只检查是否接近零会漏报这些情况。

## 从两个误差区间到本地选择

取 ε=0.0001 并假设另一端对应的 ACT、VERIFY 各有至多 ε 的绝对误差。排除无许可通道。当 VERIFY 上界大于零时把该动作纳入竞争，只有下界大于零才能确认它可用。若所有竞争者的行动分数上界均不大于零，保持即可。否则只在可确认行动的分数下界严格大于零及其他竞争者所有上界时给出唯一提议。两个设备的分数如处于上述区间，该提议即强制相同。其余情况返回 −1，保留给复核者。0 表示保持，1 至 4 为候选。宿主仍负责最终裁决。

[HIA v9 代码](../../tools/hcsn/device_readout_20261228/q24_guard.hepta)按 12 个 i64 一组读取四项 ACT、四项 VERIFY 和四个二元许可。[调用端](../../tools/hcsn/device_readout_20261228/guard.py)在入参时校验形状、有限范围、位宽和掩码，分数取最近偶数 Q24。每个端点向外预留 1,679 个单位，覆盖 0.0001 × 2²⁴ 加半个单位的本端舍入误差。两行动的竞争间距需超过 3,358 个单位。无效候选用低于所有合法分数的哨兵。编译的 x86-64 本机代码为 4,654 字节。

[原生 HIA 与独立整数复算](HIA_GUARD.json)对 3,276 个压力面板单端输入、384 个常规 CPU 输入及 10,000 个定点边界组合完全一致。两端各自拦截全部 195 次观察到的翻转，无需读取另一端分数。在后两种刻意逼近边界的输入上，每端共暂缓 990 / 1,170 个事件。常规前缀 CPU 复算暂缓 0 / 384。不能用任一比例预测生产暂缓率，不能从这次测试推出任意轨迹的误差上界，也不能推出两个设备是否触发暂缓的标记在所有情况下都相同。此处没有替代生产决策或将暂缓当作成功。

## 复算

在仓库根使用 NumPy。原始分数打包为小端 F32 加 zlib 和 Base64。首两组依次是通道、观测、费用、CPU 的 ACT 和 VERIFY、GPU 的 ACT 和 VERIFY。双通道每端的列是两路 ACT 再两路 VERIFY。两端的病例从同一费用、观测和许可规则展开。HIA 复算另需仓库编译器的 Python 包。

```bash
P=tools.hcsn.device_readout_20261228
G=research/hcsn_device_readout_20261228
python -B -m "$P.verify_stress" "$G"
python -B -m "$P.guard_check" "$G"
python -B -m unittest "$P.test_interval" "$P.test_margin"
```

若要重新生成第二、三轮的独立设备脚本，用同一面板和三档基座目录运行下列命令。每个脚本在目标机独立执行。设备端显式关闭 TF32。

```bash
S=research/hcsn_brier_guard_20261228/reserve/panel.json
python -B -m "$P.refine_device" models edits/drive "$S" "$G/refine_local.jsonl" jobs
python -B -m "$P.tie" models edits/drive "$S" jobs 0.1B 0.5B 1B
OPENBLAS_NUM_THREADS=2 NVIDIA_TF32_OVERRIDE=0 python -B jobs/tie_0.1B.py
```
