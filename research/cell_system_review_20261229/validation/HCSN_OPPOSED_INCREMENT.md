# HCSN opposed Call/risk 增量独立审阅

固定目标：`ec5141d5425725fa106d4390e12518104741d541`。直接父提交：`cd7b07de328be75f9cf33b5c9ad877f31026e529`。本报告只审阅 `tools/hcsn/hx_opposed_20261229/{README.md,RESULTS.local.json,model.py,qualify.py}`，并对照此前已读且字节未变的 renewal/theta 定义与证明。

## 1. 结论与审阅范围

**反向极性在方程、实现及保存资格记录之间一致，未发现需要阻断此有限研究结果引用的数学/实现或源码身份问题。** 新目录把旧数学稿中明确提出的 `c → 1-c` 选项变成了独立、源绑定的可执行神经变体；它改变归一化股权通道对神经读出 `b_n` 的方向，保留 risk 通道的正方向。它没有修改原 HX 模型、theta 模式库、旧 readout 或任何 Rust/HIA owner。

Git 对象比较确认：本提交相对父提交只增加上述四个文件，共 8,765 行；model 65 行、qualifier 157 行、README 63 行、结果 8,480 行。没有把浮动 main 或 root 工作区的并行改动纳入结论。

本子任务完成固定源码读取、SHA/依赖身份核对、保存记录计数/最大值汇总、保存状态的盒界检查，以及保存 analytic/finite-difference 数组的误差算术核对。**未导入模型或 NumPy/SciPy，未执行 qualifier、生成新样本、重跑实验或 Rust，没有 fix/fmt、commit/push。唯一写入为本报告。** 下文数值是上游保存结果及本次只读一致性核对，不是本 root 的新增执行通过数。

## 2. 四个文件及依赖身份

| 文件 | 行数 | Git blob | SHA-256 |
|---|---:|---|---|
| `README.md` | 63 | `c2f25df9e2796ddd1a7d4a14e3ec7d0d0a6a8483` | `20c0182864ada5dbdb45ef20455c38a7e8218d03043089a1fd791f6766d8ad9f` |
| `RESULTS.local.json` | 8480 | `c15fe25f2fd72f076e47f725d7c66f0a90e7265a` | `14e11413b47500d984f49f21cacc078af0eaf1e61cf2c5fe8de295fbebdeb7db` |
| `model.py` | 65 | `3ad1e14da0d8ed0fafde1c54ad4e205d10408132` | `85124fc421ab388e5e14336a5a4be2d81eeb9759904915334debd692b40c8a99` |
| `qualify.py` | 157 | `569d41496cac0add09d38f34b43c330e6bc10768` | `b48ea9619cb1b1fcc2f7b3b1a10665f04918b4c2a6d78f3c74c12782efc228c6` |

结果记录的四项源码 SHA 均与目标提交实际字节相符：新 model、qualifier、旧 renewal model，以及原金融 kernel。旧模型 SHA 为 `8401fcc3379d07ad098cc1c9d8ee3964285e0df01e9546024c9b262287c7ce49`；原 kernel SHA 为 `1a7fb9480bca8fd127241b2488834bc682626f817469f8a69e07097f74adf4b6`、Git blob 为 `509a4811d9f6ac9b96ef8933e82bd8ad6045f040`。新 model 在加载前检查旧模型 SHA，旧模型继续检查金融 kernel blob。[新依赖检查:14–20][MODEL]、[旧依赖检查:13–20][BASE]、[结果身份:20–26][RESULT-HEAD]

已有数学稿 SHA `1b9e42bfb2a27aeecc24366494147985cd75148bb9bf84a0e0a244e94532812d` 与 theta memory SHA `e976e759765940cd8b17fc862a07604adf380b96c06a233eac315334e29bee5b` 均与上一轮已读版本相同。本报告据此复用既有定义，没有扩大为重新审查其他研究分支。

## 3. Call/risk 极性与链式导数

保持通道身份 `u=(c,p,h)=(E/(E+b_fin),G,F)`，内部使用 `T(u)=(1-c,p,h)`。实际方程为：

\[
\dot a=\tfrac12-(\tfrac12+h)a,\qquad
\dot b_n=\tfrac34\left[\tfrac3{16}(1-c)+\tfrac9{16}p+\tfrac14ha-b_n\right],
\qquad \dot N=ha.
\]

在一段固定通道、固定初态、持续时间 Δ≥0 的精确实数流中，`a` 与 `N` 不依赖独立的 c/p 变化。因此：

\[
\partial_c b_n^+=-\tfrac3{16}(1-e^{-3\Delta/4}),\qquad
\partial_p b_n^+=\tfrac9{16}(1-e^{-3\Delta/4}).
\]

