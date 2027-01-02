# 固定 Gaussian 参数场：有限精度训练桥首跑与独立证据复核

日期：2027-01-02。范围：冻结的五个合成功能案例；一次科学执行，未更换 fixtures、未自动重试、未恢复重跑。训练更新与停止、预算不足、零权重分别记账。

## 1. 本次闭合的环节

固定 Gaussian 基函数、训练概率读出矩阵 \(B\) 的链路已在冻结实例上贯通：

1. 对当前实际保存的 \(B_n\) 计算 Gaussian 责任度与未归一化统计量的有理区间。
2. 合并全局原始统计量，用唯一的全局总权重 \(W\) 解释均值目标。
3. 用区间中点及误差上界判断当前全局最优性 gap；不足以判断时返回 inconclusive。
4. 需要更新时执行有理 waterfill，由独立 reader 检查输出。
5. 将候选写成 \(2^{-53}\) 网格上的精确概率行，独立检查实际保存值的 simplex、保留约束与代理目标 gap。
6. 只有误差预算和进展不等式同时成立，才接受该保存参数并进入下一轮；停止前重新计算当前参数的统计量。

完整 supervisor 进程耗时 **0.568612910 秒**。这是一组很小的合成功能验证，耗时含观测和文件持久化，不能作为大模型训练吞吐或节点算力定价。

源代码：[hepta-private-ci 47cc529](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/47cc52937b4004407a6b9635b4340144de30d5f6/tools/parameter_field/probability_fixed_gate_bridge_v1)。数学设计与全部源、fixtures、限制参数保存在原始 evidence ZIP 的 source/ 中；结果来自同次运行的 output/。

## 2. 冻结计划与实际结果

共同设定：\(\delta=1/8\)、逐行保留系数 \(c=1/2\)、保存网格 \(2^{-53}\)。两个正常训练例目标为 \(\epsilon=1/128=0.0078125\)，最多允许 32 次更新。基函数宽度为 1，初始概率行均为 \((1/2,1/2)\)。

| 案例 | 实际终态 | 接受更新 | 当前参考计算次数 | 当前均值 gap 上界 |
|---|---|---:|---:|---:|
| one_basis | gap_passed | 5 | 6 | 0.0049666868564506 |
| two_basis | gap_passed | 3 | 4 | \(2.867565440038414\times10^{-57}\) |
| zero_weight | zero_weight_noop | 0 | 1 | 不定义均值目标 |
| precision_inconclusive | inconclusive_count_precision | 0 | 1 | 约 0.571195617；误差不足以支持请求阈值 |
| reference_budget_inconclusive | inconclusive_reference | 0 | 1 | 参考计算未完成 |

functional_plan_passed 表示五例均达到事先规定的功能终态：**两个训练停止、两个 inconclusive、一个 no-op**。它不是“五例都训练收敛”。

one_basis 使用一个中心和三条等权样本，标签计数为 2:1。最终实际保存值：

\[
 B_5=\left(
 \frac{5957887007042219}{9007199254740992},
 \frac{3049312247698773}{9007199254740992}
 \right).
\]

two_basis 使用中心 \(-1,+1\)、输入 \(-1,+1\) 和对应两类标签，最终保存值：

\[
 B_3=\begin{pmatrix}7/8&1/8\\1/8&7/8\end{pmatrix}.
\]

两例停止统计量中的 candidate_identity 与当前保存文件身份相同，更新序号相同。没有把前一轮统计量当作新参数的停止依据。

精度例预先设定 \(\epsilon=2^{-220}\)，参考过程保留原来的 192-bit 区间规格；程序没有因失败而临时提高精度。预算例预先限定参考工作单位为 1，不足状态保留在原始记录中。

## 3. 接受条件与理论范围

令当前原始计数区间为 \([C^-,C^+]\)，中点为 \(\widetilde C\)，总区间半宽之和为 \(E_{\rm raw}\)。代理梯度为 \(-\widetilde C/B_n\)，当前 gap 近似为 \(\widetilde\Gamma_{\rm raw}\)。实现计算可证明的误差界 \(\zeta_{\rm raw}\)，使用

\[
 U_{\rm raw}=\widetilde\Gamma_{\rm raw}+\zeta_{\rm raw}.
\]

停止要求 \(U_{\rm raw}\le W\epsilon\)。继续更新要求停止条件未满足，且 \(\zeta_{\rm raw}\le W\epsilon/4\)。在设计条件下，真实当前 gap 因而大于 \(\epsilon/2\)。

对实际保存的 dyadic 候选，独立 reader 返回代理目标 gap \(\eta_{\rm raw}\)。进一步以区间计数误差上界 \(\tau_{\rm raw}\) 检查

\[
 \eta_{\rm raw}+\tau_{\rm raw}\le Wd_*/2,\qquad
 d_*=\min\left\{\frac{\epsilon^2}{8M},\frac{(1-c)\epsilon}{4}\right\},\qquad
 M=\frac{2(1-V\delta)^2}{(1-c)\delta^2}.
\]

正常案例 \(V=2,M=144\)，所以 \(d_*=1/18874368\)。全部 **8 次接受更新**均保留这两个验收门与误差分解的原始输入输出。每次接受更新的均值条件 NLL 下降下界为 **\(1/37748736\)**，这是由误差界和代理目标推导的下界；没有另外调用日志函数测量实际 NLL 下降量。

