# 双 cell 完整物理核：固定 δ 的组合资格

本增量验证带完整相位、坐标/真实年龄和命中计数的条件核，覆盖多次首达、reset、不应期、保留年龄原子和恰好释放原子。候选仍是 [5b068d19 的固定预算反馈器](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5b068d1927e00699835ff7c5f02a4642e3a96445)，没有修改六份冻结候选/参考输入，没有重新拟合 δ，也没有运行随机路径、训练或 owner 写回。

**科学结果已通过，整包回收未完成。** 已取回的Colab原RESULT为passed，14,735次候选入口全部成功，44,273项检查。15件云产物中11件取回并通过大小/SHA校验；三份源文件云下载失败（发送前原输入已恢复），另缺858,900字节的主面板npz。原runtime的正式只读核查返回 `FIXED_RUNTIME_NOT_FOUND`，本任务没有release回执。9件可发布科学原件与完整日志见 `results/colab/`；两件含操作身份的attestation留在私有Library回收包。详见[回收说明](RECOVERY_STATUS_ZH.md)与[脱敏回执](results/colab/COLAB_KERNEL_RECEIPT_REDACTED.json)，不以RESULT通过替代整包收集完成。

## 1. 规范输入与复现

- [PROTOCOL.json](PROTOCOL.json)：三个预先固定案例、容差、求积阶数和预算。
- [THEORY.md](THEORY.md)：独立物理核、条件核、原目标分解和尾界。
- [kernel_reference.py](kernel_reference.py)：不导入候选物理 helper 的参考。
- [qualify_kernel.py](qualify_kernel.py)：实际冻结科学 driver。
- [SOURCE_FREEZE.json](SOURCE_FREEZE.json)：六份不变源与四个核资格输入的身份。
- [RUN_ZH.md](RUN_ZH.md)：从仓库组装原十输入及运行方式；[启动器](replay_frozen_kernel_v2.py)保留冻结协议的原绝对源路径，不改协议。

协议 SHA256 为 `4298274f9d352fd499a1f15d33b017f36d8fa19031cde1f21ac71788ac067a20`。十输入的 SOURCE_FREEZE SHA256 为 `bf0cd400df2052f7a0a0c61fb9c67d7fcdfe6ad148786d6d9cb6ce39c6ed14bb`。源码在运行前按这些身份冻结，Git 归档提交 [b892c654](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b892c6542b3b52fc780efdcdfb300feb9aa6862b)发生在运行后，不能把归档提交时间误写为预注册时间。

## 2. 完整状态核与目标

状态 S 包含两个 cell 的相位、active 坐标或不应期年龄、累计新命中次数；资源由完整计数确定。已付势差记为 ΔC。固定被动动力、原绝对终点、外置常数费用 g 和有限 δ 时，

\[
Q_s(dS)=P_s(dS)e^{-\Delta C(S)/\lambda}
\frac{H_\delta(s,S)}{H_\delta(0,S_0)}.
\]

完整前缀路径密度只依赖这个充分状态，因此状态核 KL 等于前缀路径 KL。质量、风险 tower 和原目标满足

\[
\int Q_s=1,\quad E_Q q_\delta(S_s)=q_\delta(S_0),
\]

\[
E_Q[\Delta C+J_\delta(s,S_s)]
+\lambda\mathrm{KL}(Q_s\Vert P_s)=J_\delta(0,S_0),
\qquad J_\delta=V_\delta-\delta q_\delta.
\]

第三式与前两式有代数联系，不能记成第三个独立任务能力实验。若丢失年龄、计数或资源等充分状态，不能沿用这个 KL 相等结论。

独立核使用 killed Gaussian、首达密度与卷积构造 count-labelled active/age 层；split 前仍未释放的初始 age 保留确定年龄原子，恰在 split 释放则保留 active reset 原子。两被动核乘积经 joint cost/风险倾斜形成耦合受控核。

active 坐标在 U=6 截断，age 支持和原子完整纳入。源码将 g 放在 H 外，因此尾界中的 `Fmin=min(ΔC+δ·1_A)` 不含 g。若把 g 纳入 Fmin，分母 H 也须同步缩放。尾界是解析不等式的数值求值，未使用向外舍入；它不控制 Gauss 求积误差。冻结三面板的升阶比较另提供数值误差证据。

## 3. 实际 Colab 结果