Δ>0 时符号分别严格负、严格正；Δ=0 时两者均为零。README 的公式和 qualifier 对 Δ>0 的符号断言正确。这里是有限时间流导数，不应与向量场的瞬时导数 `∂c ḃ_n=-9/64`、`∂p ḃ_n=27/64` 混淆。[README:7–24][README-POLARITY]、[极性资格:71–90][QUALIFY-FLOW]

实现核对：

- `model.py:30–37` 验证原始三通道在 `[0,1]`，复制后只补 `c`，再调用冻结旧流；不会把原调用者数组原地改成另一通道身份。
- `:38` 将返回的 3×3 channel Jacobian 按列乘 `[-1,1,1]`。NumPy 的末维广播在此正好实现 `J_new(u)=J_base(Tu)·diag(-1,1,1)`，负号加在正确的列；state/duration Jacobian 无需额外取负。
- `:51–57` 使用原始 HX feature Jacobian，与已经改好符号的 channel Jacobian 相乘，再加上传播的旧状态敏感度。事件数导数逐段累计，未将局部冻结初态偏导冒充总序列导数。
- 序列十列仅为九个共享金融参数与全部 log-distance 的共同平移；初态与 duration 固定。它不是对可训练时钟、任意网络权重或 Hessian 的完整资格。

以上依据 [model:23–65][MODEL] 与 [qualifier:91–112][QUALIFY-SEQUENCE]。独立参考直接把新方程的常数项写为 `.75*(3-3*c+9*p)/16`，对应 Frechet 方向分别为 `-.75*3/16`、`+.75*9/16`，没有复用旧流来构造新符号的 oracle。[参考:22–42][QUALIFY-REFERENCE]

### 必须保留的语义

“Call 恢复 / Risk 再生”在这里是 **b_n 读出方向的命名**。固定 h 时，c/p 不直接改变 ready 状态 a 或期望事件数 N，因而不能写成 Call 已控制恢复率、risk 已生成硬脉冲或不应期。真实 HX 的 c/p/h 又共同依赖输入和参数，两个独立偏导符号不能单独决定某金融参数或整条实际轨迹的总导数。README 已明确区分金融边界、神经读出、有限期限概率 F 与物理 hazard；这些限制应保留。

对相同常通道与相同初态，新旧读出一般相差

\[
b_{\rm new}(\Delta)-b_{\rm old}(\Delta)
=\tfrac3{16}(1-2c)(1-e^{-3\Delta/4}).
\]

所以新变体不是旧模型的无行为变化重命名。旧 HX readout 使用的 `(b_n,a,N,1)` 特征中第一列一般发生变化；旧 readout 资格和有限保留等式不能自动转记到新变体。该提交保留独立目录和原始通道身份，没有声称已经迁移这些消费者。

## 4. 与 frozen / 非自治 / theta 结论的关系

### 4.1 同一实数状态核的非自治界仍成立

`T(c,p,h)=(1-c,p,h)` 把 `[0,1]^3` 映入自身，且保持输入差的无穷范数。旧数学稿已经明确给出这一反极性选项；本次是该选项的实施，而不是新得到更强的收缩率。[已有推论:177–197][MATH-POLARITY]

对外生可测通道、固定恢复参数和初态 `(b_n,a)∈[0,1]^2`，两维状态差分矩阵不变：

\[
A(h)=\begin{pmatrix}-3/4&3h/16\\0&-1/2-h\end{pmatrix},\quad
\mu_\infty(A)\le-1/2.
\]

向量场对输入的两行绝对和分别为 `9/64+27/64+3a/16≤3/4` 与 `a≤1`，所以输入 Lipschitz 上界仍可取 L=1。令 z=(b_n,a)，对两个外生输入有：

\[
\|z(t)-\widetilde z(t)\|_\infty
\le e^{-t/2}\|z(0)-\widetilde z(0)\|_\infty
+\int_0^t e^{-(t-s)/2}\|u(s)-\widetilde u(s)\|_\infty\,ds.
\]

因此，同初态时上界为 `2(1-exp(-t/2))*||δu||L∞[0,t]`，从而不超过 `2||δu||L∞`。README 的较宽表述正确。盒边界的向内条件也保持，`0≤N(t)-N(0)≤t` 成立。[README:26–39][README-BOUNDS]、[旧定理:199–271][MATH-BOUNDS]

这里有四个边界：

