# 共享 Q12 drive 原生学习闭环：独立只读复核

## 结论

**PASS_SCOPED_REVIEW。** 全部 359 次保存的 native 调用与独立整数/Fraction oracle 相符，325 次科学调用的输出到下一输入的真实字节接线完整；32 行学习记录逐字段与独立精确重算相同。实际结果为 **18 次参数改变、18 次 native loss 严格下降、32 次不增；其中 15 次下降由预先给定的保守误差界保证**。第 19–32 次更新参数不变，量化平台完整保留。

这建立了一个限定问题上的真实 native forward→loss/adjoint→VJP→累加→Q12 更新→再次 forward 小闭环。它仍是固定 lambda=1、omega=1/2、四个固定时间间隔、二维共享 drive、一个固定 target、32 次更新的数值资格；没有任务泛化、参数 lambda/omega 学习、Adam、durable owner 发布或 RSI 结论。

本复核没有加载动态库、运行 native、重新编译或重新训练。所有计算仅为对保留工件的独立核验。

## 固定对象与归档

| 对象 | 固定标识 |
| --- | --- |
| 执行前合同 revision | `94af7e86b3cd86ae6a217aca19eb4645d5b4a128` |
| 作者完整交付树 | `cb448b6e5643c22e3c13a432b8e49c85869ed771` |
| 已发布源/证据 commit | `2ce7a20bd46b22b1e15e08b5d05170c98f6d4f0a` |
| BUILD_RESULT SHA256 | `6f4ab976983727604dfc35cbd0488075e803099e8ca67f2cd3b35b117a296da8` |
| 原 RESULT SHA256 | `e723bc2ef9c7b434cc1a37fdb396d910fd4b50e2e32777920a91da87ee061cb1` |
| 原 SOURCE_MANIFEST SHA256 | `c3dcc059c3cc61a603a388aef387addf2590e3112e1467d94e602857232e4521` |
| 完整 ZIP SHA256 | `f154324dd7dc690ee22d1230efa6a8d10afb2f53756f14a1a218caf68e5be1c3` |
| 独立 REVIEW_RESULT SHA256 | `8b8ced41a2824f748a11e2d1e58d16d53a4053aa8ce5a0f8637f4f8601a76d43` |
| 独立 CHECK.py SHA256 | `279c259dd457ee5f3a6fcfe3d19a08f8caa34dbcc91f8bcdaeb0fb5dacb837b3` |

完整包为 2,867,485 字节、364 entries，其中 363 个 payload。独立核验每个 payload 的完整字节、长度及指纹，并与 ROG 上对应原文件比对。覆盖 254 个固定编译器源文件、原 679,927 字节 B3、四个 HIA/object/library 及编译输入/输出、16 个冻结学习源及 build snapshot、全部执行轨迹。后来添加的 README 属于交付说明，不冒充执行时冻结源。

旧 forward/VJP 的 HIA 字节与 pinned 原件完全一致。四个编译输入仅将 module header 按既定 selfhost_elf 约定替换，函数体不变；对象字节与实际编译输出前缀一致，所用库与原执行 receipt 一致。末尾对全部 366 个审阅文件再次核对，均未变化。

## 数学前提与误差预算

独立 oracle 使用闭式 2×2 逆矩阵；作者 reference 使用 Fraction 高斯消元。两条路径在整个有限轨迹上完全一致。平滑 shadow 为

$$
z_t=B_t(z_{t-1}+\delta_t v),\qquad
B_t=(I+\delta_t D)^{-1},\quad D=I-\tfrac12 J .
$$

固定 ticks=(64,128,64,256) 给出

$$
S_T=aI+bJ,\quad
a=\frac{4579364}{6416429},\quad
b=\frac{1547282}{6416429},\qquad
S_T^\mathsf TS_T=\frac{3641380}{6416429}I .
$$

因此目标平方损失的 Hessian 为标量矩阵，梯度步长 1/2 的精确收缩系数不大于 151/200。这里求导对象是平滑 shadow；整数 nearest 映射的导数没有被冒充成该梯度。

VJP 的实际路径是先把 beta 舍入到 Q16，再把 delta×beta 舍入到 Q16。两个误差都必须保留。终端 forward 与初始 adjoint 误差沿反向递推后，梯度误差界为

$$
\epsilon_g=\frac{925439}{7549747200}.
$$

native update 还将参数舍入至 Q12，参数向量舍入误差以 1/4096 为保守上界。因此用于下降判据的有效误差为

$$
\epsilon_{\mathrm{eff}}
=\epsilon_g+\frac{2}{4096}
=\frac{4611839}{7549747200}.
$$

没有把 Q16 到 Q24 的精确缩放误用为 Q12 参数无需舍入。真实候选满足

$$
F(v_{\mathrm{next}})
\le F(v)-\frac{\|g\|^2-\epsilon_{\mathrm{eff}}^2}{4}.
$$

native 平方损失由实际 Q24 状态的整数 squared-distance 精确形成；与 shadow 的两端损失差分别有界。只有上述下降量大于两倍 loss-gap 时才保证实际 native loss 严格下降；本次恰有 15 步符合该充分条件。其余步的行为必须读实际轨迹，不能由充分条件的缺失反推失败。

| 界 | 精确值 | 约值 |
| --- | --- | ---: |
| 终端 forward 向量误差 | 13/100663296 | 1.29144e−7 |
| 全轨迹最大 forward 误差界 | 7/50331648 | 1.39078e−7 |
| 完整共享 drive 梯度误差 | 925439/7549747200 | 1.22579e−4 |
| 含 Q12 参数舍入的有效误差 | 4611839/7549747200 | 6.10861e−4 |
| 全轮次 drive 范数界 | 747790079/3699376128 | 0.202140 < 1/4 |
| native/shadow loss-gap | 1022361769/20266198323167232 | 5.04467e−8 |