[RESULT.json](results/colab/RESULT.json) 的科学 CPU 为19.307864817秒，科学段 wall 为19.479824366秒；总进程 CPU 为19.831987066秒。这些是该有限套件的执行时间，不是完整研究用时，也不是设备性能比较。

单次运行共14,735候选入口，含3个根状态和14,732个中间状态，全部成功；44,273混合检查包含逐点数值、质量/风险/原费用积分、历史及源码身份。独立参考共48,756个状态网格点，最大精网格168×168=28,224点；最大候选节点网格120×120=14,400点。该网格与反馈器内部联合计数状态上限4096是不同层次的计数。参考中实际发生2次75位 CDF 回退，没有用跳过候选拒绝或抹去正密度凑出通过。

| 案例 | 实际物理覆盖 | 候选节点 | 独立精网格 | 质量误差 | 风险误差 | 原目标误差 |
|---|---|---:|---:|---:|---:|---:|
| two_active_multihit | 两active、split=.75/h=.5、多次命中、历史64→65/66、正pair cost | 14,400 | 28,224 | 2.85e-10 | 5.74e-11 | 2.59e-10 |
| retained_age_atom_zero_weight | 确定age原子、零资源权重、另一cell多命中 | 140 | 196 | 9.06e-14 | 9.14e-14 | 2.91e-14 |
| exact_release_atom | 恰好reset原子、负pair cost、origin=2^53 | 192 | 256 | 3.25e-11 | 1.87e-11 | 1.05e-11 |

第一例两 cell 在 split 前恰好两次命中的被动质量约0.0660743864和0.0339619443，确有非忽略的多事件层。第一例精网格的已付费用、剩余原费用与 KL 项为

\[
0.2394410711049037+0.1731766357534658
+0.9\times0.14925162990152796=0.5469441737697447,
\]

独立75位根值为 `0.5469441735104189166653482438866220080951…`。三例受控 active 尾界数值约为2.29728e-15、1.33328e-16、1.14189e-16。

主 driver 以独立参考 H 构造积分权重，逐点比较候选 logH/q/J 后积分候选 q/J。`candidate_mass` 是该独立权重的质量检查，不能单独描述为候选 H 重组的归一化检查。此前本地保存数组的后处理有单独观察摘要；原文件在环境重启后未恢复，不能用新后处理冒充。

环境：Python3.13.18、NumPy2.4.6、SciPy1.16.3、mpmath1.3.0，Linux x86_64，longdouble mantissa63。新平台必须保留自己的版本、误差和失败，不因原平台通过而自动继承。

## 4. 本地先行版本、失败和恢复范围

原本地 V1 在第三例 Gauss20 上失败：积分风险0.24366711285690304，根风险0.24367549734589825，误差8.38449e-6超过原2e-6门；此前14,623次候选调用成功。V2 保留模型、容差和六份候选源，对第三例使用20/48/64阶（候选48阶），并提高独立参考中间精度。此前本地 V2 观察到44,273检查、14,735调用全部成功，科学 CPU22.45385秒。它与 Colab 是不同执行，不合并成新独立任务样本。

**本地 V1/V2 的完整原数组、日志与历史后处理文件在执行环境重启后未能逐字恢复。** 此处保留的是重启前已读取的结果摘要，不能声称原件仍随包齐备。十项 V2 原输入从发送前运输包逐字恢复，并与云端已取回 SOURCE_FREEZE 匹配；Colab RESULT、日志与已校验输出来自其自己的原执行。输入恢复不等于云端下载，云端结果也不冒充本地原件。

[LOCAL_RETENTION_STATUS.json](LOCAL_RETENTION_STATUS.json)区分这些来源。源码、导出回执、可恢复原件和明确缺口共同构成本次交付，没有重新运行来伪造丢失的历史身份。

## 5. 适用范围

本轮支持固定三面板中的完整物理核、确定原子、历史计数、pair cost、固定 δ 延续与原目标组合。它不扩展到一般相关噪声、任意物理漂移耦合、任意参数域、一般强解唯一性、部分观察、幅度受限控制、有限参数实现的零风险极限或任意多 cell。

训练、HIA/native、device 和 owner 写回均为0；本结果不证明任务性能、交易收益、语言/多模态能力或自主 RSI 提升。B2/B7的父级目标继续按规范台账验收。完整原件回收及自有资源释放是单独的交付条件。