固定 gates 时，读出矩阵上的条件 NLL 是凸函数，当前 gap 给出相同固定数据、相同概率下界可行域内的全局最优性误差上界。它不覆盖同时训练 encoder 或改变 gates 的目标。

本次策略的统一最坏更新数界为 **226,492,416**，运行上限仍是 32；两例实际在 5 次和 3 次停止。理论界很松，“有限”不能解释为工程复杂度已经可接受。固定精度和固定工作预算也不能支持任意小 \(\epsilon\) 的必然成功。

## 4. 原始调用与持久化证据

所有被声明为观测边界的调用均保留完整输入、返回或异常。

| 观测边界 | 调用 | 正常返回 | 原始异常 |
|---|---:|---:|---:|
| reference.reference_counts | 13 | 12 | 1 |
| bounds.current_statistics | 11 | 11 | 0 |
| bounds.current_decision | 11 | 11 | 0 |
| bounds.progress_policy | 5 | 5 | 0 |
| bounds.raw_update_coefficients | 8 | 8 | 0 |
| bounds.saved_progress | 8 | 8 | 0 |
| bounds.validate_parent | 45 | 45 | 0 |
| bridge.persist_saved_parent | 13 | 13 | 0 |
| waterfill 计算 / record / 独立 reader | 各 8 | 各 8 | 0 |
| dyadic writer / record / 独立 reader | 各 11 | 各 11 | 0 |
| **合计** | **171** | **170** | **1** |

原始异常属于事先设定的参考预算不足案例。没有观测器阻止原始调用、没有 evidence failure、没有未完成调用。

trace 共 **1,445 条记录**：**1,103 条事件、342 个参数或结果捕获**，大小 **1,759,893 bytes**，SHA256：

c894b28c6232561510406fb04208ad1d15049899b21e03667ff9ffc6616d5fd9

全部记录由 **39 个持久化 checkpoint** 覆盖。13 份保存参数包括五份初始参数及八份接受后的参数。独立复核逐一检查文件长度和哈希、行和精确等于 1、概率下界、相对父参数的保留约束，以及 binary64_hex 对应的真实浮点值与有理值完全相等。

## 5. 独立复核范围

check_bridge_retained_evidence.py 在本地只读取已有 evidence，没有导入训练模块，也没有重做 Gaussian 责任度、waterfill、量化或训练。

复核通过：

- 原始 JSON、ZIP、全部 80 个 ZIP 成员和 16 个源文件身份一致；
- SOURCE_FREEZE 中 13 个模块或规格与运行前后 SHA 相同；
- 完整调用输入输出、异常、捕获定位和 trace 字节对应；
- 39 个 checkpoint 的前缀哈希、记录边界和最终计数一致；
- 五个独立案例文件与总 receipt 一致；
- 13 个实际保存参数满足格式和保留约束；
- 当前 gap 与最终保存参数绑定一致；
- 已记录的停止不等式和八个接受更新的误差预算不等式成立。

复核脚本 SHA256：

fdd97683421c5e9e8ea2a43825029098436aea647e8c9408270d2b4d5c770563

此次证据复核耗时 0.439052635 秒、CPU 0.438910638 秒，单独记账，不计入科学执行耗时。它确认现有记录与所声明验收相符；它本身不认证远端机器的历史执行来源，也不证明模型在未知任务上的收益。

## 6. 成本与复现身份

- 实际后端：ROG，经 HeptaRuntime durable process 执行。
- durable job：1a2d6219db4-2493-166b。
- idempotency key：pft-fixed-gate-bridge-first-20270102-05110-v1。
- 科学执行次数：1；自动重试：false。
- 完整 supervisor wall：0.5686129099922255 秒。
- OS 回收 user CPU：0.155088 秒；system CPU：0.024065 秒；合计 0.179153 秒。
- OS 回收峰值 RSS：25,108 KiB。
- 嵌套函数与阶段计时存在包含关系，不能相加作为总成本。
- 源 ZIP SHA256：5ca1b53282845eda47fd4981f3739ba24fb260c5f8d2d02264932a656e7226cb。
- SOURCE_FREEZE SHA256：1ede0390c3bbaa6c93725b1b0ac56c6fae891a6b7c423dbb85eeecf22340f286。
- 原始 result：183,076 bytes，SHA256 d2d4f70ada6539f1a99b56ac5996f9dfd483f2312451f81a8f78cad436a1a939。
- 原始 evidence ZIP：293,173 bytes，SHA256 d59909c3fc956cf025b5189d508c7d1a07d6d31fe894c976a26fecb3aaa621c7。

此前优先申请的 Colab 资源状态未核实成功，Kaggle 访问出现认证失败；本次明确记录为 ROG 执行，没有记成云端或 GPU 运行。

## 7. 对 PFT 与 PoN 的具体含义

这次结果支持把“固定 basis、固定任务、当前参数绑定的区间统计量、受约束 dyadic 更新、独立验收”写成版本化的候选工作单元。它解决了解析推导与实际可保存参数之间的一段接口。

仍需独立完成的工作包括：真实任务的跨来源收益、可扩展训练成本、学习 encoder 的方法、改变 basis 或 gate 后的统一目标、跨机器实现一致性、原生 HIA/链状态机接入，以及数据来源、执行来源和重复任务的协议处理。

本次 native adoption / native activation 均为 false，新增共识信用为 0。训练目标的数学正确性、任务输出的确定性和共识奖励资格需要各自的验收依据，不能相互替代。