- frozen_step 对分段常值输入实现实数闭式流的 F64 数值求值；非自治结论来自上述状态方程的证明，不是由 360 个冻结组合推导出的全域经验保证。
- 不规则非负步长的累计收缩因子是 `exp(-ΣΔ/2)`；零步长不严格收缩，渐近遗忘需要累计神经时间趋于无穷，不能仅凭步数增加推出。
- 收缩状态只包括 `(b_n,a)`，不包括累计 N。不同初始 N 的差不会自行消失；持续输入差可使累计事件差随时间增长。
- 外部输入/共同神经时钟、同层状态反馈、整个 residual 网络与机器整数核是不同合同。当前证明没有给任意反馈、不同轨道时钟或 TemporalTrace 的舍入实现直接授予该实数界。

### 4.2 theta 的两种输入约定没有因反极性合并

该四文件没有调用 theta memory，故没有新的 theta+opposed 执行资格。对既有理论，互补变换是等距映射，不增加输入扰动增益；但前接模块本身的增益仍必须使用正确合同：

| 前接接口 | 可继承的范围 | 不能推出的结论 |
|---|---|---|
| `lowpass_step`: `ṁ_j=ω_j(s-m_j)`，正权归一 | 有界初态/输入下保持盒域，同初态输入增益至多 1；若经 Lipschitz 常数 MΦ 的合法通道映射再接 opposed 核，组合状态增益至多 2MΦ | 没有测量任何新的动态任务或反向配置的硬件误差 |
| 原 `step`: `q̇_j=-ω_jq_j+s` | 有限时域增益 `I_N(T)=Σ w_j(1-exp(-ω_jT))/ω_j`；组合必须带上该因子 | 正 rates/weights 不等于单位 DC 增益；有限库的 `Σw_j/ω_j` 有限，而原解析 theta relaxation 的无限时域 L1 增益不有限 |
| 已编辑的 signed readout | 必须沿用其自己的有限特征、保留行与质量资格范围 | 不能自动继承正谱/完全单调性、通道盒界、原读出观测方程或全局知识保持 |

源码为已存在的 [memory:65–109][THETA-API]；组合条件、时钟及小增益边界见 [原数学稿:333–437][MATH-THETA]。本报告没有把“没有新增执行”写成“原接口不存在”，也没有将此前 theta 的成功或失败数据改记为新 opposed 结果。

## 5. 保存的有限资格能说明什么

结果环境为 Python 3.12.16 / NumPy 2.3.5 / SciPy 1.17.0，Linux x86_64。逐例记录确为 **5 个初态 × 8 个通道 × 9 个时长 = 360 个唯一组合**，不是 360 次独立任务试验。时长为 `0,1e-12,1e-7,0.001,0.1,1,10,100,10000`，含 `h=.25` 两衰减率相等及其两侧。误差定义为逐分量 `|actual-reference|/(1+|reference|)` 的最大值，不是纯相对误差，也不是绝对误差。[网格及判据:53–81][QUALIFY-FLOW]

八个通道组合是神经流在独立输入盒内的测试，其中例如 `p=1,h=0` 并不满足实际金融特征的 `G≤F` 约束；不能把它们称为八组已准入 HX 金融参数。实际 HX 组合敏感度另由那条 20-token 轨迹检查，旧 `features` 的金融域与正性门仍由冻结依赖执行。[旧特征门:26–49][BASE]

| 已保存检查 | 数值/结果 | 源码判据 |
|---|---:|---|
| 值与独立 4×4 expm | `3.1093615000562283e-15` | 四组最大尺度误差均 `<2e-10` |
| state Jacobian | `4.579669976884085e-16` | 同上 |
| channel Frechet Jacobian | `9.097934695995768e-13` | 同上 |
| duration Jacobian | `4.134294546525101e-15` | 同上 |
| 盒/事件界越界 | `0.0` | `<1e-10` |
| 状态流收缩界越界 | `0.0` | `<2e-14` |
| 明确 Call/risk 偏导公式误差 | `0.0` | `<1e-15` |
| 20-token 实际 HX 序列，十个导数方向 | 最大 `4.364736153903885e-11` | `<2e-6` |
| 旧 Call 导数控制 | `+0.09893127136105975` | 旧值 `>0` |
| 人为去掉链式负号 | 尺度误差 `0.1800499702561569`，识别为错误 | `>0.1` |
| 非法输入控制 | `7/7` 拒绝 | 计数等于预置七例 |

本次从 360 条保存的 `scaled_errors` 汇总得到的四个 maxima 与顶层记录完全一致；从保存 value 检查得到盒/事件越界 0；从十组保存的 analytic/finite_difference 向量重新计算的误差与各行和总最大值一致。结果的 `all_checks_passed=true` 与这些记录、阈值及源码控制流相容。[结果:27–195][RESULT-CHECKS]