drive 全轮次界还使用了本固定问题的标量 Hessian 和零初值：无噪声迭代沿 v_star 的比例从零增长，噪声累计上界再加 nu/(1−kappa)。这不是仅凭任意系统的“收缩”就能推出同一个 drive 球。独立复核同时核对实际每个候选均在该球内；最大实际范数约 0.1850644。

## ABI、整数输出与真实数据链

四个入口的返回类型均为 u32，宿主明确使用 ctypes.c_uint32。所有 359 对 before/after 记录具有连续编号、唯一标签和完整原 buffer/guard；源和 workspace 保持相同。全部成功输出与独立精确 oracle 相等，全部 15 个 INVALID 和 2 个 HOLD 都没有任何输出字节变化。

新 loss 入口核验输入与 target 范数后，计算 Q16 terminal adjoint 和精确 u64 squared-distance。新 update 入口读取原 VJP 六个 int32 中最后两个 drive 项，使用 i64 求和，不除以时间步数；执行 nearest、half-ties 朝正无穷的 Q12 更新。所有候选坐标/范数检查都在 narrowing 与输出写入之前；候选越域返回 HOLD，不进行 clipping。

独立核验逐字节确认：loss 前八字节成为 terminal adjoint；每一步 VJP 前八字节成为上一步的输入 adjoint；四个完整 VJP 输出组成累加输入；update 前四字节成为后续所有 forward 的 drive。每条新轨迹重新从零状态出发，最后一次更新后也确实执行四步 forward 和 terminal loss。325 次科学调用全部参与这条实际链，没有用 oracle 输出替代宿主收到的 native 输出。

34 次控制调用另列，包括零时间链、half ties、相消、M=16、合同形状/域边界及 HOLD。零时间链的状态/drive 确实不变；这些控制不是新增训练样本。

## 实际结果与成本口径

| 项目 | 核验结果 |
| --- | --- |
| 初始 native loss | 5/512 = 0.009765625 |
| 最终 native loss | 2069729/35184372088832 ≈ 5.8825236e−8 |
| 最终 Q12 drive 整数 | [534, −538] |
| 参数变化 / 严格下降 / 不增 | 18 / 18 / 32 |
| 保守界保证的实际下降 | 15 |
| 参数不变平台 | 零基 iteration 18–31，共 14 次 |
| 最大实测梯度误差范数 | 约 3.32943e−5，小于 epsilon_g |
| 最大实测 forward 误差范数 | 约 7.40486e−8 |
| 最大实测 loss-gap | 约 1.01618e−9，小于预定界 |

最终 loss 非零；已达到固定更新规则的量化平台，不能称证明得到精确最优值。固定 32 次运行并未为了绕过平台而增加轮数、换步长或修改 target。

| 原生模块 | 科学调用 | 控制调用 |
| --- | ---: | ---: |
| forward | 132 | 4 |
| terminal loss/adjoint | 33 | 9 |
| VJP | 128 | 4 |
| shared-drive sum/update | 32 | 17 |
| 合计 | 325 | 34 |

逐调用计时累加与 RESULT 完全相同。科学 ctypes 调用窗口合计 343,634 ns，控制窗口 51,856 ns；这是宿主对函数调用窗口的计时，包含 ABI 调用开销，不能等同于纯 kernel cycles。完整驱动记录 wall 28,486,367 ns、CPU 28,487,331 ns，另有编译 wall 243,667,956 ns。该有限小问题不构成平台性能基准或全系统成本比较。独立离线审阅约 0.156 秒，未添加到原运行成本。

## 修正历史及交付完整性

执行前审阅发现过真实表示问题：原 DESIGN_RATIONALS 通过 JavaScript Number 往返后，把超过 2^53 的 loss-gap 分母写成 20266198323167230，且部分近似 float 并非向上界。作者在实现/执行学习 loop 前修正为十进制整数字符串，所有 bound float 向上舍入，非 bound 显示另标 nearest。修正后的分母为 **20266198323167232**；原坏字节仍在 preflight_rejected，合同的 target/步数/学习率未改变。独立核对所有精确 ratio、七个向上 float 与冻结 source pin 均正确。

本次 reviewer 的首个离线脚本也有一项路径假设错误：将 ZIP 内清单名写成外部的 EVIDENCE_MANIFEST.json；实际内部名为 ARCHIVE_MANIFEST.json。检查在该处停止，尚未到 trace 核验。读回真实 ZIP entry 后仅更正两处内部名称并保留旧脚本，随后对同一原始字节完成全量复核。作者工件、实验次数与结果完全未变。机器结果包含此过程及原脚本指纹；CHECK_PRECORRECTION.py 随报告保留。

## 仍开放的能力范围

本切片没有学习 lambda/omega、没有可训练神经细胞网络或跨任务评估，也没有证明量化系统的一般递归改进能力。它不提供 durable attempt、来源授权、候选 adoption、生产部署或下一次真实服务运行消费；这些必须由产品 owner/数据/许可路径分别验证。固定计算图的 host 调度仍存在，不应把这个数值闭环描述为已经完成整个原生 agent 生命周期。

在上述范围内，数学界、实际 native 数据链、有限 ABI 控制与完整归档互相一致；本复核没有留下必须修正的数值或接线阻断项。
