# 有限风险信息状态规划器

源码：[risk_finite_horizon.rs](../../../codex-rs/hepta-bellman-operator/src/risk_finite_horizon.rs)。
测试：[risk_finite_horizon_tests.rs](../../../codex-rs/hepta-bellman-operator/src/risk_finite_horizon_tests.rs)。

plan_finite_risk_v1连接固定eta的联合观察核、风险信息态和有限动作选择，
返回当前首动作、三种log moment和工作计数。只读输入，authority=DENY_ALL。
尚未接到JointPortfolioEpisodeV1、MP1生产owner或自然多模态生成器。

## 问题范围与递推

1–4个强制阶段，每阶段动作非空、无重复且索引合法，无隐含STOP。
action_costs只约束确定性资源，不再次扣除reward contract中的效用费用。
终端预留不代替真实扣账。权限仅依可见阶段和预算；未编码cache、隐藏
权限或概率约束不在此契约。核一次调用内固定；跨调用目标冻结未被保证。

\[
\tilde\alpha_o(j)=\sum_{i,r}q(i)P(r,j,o|i,a)e^{-\eta r},\quad
Z_o=\sum_j\tilde\alpha_o(j),\quad q_o=\tilde\alpha_o/Z_o.
\]
\[
W_T(q,b)=\sum_jq(j)e^{-\eta g(j)},\qquad
W_t(q,b)=\min_{a\in A_t(b)}\sum_oZ_oW_{t+1}(q_o,b-c_a).
\]

Z_o已含观测质量，不能再乘物理P(o)。p保留用于物理可达性和历史概率；
当前阶段/预算约束下q足以排序未来策略。每节点复制状态，仅清累计log
以取得单步logZ，不相减巨大累计log。终端reward中心化；正q支持上为
常数c时直接用logW=−eta*c，避免产生理论零归一化残差。

## 输出量与限制

令输入L_R=log_risk_mass，L_P=log_history_probability，未来L_W=logW：

| 字段 | 数学量 |
|---|---|
| future_log_moment | L_W |
| history_joint_log_moment | L_R+L_W，带当前历史事件的完整累计矩 |
| conditional_total_log_moment | L_R+L_W−L_P，条件于历史的完整累计矩 |

这些都是log moment，CE还需乘−1/eta。存在隐藏历史收益时−L_W/eta不能
称完整任务效用；初始两项历史log为零时三者相同。

提前预留所有未来阶段最小合法费用及终端费用，checked相加。全搜索共享
1–65536节点上限，包含根和叶子；任一分支超限即整轮拒绝，不返回已有
incumbent冒充最优。WorkControl提供取消/截止/节点操作数检查，节点数
不是实测FLOPs。结构不可能观测跳过，数值错误整轮失败，输入不变。

## 独立验证

两阶段oracle枚举12个完整观测策略与物理路径，末端对整段reward一次求
指数，不调用observe或Bellman。四项测试覆盖：相同p相反q的反例、root
矩3/8及未来3/5/事件3/16/条件3/8；未来费用预留；5/8分支质量和已完成
incumbent后的cap拒绝；非平凡successor/reward/terminal配对、负收益和
独立物理求和。另覆盖取消、工作量、动作集合与被排除动作。

有限树全枚举仍是F64点值计算，没有统一数值界、总体保证、动作间隔证书
或神经训练收敛证明。真实Rust执行以保存的native日志为准。
