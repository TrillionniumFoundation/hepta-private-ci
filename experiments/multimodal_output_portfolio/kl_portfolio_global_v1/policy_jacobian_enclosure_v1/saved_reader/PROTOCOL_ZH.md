# 已保存 KL 最优策略 Jacobian：有界只读实现

## 对象和授权边界

这是新 source-only 读回器，唯一入口 `source/analyze_saved.py`。作者只执行 AST/compile 检查，未导入或运行本读回器。实际只读运行由 root 单独启动。本协议不增加原优化器的案例、精度、预算或科学调用。

输入固定为已验收的 ROG 实际 ZIP（729,670 字节，SHA256 `679d1e9857781fb9ca80c630a24694fe2a07679cc1fb941434f2e35d497e0e8c`）、14,768 项独立读回的 RESULT，以及 root 后续驻点残差读回的 RESULT 和 SAVED_BOUNDS。源码逐件固定完整长度/SHA；从原 ZIP 仅取完整 `child/FULL_RETURN.json` 并核 CRC/EOF/原 SHA。原 ZIP 21 成员的完整逐件核验由已绑定成功 reader 继承，本次不再执行其程序。原科学 normal 和工具控制的成功属于 root 已独立验收的外层前提；本脚本不凭 ZIP 存在推断 normal。

## 数学实现

对应 `root_kl_policy_jacobian_enclosure_v1/THEOREMS_ZH.md`（5,349 字节，`c11d2f9213d709a8b117affc2a5acf65bbc5594ce1415479a5de539fc017db47`）以及独立同行收据 `runtime_hia_kl_policy_jacobian_enclosure_peer_v1/HANDOFF.json`。

只用保存的精确有理 portfolio、exp 区间、`kl_terms / p` 的原 log 区间、eta、tau、Q、prior、gamma 和 L1 距离界。逐案重核同一完整原件的 gamma 与距离公式，构造最优概率盒、S/W/R/V/zeta、T/B、Q/prior-logits/eta/tau 四路 Jacobian 区间。所有算术是 `fractions.Fraction`；每次加减乘除后按精确整数 floor/ceil 向外收至 `2^-192` 网格，避免有理分母膨胀。这是附加保守区间宽度，未假称点值或无舍入。交集空、除数含零、shape/原字不符均真实失败。

最优点 tau 路允许使用驻点全局 log 界，并在概率盒正下界时和保存 log 的均值定理界相交。非驻点 hat-p 代入估计只使用保存 log 区间，禁止套用最优驻点收缩。两套 Jacobian 的跨端点最大距离给逐项差、矩阵诱导 1-范数以及转置 VJP infinity 误差系数；eta/tau 返回 L1 导数误差系数。不调用新的 exp、log、sqrt、优化器、FD、模型、native 或目标。

固定 C01/C03/C04/C05 各返回真实最优 Jacobian 的区间与 hat-p 公式估计；C02 的 gamma 下界不正，返回 `NO_GUARANTEE_FROM_THIS_SUFFICIENT_CONDITION`，Jacobian/误差字段为 null，同时保留其原全局目标差，不能补零或称优化失败。实际形状为 3、3、3、3、5，并非已覆盖 1 至 5 每种形状。

普通检查仅为保存端点算术的一致性：四路导数的概率归一、Q/prior-logits 共同平移零方向应被区间包含；原 C01 共同 Q 的精确恒等式 `J_Q=C_prior/tau`、`J_logits=C_prior`、`J_eta=J_tau=0` 应被最优区间包含。这不重新求解 C01，也不是新增科学矩阵。成功路径预期 152 条普通包含检查：3 动作非平凡案各 28 条、5 动作 44 条、常值案 28+24 条。

## 记录与失败

- 五个原案例和对应原残差行先逐案完整保存为 `Cxx.REQUEST.json`。
- 每个计算返回完整 typed Fraction/interval 图先保存为 `Cxx.RETURN.json`，file fsync、目录 fsync 和全部原字读回成功后，才检查恒等式。
- `case_analysis_returns` 记录函数已返回；`durably_retained_case_returns` 独立记录完整保全 ACK。写失败时两者不得混淆。
- 第一异常保存原类型/message/traceback，并停止后续案例。已经完成的请求/返回/检查不删除、不改写为全体通过。
- 最终核全部输入前后身份与本源码原字；`RESULT.json` 的成功还要求无 finalization error。完整输出清单不列自身递归身份；root 应联合完整进程退出和 RESULT/清单验收。最终写入失败不得只凭较早 RESULT 认成功。

## 硬上界及执行

单进程，无子进程/重编译/自动重试。CPU soft/hard=20/25 秒，工作 alarm=30 秒，AS=256 MiB，root 外层观察上限45秒；这些只是上限，不承诺实际成功。输入四文件合计不足1 MiB，固定 ZIP 内原返回393,907字节。每份输出最多1 MiB，总输出12 MiB，最多48件；输出目录必须不存在，文件全部 create-only。完成或失败都保留前缀。最终收尾关闭工作 alarm，但仍受进程 CPU/AS 和 root 外层45秒限制。

精确 REQUEST 模板独立给出；root 仅可按模板选择已存在 Python 解释器和唯一新输出目录，原输入身份、数学、精度和上界不变。所有旧候选、实际结果、reader 与 residual 源均只读。

## 不作的声明

本读回器不把数学最优策略 Jacobian 当作分割程序的导数，不证明硬 codec 可微、神经网络训练凸、动态质量获胜或整张 IEEE 图误差；没有新 HIA/native 接线。概率盒包含相关性而区间运算放宽它，结果可以很宽，应原样报告。原始 exp/log 包围精度和当前 d 都贡献宽度，不能由 d 小声称总宽度任意小。
