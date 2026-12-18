# 从真实 Q24 权重得到硬路由保持域

## 目标与固定对象

本推导针对本次实际执行的 3,072 维 CellHead router、两个未修改的 child heads，以及同一 encoder/generation/有序动作和边语义。它把单个已知输入上的动作保持，扩展为一个可直接检查的整数特征域。域内性质是路由及 child 的语义动作保持；原始文字、工具状态、任务成功、总体泛化和跨 epoch encoder 稳定性仍需各自证据。

输入为已知中心 c 和整数半径 r。记 Q=2^24，B=8Q，允许的特征集合为

\[
\mathcal C(c,r)=\{x\in\mathbb Z^d: |x_i|\le B,\ |x_i-c_i|\le r\}.
\]

设第 a 行的实际权重、bias 均为 Q24 整数。原生执行先作一个共同 i128 累加，再向零截断：

\[
A_a(x)=b_aQ+\sum_i w_{ai}x_i,
\qquad s_a(x)=\operatorname{trunc}_0(A_a(x)/Q).
\]

所有参与的 source、输入 profile、实际 candidate 字节、native result 和 head digest 随执行协议固定。代码不把任意自报 available_at 或 feature JSON 当作经过认证的用户状态。

## 精确的逐行区间

令 l_i=max(-B,c_i-r)、u_i=min(B,c_i+r)。由于 A_a 对每个整数坐标都是仿射函数，其最大值和最小值在各坐标端点取得：

\[
\underline A_a=b_aQ+\sum_{w_{ai}\ge0}w_{ai}l_i+
\sum_{w_{ai}<0}w_{ai}u_i,
\]
\[
\overline A_a=b_aQ+\sum_{w_{ai}\ge0}w_{ai}u_i+
\sum_{w_{ai}<0}w_{ai}l_i.
\]

向零截断是单调映射，因此精确逐行整数范围为

\[
\underline s_a=\operatorname{trunc}_0(\underline A_a/Q),
\qquad \overline s_a=\operatorname{trunc}_0(\overline A_a/Q).
\]

不同输出行的最坏端点通常不同。下面组合这些逐行区间得到的是充分条件，不把它称为精确的最大联合安全域。

原生输入维数 d<=4096、|w|<=8Q、|b|<=8Q 时，|A_a|<=(8+64d)Q²，远小于 i128 上限；因此该域内累加没有未覆盖的算术溢出。仍逐行要求最终输出处于原生 [-8Q,8Q]，uncertainty 处于 [0,threshold]。

## 路由与语义动作保持

若要保证动作 a 是唯一 winner，只需

\[
\underline s_a-\max_{b\ne a}\overline s_b\ge1.
\]

若合同要求额外整数 margin m>=1，则把右侧改为 m。同一域上，uncertainty 最大值不超过 threshold，保证不因不确定性转入 abstain。对于每个 guard，同时对 parent router、candidate router 和其共同选择的未修改 child 检查上述条件，即可保证两个完整分支都保持原 route 和 child semantic action。对于被修复的 target，只要求 candidate router 与新选择的 child 保持新动作；parent 在该处原本有不同路由，不能声称二者相同。

action-only 编辑保持全部 value/U 权重、bias 和 threshold 原字节不变，所以 parent 与 candidate 对任一相同合法特征的 value/U/abstain 数值一致。head/action digest 会改变。所选 child 头自身未编辑，因而在同一输入、状态和选择下，完整 child 数值输出也相同；这里进一步要求其 winner 在整个特征域保持。

不能仅使用“累加器差至少 Q”来保证跨零的唯一动作。取 A_0=Q-1、A_1=-Q+1，二者累加器差为 2Q-2，但实际两个 logits 都为零。本实现直接使用带符号的实际截断区间，避免这一遗漏。

## 半径求解与可用范围

随着 r 增大，集合嵌套，逐行下界不增、上界不减，所以联合充分条件具有单调性。二分搜索 0<=r<=2B 得到此规则的最大可通过整数半径；r=2B 已覆盖整个原生 feature box。下一半径不通过只表示这个充分规则不能继续保证，不能据此宣称一定存在真实反例。

运行时若要使用此结果，应先验证完整 encoder/generation、head 和有序 roster/动作版本，再确认新特征确在某个已资格的 cube 内。半径比较需要检查全部 d 个坐标。若多个域覆盖，则只使用绑定同一当前模型和语义版本的域；没有覆盖时走原来的真实执行与评估流程，不把缺少保证改记为失败或成功。

此处没有扩展原 15 个锚点的 logit-change tolerance 到整个 cube。动作稳定域与逐点参数编辑的数值保护合同是两项不同性质。新 target 的原始 65,536 整数 margin 则另行计算保持半径，可以为零；较大的“仍选中正确分支”半径不代表该大 margin 同样保持。

## 验证与成本

独立审阅发现初版通用分析器只比较 claimed head digest，未从参数字节重算该值。这允许修改一项 weight 后保留旧字符串。v2 使用与真实 Rust canonical 前像一致的严格重算，对 parent、candidate 和两 child 全部核验，并拒绝重复 JSON 字段、非有限数和超界输入。原 v1 源与执行记录保留；对实际取回的两个候选，v2 的全部数值半径与 v1 一致。另有完整 CLI 替换反例，确保旧 digest 不能使新参数进入分析。数值事实未变，通用验证器的身份缺口已修复。

两个独立有限控制分别枚举带正负权重及原生边界裁剪的所有小整数点，比较真实共同累加/向零截断的极值；并检查实际边界 tie 与跨零截断反例。对真实参数的执行只做整数区间分析和锚点参考读出，不重新调用 encoder、teacher、环境或 native model，不计作新任务。完整的数值半径、输入身份及锚点参考调用数保存在对应 RESULT.json。
