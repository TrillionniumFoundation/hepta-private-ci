# 详细原参考、更新和FD的保存数据附录

## 已读原件与范围

继承独立完整reader `runtime_hia_portable_actual_readback_v1/HANDOFF.json`，3239B/SHA256 `45196f1d6b824a694b87ac6bfb1749f9f9448d6a5ae52d8fb93f72e299f10bf6`。该reader核18归档成员、11084帧/5537pairs、全部原词，并导出原11078/11080/11082、32update和2FD。本包只再次核这些小原件SHA、解析已有数、做Fraction比较；没有重复完整stream reader、DP、gradient、FD或norm求值。

追加分析唯一exit0，0.158012579秒，stdout128/stderr0。81个输入副本完整保存在reference_inputs；范围和原件pins分别为REFERENCE_AND_UPDATE_ANALYSIS.json、REFERENCE_INPUT_PINS.json。

## 精确参考的实际覆盖

两份原context返回各含48个row ID和exact Fraction区间，合96行无缺项。最大原宽度2^-63。16个alias组的原strict_winners均为 `[1],[2],[3],[4]`；保存的some_row_regret_lower精确等于3/4乘该组四个保存gap的最小值，全部正。这只是核保存有理关系，不重新计算其DP表或最优性。

| 评价prefix | 原DP下端最小（显示近似） | 原DP上端最大（显示近似） | 原DP中点context posterior质量之和 |
|---|---:|---:|---:|
| 0 | .553635546144 | .554474969855 | .289664678187 |
| 1、2、3、4（每组） | .700055281506 | .700055281506 | .161535101947 |
| 5 | .930754901961 | .930754901961 | .064194914024 |

posterior是原保存的F64词之和，未重新求exp或归一化。每个split的prefix5有8行pre-entry Stop严格高于计actor的DP；其它40行该max诊断不提升。说明“允许入口免actor Stop”的参照与“进入决策后收actor”的DP仍不同。

把原raw-aware after F64词解释为精确实数，再与保存DP区间直接相减，评价48行差的下端全正，显示范围约.0209470至.0301661。coarse相应约.0199191至.0357965。这是**保存值之间的差**，不是学得策略完整IEEE值的严格regret证明，更不是共享115容量可实现的gap。exact_oracle用名义Fraction rho=1/20、kappa=1/32、P=1/2000；原actor另用binary64计算，不可混称逐字相同的实数模型。两份原context均明确 `context_CE_is_a_strict_enclosure=false`、`not_an_IEEE_regret_bound=true`。

## 更新和有限FD

全部32update的before与上一after原词接续，clipped_indices均为空；两最终115词各920B，原SHA如下：

- coarse：`60e0d85a729487f9934f482311878a6d6b575768547d3560a0e1b57a3cd29cee`；maxabs `.8039526631447892`。
- raw-aware：`b3f3c9274447962db546104b7503a0a09902de87dd20a261647f702981a2b5b7`；maxabs `.6788385284531104`。

原末步weights/bias梯度范数分别为 coarse `.0020850010290992117 / .0003190773568309545`，raw `.003550623664219181 / .000332312117396608`。原初始分别为 coarse `.0039850117938409315 / .0025293491295177574`，raw `.004307162651375255 / .0025293491295177574`。这些是原返回数，不重新求范数；不是驻点或通用梯度正确性证明。

两份原FD record881/4905报告error分别约3.49068e−11、3.52574e−11，容限约3.53388e−6、3.50273e−6，原passed均true。本分析仅比较保存error≤tolerance，不重新计算analytic、有限差分或端点。其scope仍为零初值的一个固定方向。

## 条件bounded-logit参照：不是共享115最优性保证

令某节点原最优Q表range为R=maxQ−minQ，五动作、eta=4、logit span上界Λ=5.4。在独立full-state logit闭包中，将一个max-Q动作设最高logit、其它设最低，则该动作质量p*=exp(Λ)/(exp(Λ)+4)，单节点损失满足

\[
0\le\max Q-CE_\pi(Q)
\le \delta(R):=\tfrac14\log\{p_*+(1-p_*)e^{4R}\}.
\]

证明：以M=maxQ平移后，CE损失为(1/4)log Σπ exp[4(M−Q)]；max动作项为p*，余项各不超过exp(4R)。这不是−log(p*)/4；后者不构成该损失的统一上界。

在same law、same actor/refinement fee、相同终端与固定共同域内，名义实数F逆Lipschitz系数L=1/(1+rho)=20/21；word-real另用其原rho字，不能强换20/21。H2 full-state bounded-logit参照相对同一实数模型确定性DP的根差可保守界为 `delta(R_root)+L·max_child delta(R_child)`：第一项是同最优Q表的policy混合损失，第二项用CE的1-Lipschitz和F逆收缩传播child误差，Stop的child传播为0。

本包未提取所有内层Q-range或新增exp/log区间，不代入伪造数值界。独立节点闭包的性能参照不保证原115共享head、开sigmoid及参数box可实现。开sigmoid至多在允许独立无界preactivation的放松类逼近边界；有界共享原owner不由此获得同一保证。完整IEEE包络仍缺，公式不能替代新资格。
