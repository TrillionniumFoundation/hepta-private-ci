# 有限联合核的 Rust 风险信息态过滤器

源码：[risk_information_state.rs](../../../codex-rs/hepta-bellman-operator/src/risk_information_state.rs)。
测试：[risk_information_state_tests.rs](../../../codex-rs/hepta-bellman-operator/src/risk_information_state_tests.rs)。

## 输入与身份

FrozenRiskObservationModelV1 独立于缺少 observation 维度的 JointWorldModelV1。
每行是 (state, action, successor, observation, count, net_reward)。每个
state/action 的全部行共同归一化为联合律，不能拆成三个边缘分布。每个
单元须有正计数，支持最多64状态、16动作、64观测、16384行。正u32行计数
checked累加为u64；现上限下总数小于2^46，整数转F64精确，除法仍舍入。

净收益可为有限负值；eta有限且严格正。模型摘要绑定ID、非零合同摘要、
编码空间、eta和规范排序的全部行。合同声明编码及收益单位，不证明真实
环境、数据真实性或状态充分性。initial_state归一化有限非负prior；全零、
负值和非有限值拒绝。observe是纯函数，拒绝模型身份不一致，不修改旧状态。

## 风险质量与物理质量

保存普通后验p、风险后验q及两个累计log：

\[
L_P=\log P(H_t=h),\qquad L_R=\log E[e^{-\eta A_t}1_{H_t=h}].
\]
\[
u_j=\sum_{i,r}p_iP(r,j,o|i,a),\quad
v_j=\sum_{i,r}q_iP(r,j,o|i,a)e^{-\eta r}.
\]

分别归一化u/v得到p'/q'，累计log分别加log(sum u)/log(sum v)。后者已经
包含观测事件，不能再乘物理观测概率。q归一化不允许删除L_R。
终端收益g下条件完整CE为−[L_R−L_P+log Σq exp(−eta g)]/eta。
root指数矩须正确求和不同历史质量，不能平均历史CE。

## 数值契约与修复

使用log-sum-exp，并先对reward减去正风险支持上的公共中心；巨大共同
收益不会先抹掉后验差异。绝对矩无需可求exp：确定收益1000可保留累计
log为−1000、−2000。正项下溢、非有限量、完全舍掉非零log增量明确拒绝。

独立复审修复了完整观测、常数收益的误拒绝：q=(.8,.2)的log(sum q)可有
约5.55e−17的理论零残差。现在从完整核正支持证明物理事件完整则logP=0；
风险事件完整且reward为常数c则logtilt=−eta*c。二者独立判断，不做epsilon
截断，不放松一般失败检查。结构零为ImpossibleObservation；数值正质量
丢失为PositiveMassUnderflow，两者不混淆。

七项测试覆盖隐藏历史收益反例及3/8矩、各单元分母、已观察reward下p=q、
数值与结构零区分、大收益、身份/排序、非法输入、非平凡q和非零历史log
的no-op，以及确定观测但非恒收益时风险矩5/24。计数上限使CountOverflow
不可达，未声称测试触发该分支。执行状态以真实native日志为准。

没有统一浮点误差界、总体保证、成本owner或执行权限。外层仍须维护预算、
阶段、交付义务和真实确认；影响动力学的状态必须进入编码。另见
[有限规划器契约](RISK_PLANNER_CONTRACT_ZH.md)。