审阅深度的限制也需要明确：逐例 JSON 保存 value 与尺度误差，未保存每例完整 oracle、state/channel/duration Jacobian；本次没有重新生成这些参考，不能把已保存 maxima 的一致性核对称为独立重算全部矩阵指数/Frechet 导数。序列对照只有一条预定 20-token 轨迹、九个参数和一个共同距离偏移；没有二阶导数资格。四文件也没有独立运行器终态/完整 stdout 回执，故执行身份按该源绑定本地结果表述，不追加 CI、ROG、GPU 或本 root 新执行结论。

记录的 `elapsed_seconds=2.4939895950010396` 从 qualifier 的 `started` 赋值开始，到构造 report 时结束；不包括前面的库/模型导入、解释器启动以及最终结果写出。它是该次有限数值资格的计时，不是训练、推理服务、能耗或架构速度比较。[计时起点:45–52][QUALIFY-START]、[报告与计时:125–153][QUALIFY-REPORT]、[结果尾部][RESULT-END]

## 6. 对 cell/stem 与后续审查的准确记账

可登记的新增能力是：**独立 opposed 神经动力学变体、正确的原始通道链式导数，以及有源码身份的有限 F64 流/一阶敏感度资格。** 原数学稿的可选极性已有实现和保存结果，不能再笼统写成“反向极性只存在于设计”；也不能因此把普通 stem、七功能族 owner、旧 readout 或 HIA 的接线记为完成。

Call/risk 相反符号本身不提供生物仿真有效性、硬 reset/振荡机制、长期记忆任务收益、局部学习规则、全局 credit assignment 或 RSI。四件源没有测量新的学习质量或训练优势；对自然模态、生产宿主和各算术 profile 的状态不作扩大结论。[结果声明][RESULT-END]

本范围没有需要修改源码或撤销保存结果的阻断项。上述语义和证据边界是解释条件，不是要求本轮额外重跑的清单。HIA 代码独立审查应以另行指定的固定源码与机器 profile 为范围，本报告没有提前执行或声称完成该审查。

## 固定来源

[MODEL]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec5141d5425725fa106d4390e12518104741d541/tools/hcsn/hx_opposed_20261229/model.py#L14-L65
[BASE]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec5141d5425725fa106d4390e12518104741d541/tools/hcsn/hx_renewal_20261229/model.py#L13-L156
[README-POLARITY]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec5141d5425725fa106d4390e12518104741d541/tools/hcsn/hx_opposed_20261229/README.md#L7-L24
[README-BOUNDS]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec5141d5425725fa106d4390e12518104741d541/tools/hcsn/hx_opposed_20261229/README.md#L26-L39
[QUALIFY-REFERENCE]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec5141d5425725fa106d4390e12518104741d541/tools/hcsn/hx_opposed_20261229/qualify.py#L18-L42
[QUALIFY-START]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec5141d5425725fa106d4390e12518104741d541/tools/hcsn/hx_opposed_20261229/qualify.py#L45-L52
[QUALIFY-FLOW]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec5141d5425725fa106d4390e12518104741d541/tools/hcsn/hx_opposed_20261229/qualify.py#L53-L90
[QUALIFY-SEQUENCE]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec5141d5425725fa106d4390e12518104741d541/tools/hcsn/hx_opposed_20261229/qualify.py#L91-L124
[QUALIFY-REPORT]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec5141d5425725fa106d4390e12518104741d541/tools/hcsn/hx_opposed_20261229/qualify.py#L125-L153
[RESULT-HEAD]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec5141d5425725fa106d4390e12518104741d541/tools/hcsn/hx_opposed_20261229/RESULTS.local.json#L1-L26
[RESULT-CHECKS]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec5141d5425725fa106d4390e12518104741d541/tools/hcsn/hx_opposed_20261229/RESULTS.local.json#L27-L195
[RESULT-END]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec5141d5425725fa106d4390e12518104741d541/tools/hcsn/hx_opposed_20261229/RESULTS.local.json#L8478-L8480
[MATH-POLARITY]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec5141d5425725fa106d4390e12518104741d541/research/hcsn_rollover_theta_20261229/MATHEMATICS_ZH.md#L177-L197
[MATH-BOUNDS]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec5141d5425725fa106d4390e12518104741d541/research/hcsn_rollover_theta_20261229/MATHEMATICS_ZH.md#L199-L271
[MATH-THETA]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec5141d5425725fa106d4390e12518104741d541/research/hcsn_rollover_theta_20261229/MATHEMATICS_ZH.md#L333-L437
[THETA-API]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ec5141d5425725fa106d4390e12518104741d541/tools/hcsn/theta_memory_20261229/memory.py#L65-L109
